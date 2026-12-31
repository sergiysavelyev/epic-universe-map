#!/usr/bin/env python3
"""Runs the tests a change can affect, or all of them.

  python3 tests/run.py --since <commit>          tests for what changed since that commit, uncommitted work included
  python3 tests/run.py --since <commit> --list   only say which tests and why
  python3 tests/run.py                           every test
  python3 tests/run.py home.py food.py           just these
  python3 tests/run.py home.py --pictures        also saves the screenshots a test makes for people to look at (slow)
  python3 tests/run.py --check-3d                proves that the tests not marked 3d don't need the 3D model (see below)

<commit> is the last one that passed its tests: the build your work started from, not your own last commit.

How it chooses. A browser test only ever sees the built pages, so the pages of both versions are compared, park by park:
  - nothing in a page changed: its tests don't run;
  - only its 3D changed (the model file, model settings in the pack, drawing code listed in areas.json): the tests marked
    3d in areas.json that open it;
  - anything else changed (plan, routes, map data, texts, styles, shared code): every test that opens it.
Drawing code that starts to use, change or save something of the app counts as "anything else", and so does new code that
the app uses. A file this script doesn't know, or a test that isn't in areas.json, runs in full. The quick checks (unit tests
of the core, checks of the model files) take seconds and always run.

--check-3d runs the tests not marked 3d on pages whose park has no buildings, coasters, ride vehicles or set pieces. One that
fails there looks at the 3D after all: mark it "3d": true. It runs them a second time with everything three times as high.

A test fails on a FAIL line too: many of the scripts print FAIL and still end with exit code 0.
Needs: pip install playwright==1.63.0 shapely numpy; npm i three@0.128.0 --prefix /tmp (or npm ci in apps/mobile).
"""
import argparse,concurrent.futures,contextlib,functools,glob,http.server,json,os,re,shutil,socket,struct,subprocess,sys,tempfile,threading,time
HERE=os.path.dirname(os.path.abspath(__file__));ROOT=os.path.dirname(HERE);PORT=8765
AREAS_FILE=os.path.join(HERE,'areas.json')
# parts of the park pack that only the drawing code reads (movers: see split_pack)
PACK3D=('model','moverShapes','spins','coasters','_coasters','trackLooks')
QUICK=[['node','--test',*sorted(glob.glob(os.path.join(HERE,'test_*.mjs')))],[sys.executable,'tests/test_run.py'],*[[sys.executable,'tests/'+t] for t in ('places.py','placement.py','rides3d.py')],[sys.executable,'markersize.py']]

# ---------- comparing two versions of a page ----------
def split_pack(pack):
    """(what the plan, routes and texts use, what only the drawing uses)"""
    d={k:pack[k] for k in PACK3D if k in pack};a={k:v for k,v in pack.items() if k not in PACK3D}
    # a ferry or monorail that is part of the way in lends its line to the router
    ways={t.get('mover') for t in pack.get('transit') or []};mv=a.pop('movers',None) or []
    a['movers']=[{'id':m.get('id'),'line':m.get('line'),'loop':m.get('loop')} for m in mv if m.get('id') in ways];d['movers']=mv
    return a,d
HOOK='window.__map='   # the list of names the tests can use
NAME=re.compile(r'^(?:async\s+)?(?:function\*?|class|const|let|var)\s+([\w$]+)')
WORD=re.compile(r'[A-Za-z_$][\w$]*')
def pieces(text,drawing):
    """The page cut at every line that starts at the left edge: {name: text}. Comments on lines of their own and empty
    lines are left out."""
    out={};key=None
    for line in text.split('\n'):
        if re.match(r'\s*(//|$)',line): continue
        if line and not line[0].isspace():
            key=next((d for d in (*drawing,HOOK) if line.startswith(d)),None)
            if key is None: m=NAME.match(line);key=m.group(0) if m else line[:80]
            while key in out: key+="'"
            out[key]=line
        elif key is None: key='';out[key]=line
        else: out[key]+='\n'+line
    return {k:v for k,v in out.items() if not re.fullmatch(r'/\*(?:(?!\*/).)*\*/\s*',v,re.S)}
