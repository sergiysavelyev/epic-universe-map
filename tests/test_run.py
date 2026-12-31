# Unit tests for the test picker (tests/run.py): what a change to the pages or files makes it run.
#   python3 tests/test_run.py
import json,os,sys,unittest
sys.path.insert(0,os.path.dirname(os.path.abspath(__file__)))
import run as R

PACK={'id':'p','hours':{'open':'9:00'},'transit':[{'mover':'ferry'}],'model':{'heights':{'Hall':9}},
      'movers':[{'id':'ferry','line':[[0,0],[9,0]]},{'id':'truck','line':[[0,0],[5,0]]}],'coasters':[]}
TRACK='const PARKTRACK=(()=>{\n  return {layout:1};\n})();'
JS=['const RAW=`B|Hall|x`;','PACKLINE','let DONE={};const S={step:0};','function route(a){return a+LEVEL}','const LEVEL=2;',
    '// how roofs are drawn','function roofs(m){','  const q=PARKTRACK.layout;S.step;return m}','function plan(){','  DONE[1]=2;roofs(1)}',
    'window.__map={roofs,','  plan,DONE};']
AREAS={'drawing':['function roofs('],
       'browser':{'loada.py':{'pages':['a.html']},'loadb.py':{'pages':['b.html']},'both.py':{'pages':['a.html','b.html']},
                  'look.py':{'pages':['a.html'],'3d':True},'lookb.py':{'pages':['b.html'],'3d':True}}}
TEXT={t:'' for t in AREAS['browser']}

def page(pack=None,edit=lambda s:s,css='.x{color:red}',track=TRACK):
    js='\n'.join(JS).replace('PACKLINE','const PACK='+json.dumps(pack or PACK)+';')
    return edit('<style>\n%s\n</style>\n<script>\n%s\n%s\n</script>'%(css,track,js))
def comp(new,old=None,**k): return R.compare(old or page(),new,AREAS['drawing'],k.get('ot',{'track.js':TRACK}),k.get('nt',{'track.js':TRACK}))