def declared(text):
    """Names a piece declares for the rest of the page (too many rather than too few)."""
    m=re.match(r'(?:async\s+)?(?:function\*?|class)\s+([\w$]+)',text)
    if m: return {m.group(1)}
    if not re.match(r'(?:const|let|var)\s',text): return set()
    names=lambda t:set(re.findall(r'(?:const|let|var|,|;)\s*([A-Za-z_$][\w$]*)\s*(?==(?![=>])|[,;]|$)',t))
    # what is inside brackets belongs to the piece itself; strings and patterns go first, they can hold brackets
    t=re.sub(r"'(?:\\.|[^'\\\n])*'|\"(?:\\.|[^\"\\\n])*\"|`(?:\\.|[^`\\])*`|(?<=[(,=:[!&|?{};])/(?:\\.|\[(?:\\.|[^\]\\\n])*\]|[^/\\\n])+/|/\*.*?\*/|\s//.*",'0',text,flags=re.S if '`' in text or '/*' in text else 0)
    out='';n=0
    for c in t:
        if c in ')]}': n-=1
        if n<0: return names(text)
        if n==0 and c not in ')]}': out+=c
        if c in '([{': n+=1
    return names(out)   # a piece can end before its last bracket: that one starts a line of its own
KEEPS=('localStorage','sessionStorage','document','window','fetch','addEventListener','setTimeout','setInterval','navigator')
def reach(text,names):
    """What of the app a piece of drawing code uses (names), keeps or talks to, and which of those it sets."""
    t=re.sub(r"'[^'\\\n;={}]*'",'0',text)   # plain strings; one with ; = { } may be code between two quotes, so it stays
    w=set(re.findall(r'(?:(?<![\w$.])|(?<=\.\.\.))[A-Za-z_$][\w$]*',t));used={n for n in w if n in names or n in KEEPS}
    sets={'sets '+m for m in re.findall(r'\b(S|[A-Z][A-Z0-9_]+)\b(?:\.\w+|\[[^\]\n]*\])*\s*(?:=(?![=>])|\+\+|--|[-+*/|&]=)',text) if m in names}
    return used|sets
def pack_of(page):
    m=re.search(r'^const PACK=(\{.*\});?$',page,re.M)
    try: return json.loads(m.group(1)),page.replace(m.group(0),'',1)
    except (AttributeError,ValueError): return None,page   # not where it is expected
def app_uses(module,members,old,new):
    """What changed in a module of src/core that reaches one of the members the app uses (None: it uses the module as a whole)."""
    if members is None: return ['']
    O,N=[pieces(re.sub(r'^  ','',t,flags=re.M),()) for t in (old,new)];changed=[k for k in {**O,**N} if O.get(k)!=N.get(k)]
    lists=[k for k in {**O,**N} if k.startswith('return {')];simple=lambda k:re.fullmatch(r'return \{[\w$,\s]*\};?\s*',(N if k in N else O)[k])
    if not lists or not all(simple(k) for k in lists): return ['']   # its members have other names inside, or it isn't built like the rest
    hit=[]
    for P in (O,N):
        names={k:declared(v) for k,v in P.items()};todo=set(members);seen=set()
        while todo:
            w=todo.pop();seen.add(w)
            for k in P:
                if w in names[k] and k!='const '+module: todo|=set(WORD.findall(P[k]))-seen
        hit+=[k for k in changed if k in P and k not in lists and (not names[k] or names[k]&seen)]
    return hit
def compare(old,new,drawing,old_mods,new_mods):
    """{'app': reasons, '3d': reasons} for one built page. drawing: how the drawing pieces start (areas.json);
    old_mods, new_mods: {file name: text} of the modules in src/core."""
    res={'app':[],'3d':[]}
    if old==new: return res
    (op,o),(np,n)=pack_of(old),pack_of(new)
    if op is None or np is None: return {'app':['no park pack found in the page'],'3d':[]}
    mods={}   # {global name: [file, old text, new text]}; one that isn't in the page as it is in src stays part of the page
    for i,(M,page) in enumerate(((old_mods,o),(new_mods,n))):
        for f,t in M.items():
            g=re.search(r'^const (\w+)\s*=',t,re.M)
            if t and g and t in page: page=page.replace(t,'',1);mods.setdefault(g.group(1),[f,'',''])[i+1]=t
        if i: n=page
        else: o=page
    O,N=pieces(o,drawing),pieces(n,drawing);isd=lambda k:k.rstrip("'") in drawing
    words=lambda T:set().union(*[set(WORD.findall(v)) for v in T])
    changed=[k for k in {**O,**N} if O.get(k)!=N.get(k)]
    # code that nothing but the drawing uses is drawing too, listed or not
    listed={k for k in {**O,**N} if isd(k)};own={k:declared(O.get(k,''))|declared(N.get(k,'')) for k in changed if k not in listed};draws=listed|{k for k in own if own[k]}
    while True:
        rest=words(v for P in (O,N) for k,v in P.items() if k not in draws)|words(m[1]+m[2] for m in mods.values())
        out={k for k in draws-listed if own[k]&rest or not own[k]&words(P.get(j,'') for P in (O,N) for j in draws if j!=k)}
        if not out: break
        draws-=out
    app='\n'.join(v for P in (O,N) for k,v in P.items() if k not in draws)
    # modules nothing but the drawing uses are drawing; one the app uses in part counts for the members it uses
    used={g for g in mods if re.search(r'\b'+g+r'\b',app)};more=True
    while more:
        more={g for g in mods if g not in used and any(re.search(r'\b'+g+r'\b',m[1]+m[2]) for u,m in mods.items() if u in used)};used|=more
    for g,(f,a,b) in mods.items():
        if a==b: continue
        if g not in used: res['3d'].append('src/core/'+f);continue
        t=app+'\n'.join(m[1]+m[2] for u,m in mods.items() if u in used and u!=g)
        members=None if re.search(r'\b'+g+r'\b(?!\.\w)',t) else set(re.findall(r'\b'+g+r'\.(\w+)',t))
        hit=app_uses(g,members,a,b);res['app' if hit else '3d'].append('src/core/'+f+(': '+hit[0].strip()[:50] if hit and hit[0] else ''))
    appwords=words([app])|words(m[1]+m[2] for g,m in mods.items() if g in used)
    drawn=words(v for P in (O,N) for k,v in P.items() if k in draws);(oa,od),(na,nd)=split_pack(op),split_pack(np)
    for k in sorted({*oa,*na}):
        # movers here: the lines the router uses. A part nothing but the drawing reads is drawing (a new one, say)
        if oa.get(k)!=na.get(k): res['3d' if k!='movers' and k in drawn and k not in appwords else 'app'].append('pack: '+k)
    res['3d']+=['pack: '+k for k in sorted({*od,*nd}) if od.get(k)!=nd.get(k)]
    names=set().union(*[declared(v) for P in (O,N) for k,v in P.items() if k not in draws])|used
    before=set().union(*[reach(v,names) for k,v in O.items() if isd(k)])
    for k in changed:
        t=k.strip()[:60]
        if k==HOOK:
            a,b=[[x.strip() for x in P.get(k,'').split(',')] for P in (O,N)];d=[x for x in a+b if a.count(x)!=b.count(x)]
            res['3d' if d and all(re.fullmatch(r'(?:window\.__map=\{)?[\w$]+',x) for x in d) else 'app'].append('names shown to tests');continue
        if k in draws and k in N:
            more=reach(N[k],names)-before
            if more: res['app'].append(t+' now reaches '+', '.join(sorted(more)[:4]))
            else: res['3d'].append(t)
        elif k in draws: res['3d'].append(t+' (gone)')
        else: res['app'].append(t or 'start of the page')
    return res