class Compare(unittest.TestCase):
    def only3d(self,c): self.assertEqual(c['app'],[]);self.assertTrue(c['3d'])
    def app(self,c): self.assertTrue(c['app'])
    def test_same_page(self): self.assertEqual(comp(page()),{'app':[],'3d':[]})
    def test_building_heights_are_3d(self): self.only3d(comp(page({**PACK,'model':{'heights':{'Hall':12}}})))
    def test_hours_are_app(self): self.app(comp(page({**PACK,'hours':{'open':'8:00'}})))
    def test_a_truck_line_is_3d(self):
        m=json.loads(json.dumps(PACK));m['movers'][1]['line'][1]=[7,0];self.only3d(comp(page(m)))
    def test_a_ferry_line_that_guests_ride_is_a_route(self):
        m=json.loads(json.dumps(PACK));m['movers'][0]['line'][1]=[7,0];self.app(comp(page(m)))
    def test_drawing_function_is_3d(self): self.only3d(comp(page(edit=lambda s:s.replace('return m}','return m*2}'))))
    def test_drawing_function_that_starts_using_app_state_is_app(self): self.app(comp(page(edit=lambda s:s.replace('S.step;return m}','DONE[1];return m}'))))
    def test_drawing_function_that_starts_changing_app_state_is_app(self): self.app(comp(page(edit=lambda s:s.replace('S.step;return m}','S.step=4;return m}'))))
    def test_drawing_function_that_starts_saving_is_app(self): self.app(comp(page(edit=lambda s:s.replace('return m}','localStorage.x=1;return m}'))))
    def test_a_field_named_like_an_app_function_is_not_app(self): self.only3d(comp(page(edit=lambda s:s.replace("return m}","m.route=1;m.t='plan';return m}"))))
    def test_app_list_spread_into_drawing_is_app(self): self.app(comp(page(edit=lambda s:s.replace("return m}","return [...DONE]}"))))
    def test_new_helper_used_only_by_drawing_is_3d(self):
        self.only3d(comp(page(edit=lambda s:s.replace('function roofs(m){','function gable(z){return z}\nfunction roofs(m){\n  gable(1);'))))
    def test_new_helper_used_by_the_plan_is_app(self):
        self.app(comp(page(edit=lambda s:s.replace('function roofs(m){','function gable(z){return z}\nfunction roofs(m){\n  gable(1);').replace('  DONE[1]=2;','  DONE[1]=gable(2);'))))
    def test_later_change_to_that_helper_is_3d(self):
        e=lambda body:lambda s:s.replace('function roofs(m){','function gable(z){return '+body+'}\nfunction roofs(m){\n  gable(1);')
        self.only3d(comp(page(edit=e('z*2')),old=page(edit=e('z'))));self.app(comp(page(edit=e('DONE[z]')),old=page(edit=e('z'))))
    def test_code_that_nothing_uses_is_app(self): self.app(comp(page(edit=lambda s:s.replace('const LEVEL=2;','const LEVEL=2;\nconst idle=3;'))))
    def test_new_code_without_a_name_is_app(self): self.app(comp(page(edit=lambda s:s.replace('const LEVEL=2;','const LEVEL=2;\nplan();'))))
    def test_other_function_is_app(self): self.app(comp(page(edit=lambda s:s.replace('a+LEVEL','a-LEVEL'))))
    def test_constant_is_app(self): self.app(comp(page(edit=lambda s:s.replace('LEVEL=2','LEVEL=3'))))
    def test_map_data_is_app(self): self.app(comp(page(edit=lambda s:s.replace('B|Hall|x','B|Hall|y'))))
    def test_style_is_app(self): self.app(comp(page(css='.x{color:blue}')))
    def test_whole_line_comment_is_nothing(self): self.assertEqual(comp(page(edit=lambda s:s.replace('// how roofs','// where roofs'))),{'app':[],'3d':[]})
    def test_name_shown_to_tests_is_3d_at_most(self): self.assertEqual(comp(page(edit=lambda s:s.replace('={roofs,','={roofs,LEVEL,')))['app'],[])
    def test_new_code_shown_to_tests_is_app(self): self.app(comp(page(edit=lambda s:s.replace('={roofs,','={roofs,go(){DONE={}},'))))
    def test_drawing_module_is_3d(self):
        t=TRACK.replace('1','2');self.only3d(comp(page(track=t),nt={'track.js':t}))
    def test_module_the_plan_uses_too_is_app(self):
        use=lambda s:s.replace('a+LEVEL','a+PARKTRACK.layout');t=TRACK.replace('layout:1','layout:2')
        self.app(comp(page(track=t,edit=use),old=page(edit=use),nt={'track.js':t}))
    def test_new_module_for_the_drawing_is_3d(self):
        m='const PARKGROUNDS=(()=>{\n  return {lawn};\n})();\nif(typeof module)module.exports=PARKGROUNDS;\n'
        self.only3d(comp(page(track=TRACK+'\n'+m,edit=lambda s:s.replace('S.step;return m}','PARKGROUNDS.lawn;return m}')),nt={'track.js':TRACK,'grounds.js':m}))
    def shared(self,part,new):
        M='const PARKMOVERS = (() => {\n  function between(a) {\n    return at(a)+1;\n  }\n  const at = a => a*2;\n  function cars(p) {\n    return p;\n  }\n  return { between, cars };\n})();\n'
        W=M.replace(part,new);self.assertNotEqual(M,W);use=lambda s:s.replace('a+LEVEL','PARKMOVERS.between(a)').replace('S.step;','PARKMOVERS.cars(1);')
        return comp(page(track=W,edit=use),old=page(track=M,edit=use),ot={'movers.js':M},nt={'movers.js':W})
    def test_part_of_a_shared_module_the_routes_use(self): self.app(self.shared('at(a)+1','at(a)+2'))
    def test_part_that_part_uses(self): self.app(self.shared('a*2','a*3'))
    def test_part_only_the_drawing_uses(self): self.only3d(self.shared('return p;','return p+1;'))
    def test_name_handed_out_by_a_shared_module(self): self.only3d(self.shared('between, cars }','between, at, cars }'))
    def test_new_pack_part_only_the_drawing_reads_is_3d(self):
        self.only3d(comp(page({**PACK,'grounds':{'lawn':1}},edit=lambda s:s.replace('S.step;return m}','PACK.grounds;return m}'))))
    def test_new_pack_part_the_app_reads_is_app(self):
        self.app(comp(page({**PACK,'grounds':{'lawn':1}},edit=lambda s:s.replace('a+LEVEL','a+LEVEL+PACK.grounds'))))
    def test_page_without_a_pack_is_app(self): self.app(comp(page(edit=lambda s:s.replace('const PACK=','const PCK='))))
    def test_pack_that_shares_its_line_is_app(self): self.app(comp(page(edit=lambda s:s.replace('};\nlet DONE','};const X={};\nlet DONE'))))