# ---------- choosing ----------
NOTHING=re.compile(r'.*\.md$|tools/|\.github/|\.gitignore$|src/blender/|src/template\.html$|lite\.html$|apps/mobile/(android|ios|icons)/|tests/(run\.py|areas\.json|test_\w+\.(py|mjs)|LiveBarTest\.java)$|tests/.*\.(jpg|png)$')
IN_PAGES=re.compile(r'src/|parks/|holidays/|build\.sh$|[\w-]+\.html$')   # whatever these do shows in the built pages, which are compared
def pick(files,pages,areas,texts):
    """{test: reason}. files: changed paths; pages: {page: compare()}; texts: {browser test: its source}"""
    B=areas['browser'];out={};every=lambda why:{t:why for t in sorted(texts)}
    odd=[f for f in files if not (NOTHING.match(f) or f.startswith('tests/') or IN_PAGES.match(f))]
    if odd: return every(odd[0]+' changed: not known what it affects')
    add=lambda t,why:out.setdefault(t,why) if t in texts else None
    touched=[p for p,c in pages.items() if c['app'] or c['3d']]
    if touched:
        for t in texts:
            if t not in B: add(t,'not in areas.json yet')
    for p,c in pages.items():
        for t,a in B.items():
            if p in a['pages'] and c['app']: add(t,p+': '+c['app'][0])
            elif p in a['pages'] and c['3d'] and a.get('3d'): add(t,p+' 3D: '+c['3d'][0])
    mods={f[6:-3] for f in files if re.fullmatch(r'tests/\w+\.py',f)};grew=True
    imports=lambda s:set(re.findall(r'^\s*(?:from|import)\s+(\w+)',s,re.M))
    while grew:
        grew=False
        for t,s in texts.items():
            if t[:-3] in mods: add(t,'the test changed')
            elif imports(s)&mods: add(t,'uses a changed test file');mods.add(t[:-3]);grew=True
    for f in files:
        if re.match(r'(src|parks|holidays)/',f) and not f.endswith('.md'):
            for t,s in texts.items():
                if re.search(r'(?<![\w-])'+re.escape(os.path.basename(f)),s) and re.search(r'parks|src|holidays',s): add(t,'reads '+f)
    return dict(sorted(out.items()))

def git(*a): return subprocess.run(['git',*a],cwd=ROOT,capture_output=True,check=True).stdout.decode('utf-8','replace')
def at(rev,path):
    r=subprocess.run(['git','show',f'{rev}:{path}'],cwd=ROOT,capture_output=True);return r.stdout.decode('utf-8','replace') if r.returncode==0 else ''
def now(path):
    f=os.path.join(ROOT,path);return open(f,encoding='utf-8',newline='').read() if os.path.isfile(f) else ''
def model_of(page): m=re.search(r"GLTFLoader\(\)\.load\('([^']+)'",page);return m and m.group(1)
def changes(since,areas):
    files=sorted({*git('diff','--name-only','--no-renames',since).split('\n'),*git('ls-files','-o','--exclude-standard').split('\n')}-{''})
    old={os.path.basename(f):at(since,f) for f in git('ls-tree','--name-only',since,'src/core/').split()};pages={};models=[]
    new={os.path.basename(f):open(f,encoding='utf-8').read() for f in glob.glob(os.path.join(ROOT,'src/core/*.js'))}
    for f in files:
        if '/' not in f and f.endswith('.html') and f!='lite.html': pages[f]=compare(at(since,f),now(f),areas['drawing'],old,new) if at(since,f) and now(f) else {'app':['new or removed page'],'3d':[]}
    for f in sorted(glob.glob(os.path.join(ROOT,'*.html'))):
        p=os.path.basename(f);m=model_of(now(p)) if p!='lite.html' else None
        if m in files: pages.setdefault(p,{'app':[],'3d':[]})['3d'].insert(0,m);models.append(m)
    return [f for f in files if f not in models],pages,models

# ---------- running ----------
CHANGED={}
def change3d(name,body,how):
    """The page or model for --check-3d. bare: nothing stands on the ground; tall: everything is three times as high."""
    if name.endswith('.json'):
        d=json.loads(body)
        if 'scenes' not in d: return body
        flat=lambda n:re.match(r'G_|P_tree|P_lamp',n.get('name',''))
        if how=='bare':
            for s in d['scenes']: s['nodes']=[i for i in s['nodes'] if re.match(r'G_base|P_tree|P_lamp',d['nodes'][i].get('name',''))]
        else:
            for i in d['scenes'][0]['nodes']:
                n=d['nodes'][i]
                if not flat(n): n['scale']=[a*b for a,b in zip(n.get('scale',[1,1,1]),(1,3,1))];n['translation']=[a*b for a,b in zip(n.get('translation',[0,0,0]),(1,3,1))]
        return json.dumps(d).encode()
    t=body.decode('utf-8');p,_=pack_of(t)
    if p is None: return body
    if how=='bare':
        ways={m['id'] for m in split_pack(p)[0]['movers']}
        p={k:v for k,v in p.items() if k not in PACK3D};p['movers']=[{**m,'cars':[],'units':0} for m in p.get('movers') or [] if m.get('id') in ways];p['moverShapes']={}
    elif 'model' in p:
        m=p['model'];m['heights']={k:v*3 for k,v in (m.get('heights') or {}).items()};m['defaultHeights']=[[a,h*3] for a,h in m.get('defaultHeights') or [[1e12,10]]]
    return re.sub(r'^const PACK=\{.*\};?$',lambda _:'const PACK='+json.dumps(p)+';',t,count=1,flags=re.M).encode()
def serve(how):
    seen=set()
    class H(http.server.SimpleHTTPRequestHandler):
        def log_message(self,*a): pass
        def do_GET(self):
            path=self.path.split('?')[0];seen.add(path);name=path[1:]
            if not (how and re.fullmatch(r'[\w-]+\.(html|json)',name) and os.path.isfile(os.path.join(ROOT,name))): return super().do_GET()
            if name not in CHANGED: CHANGED[name]=change3d(name,open(os.path.join(ROOT,name),'rb').read(),how)
            self.send_response(200);self.send_header('Content-Type','text/html' if name.endswith('html') else 'application/json');self.send_header('Content-Length',str(len(CHANGED[name])));self.end_headers();self.wfile.write(CHANGED[name])
    class Srv(http.server.ThreadingHTTPServer):
        daemon_threads=True
        def handle_error(self,*a): pass   # a page that closes while it loads
    s=Srv(('127.0.0.1',PORT),functools.partial(H,directory=ROOT));threading.Thread(target=s.serve_forever,daemon=True).start();return seen,s
def verdict(code,text):
    bad=[l.strip() for l in text.split('\n') if re.match(r'\s*(FAIL|FAILED|BAD|not ok)\b',l)]
    if code and not bad: bad=[(['ended with '+str(code)]+[l for l in text.strip().split('\n') if l.strip()])[-1][:300]]
    return bad
def unlisted(seen,pages): return sorted({s[1:] for s in seen if re.fullmatch(r'/[\w-]+\.html',s)}-set(pages))
def one(test,how):
    """Runs one browser test against a server of its own; prints one JSON line."""
    seen,_=serve(how);b=time.time()
    try: r=subprocess.run([sys.executable,test],cwd=HERE,stdout=subprocess.PIPE,stderr=subprocess.STDOUT,timeout=900);code,text=r.returncode,r.stdout.decode('utf-8','replace')
    except subprocess.TimeoutExpired as e: code,text='no end after 15 minutes',(e.stdout or b'').decode('utf-8','replace')
    print(json.dumps({'code':code,'text':text,'seen':sorted(seen),'sec':round(time.time()-b)}))