SAME={'app':[],'3d':[]};D={'app':[],'3d':['model']};A={'app':['x'],'3d':[]}
def pick(files,pages,text=None): return R.pick(files,{'a.html':SAME,'b.html':SAME,**pages},AREAS,{**TEXT,**(text or {})})
class Pick(unittest.TestCase):
    def test_3d_change_in_one_park(self): self.assertEqual(set(pick([],{'b.html':D})),{'lookb.py'})
    def test_app_change_in_one_park(self): self.assertEqual(set(pick(['parks/b/dining.json'],{'b.html':A})),{'lookb.py','loadb.py','both.py'})
    def test_shared_change_runs_all(self): self.assertEqual(set(pick(['src/template3d.html'],{'a.html':A,'b.html':A})),set(TEXT))
    def test_unknown_file_runs_all(self): self.assertEqual(set(pick(['server/x.js'],{})),set(TEXT))
    def test_build_rules_run_all(self): self.assertEqual(set(pick(['apps/mobile/package.json'],{})),set(TEXT))
    def test_unknown_data_file_runs_all(self): self.assertEqual(set(pick(['extra.json'],{})),set(TEXT))
    def test_docs_run_nothing(self): self.assertEqual(pick(['README.md','parks/README.md','tools/x.py','.github/workflows/a.yml'],{}),{})
    def test_edited_test_runs(self): self.assertEqual(set(pick(['tests/both.py'],{})),{'both.py'})
    def test_edited_helper_runs_its_users(self): self.assertEqual(set(pick(['tests/helpers.py'],{},{'both.py':'from helpers import route','look.py':'import both as B'})),{'both.py','look.py'})
    def test_file_a_test_reads(self): self.assertEqual(set(pick(['parks/b/props.json'],{},{'look.py':"open('../parks/%s/props.json')"})),{'look.py'})
    def test_test_that_is_not_on_the_list_runs(self): self.assertIn('new.py',pick([],{'b.html':D},{'new.py':''}))
    def test_removed_test_does_not_run(self): self.assertEqual(pick(['tests/gone.py'],{}),{})

class Result(unittest.TestCase):
    def test_fail_line_counts_even_with_exit_code_0(self): self.assertEqual(R.verdict(0,'PASS a\nFAIL b\n'),['FAIL b'])
    def test_crash(self): self.assertTrue(R.verdict(1,'PASS a\nTraceback\nKeyError: 1'))
    def test_pass(self): self.assertEqual(R.verdict(0,'PASS no FAIL here\nok x\n'),[])
    def test_page_not_on_the_list(self): self.assertEqual(R.unlisted({'/a.html','/b.html','/a.json','/x.png'},['a.html']),['b.html'])

class Places(unittest.TestCase):
    def test_a_big_test_waits_for_its_places_and_gives_them_back(self):
        import threading
        room=R.Room(3);now=[0];most=[0];lock=threading.Lock()
        def work(k):
            with room.take(k):
                with lock: now[0]+=k;most[0]=max(most[0],now[0])
                threading.Event().wait(.01)
                with lock: now[0]-=k
        T=[threading.Thread(target=work,args=(k,)) for k in (2,1,1,2,1,2)]
        for t in T: t.start()
        for t in T: t.join(5)
        self.assertLessEqual(most[0],3);self.assertEqual(room.n,3)

if __name__=='__main__': unittest.main()