QUIET=2   # how many small tests fit in the place of a big one: small ones have one page open and don't draw the 3D (helpers.py)
class Room:
    """Places shared by the tests that run at the same time."""
    def __init__(self,n): self.n=n;self.c=threading.Condition();self.door=threading.Lock()
    @contextlib.contextmanager
    def take(self,k):
        with self.door,self.c: self.c.wait_for(lambda:self.n>=k);self.n-=k   # one at the door at a time, so small ones don't slip past a big one for ever
        try: yield
        finally:
            with self.c: self.n+=k;self.c.notify_all()
def loopback():
    import fcntl
    s=socket.socket(socket.AF_INET,socket.SOCK_DGRAM);fcntl.ioctl(s,0x8914,struct.pack('16sH14s',b'lo',0x1|0x40,b''))
def side_by_side():
    """Every test uses port 8765, so tests can only run at the same time where each gets a network of its own (Linux, root)."""
    return sys.platform=='linux' and bool(shutil.which('unshare')) and subprocess.run(['unshare','-n','true'],capture_output=True).returncode==0
def launch(test,how,apart):
    c=[sys.executable,os.path.abspath(__file__),'--one',test]+(['--how',how] if how else [])+(['--apart'] if apart else [])
    r=subprocess.run((['unshare','-n'] if apart else [])+c,capture_output=True,text=True)
    try: return json.loads(r.stdout.strip().split('\n')[-1])
    except (ValueError,IndexError): return {'code':1,'text':r.stderr[-600:] or 'could not start','seen':[],'sec':0}

def main():
    a=argparse.ArgumentParser(description=__doc__,formatter_class=argparse.RawDescriptionHelpFormatter)
    a.add_argument('tests',nargs='*');a.add_argument('--since');a.add_argument('--list',action='store_true');a.add_argument('--check-3d',action='store_true');a.add_argument('--pictures',action='store_true',help='also save the screenshots some tests make for people to look at')
    a.add_argument('--jobs',type=int,default=max(1,(os.cpu_count() or 2)-1));a.add_argument('--one',help=argparse.SUPPRESS);a.add_argument('--how',help=argparse.SUPPRESS);a.add_argument('--apart',action='store_true',help=argparse.SUPPRESS)
    a=a.parse_args()
    if a.one:
        if a.apart: loopback()
        return one(a.one,a.how)
    if not a.pictures: os.environ['NOPICTURES']='1'
    areas=json.load(open(AREAS_FILE,encoding='utf-8'));B=areas['browser']
    texts={os.path.basename(f):open(f,encoding='utf-8').read() for f in glob.glob(os.path.join(HERE,'*.py'))}
    texts={t:s for t,s in texts.items() if 'playwright' in s and t not in areas['notTests'] and t not in ('run.py','test_run.py')}
    # the pages under test are the ones src/ and parks/ make now
    r=subprocess.run(['bash','build.sh'],cwd=ROOT,capture_output=True,text=True)
    if r.returncode: sys.exit('build.sh failed:\n'+(r.stderr or r.stdout)[-1500:])
    quick=list(QUICK);models=sorted(os.path.dirname(f) for f in glob.glob(os.path.join(ROOT,'parks/*/model.json')));rel=lambda f:os.path.relpath(f,ROOT)
    if a.tests:
        want={os.path.basename(t):'asked for' for t in a.tests};quick=[];odd=[t for t in want if not os.path.isfile(os.path.join(HERE,t))]
        if odd: sys.exit('No such test: '+', '.join(odd))
    elif a.check_3d: want={t:'must pass without 3D' for t in sorted(texts) if t in B and not B[t].get('3d')};quick=[]
    elif a.since:
        files,pages,built=changes(a.since,areas);want=pick(files,pages,areas,texts)
        print(f'{len(files)+len(built)} files changed since {a.since}.')
        for p,c in sorted(pages.items()):
            if c['app'] or c['3d']: print(f"  {p}: "+('app code or data: '+'; '.join(c['app'][:3])+(f" and {len(c['app'])-3} more" if len(c['app'])>3 else '') if c['app'] else 'only 3D: '+'; '.join(c['3d'][:3])))
        blender=any(f.startswith('src/blender/') for f in files)
        models=[m for m in models if blender or any(f.startswith(rel(m)+'/') for f in files) or ('park' if m.endswith('epic-universe') else os.path.basename(m))+'.json' in built]
    else: want={t:'all' for t in sorted(texts)}
    if not a.tests and not a.check_3d:
        for m in models: quick+=[[sys.executable,'tests/model.py',rel(m)],[sys.executable,'tests/clean3d.py',rel(m)]]
    print(f'{len(want)} of {len(texts)} browser tests, {len(quick)} quick checks.')
    if a.list:
        print('\n'.join(f'  {t:22} {w}' for t,w in want.items()))
        return
    apart=side_by_side();jobs=a.jobs if apart else 1;bad={};b=time.time()
    def check(c):
        r=subprocess.run(c,cwd=HERE if c[-1]=='markersize.py' else ROOT,capture_output=True,text=True);return 'unit tests of src/core' if c[0]=='node' else ' '.join(c[1:]),verdict(r.returncode,r.stdout+r.stderr)
    def report(t,v,sec=''):
        print(('ok    ' if not v else 'FAIL  ')+t+(f'  {sec} s' if sec!='' else ''),flush=True)
        for l in v[:12]: print('        '+l,flush=True)
        if v: bad[t]=v
    room=Room(jobs*QUIET)
    # a test that draws the 3D or opens several pages at the same time takes the place of QUIET others
    big=lambda t:not apart or t not in B or bool(B[t].get('draws')) or 'gather(' in texts.get(t,'')
    def turn(t,how):
        with room.take(QUIET if big(t) else 1): return launch(t,how,apart)
    with concurrent.futures.ThreadPoolExecutor(max(jobs,1)) as ex:
        for t,v in ex.map(check,quick): report(t,v)
    with concurrent.futures.ThreadPoolExecutor(max(jobs,1)*QUIET) as ex:
        todo=sorted([(t,how) for how in (('bare','tall') if a.check_3d else (None,)) for t in want],key=lambda x:not big(x[0]));again=[]
        doing={ex.submit(turn,t,how):(t,how) for t,how in todo};name=lambda t,how:t+(f' ({how})' if how else '')
        for f in concurrent.futures.as_completed(doing):
            (t,how),r=doing[f],f.result();v=verdict(r['code'],r['text'])
            if v: again.append((t,how));print(f"again {name(t,how)}  {r['sec']} s: {v[0][:160]}",flush=True);continue
            more=unlisted(r['seen'],B[t]['pages']) if t in B else []
            report(name(t,how),[f'opens {", ".join(more)}: add it to its pages in tests/areas.json'] if more else [],r['sec'])
            if t not in B: print('        add to tests/areas.json: '+json.dumps({t:{'pages':unlisted(r['seen'],[]),'3d':True}}),flush=True)
    # a test that failed beside others gets one more try on its own: some depend on how fast the machine draws
    for t,how in sorted(again,key=str):
        r=launch(t,how,apart);v=verdict(r['code'],r['text']);report(name(t,how)+('' if v else ' (failed once, passed on its own)'),v,r['sec'])
    print(f"\n{'FAILED: '+', '.join(bad) if bad else 'All passed'}. {len(todo)+len(quick)} run in {round((time.time()-b)/60,1)} min, {jobs} at a time, or {jobs*QUIET if apart else 1} small ones.")
    sys.exit(bool(bad))
if __name__=='__main__': main()
