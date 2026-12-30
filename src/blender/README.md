# 3D park model

`./build.sh model` (needs `pip install bpy pillow shapely`) runs `gen.py` for the park pack and `glb2json.py`, which writes the app's `park.json`. Then run `./build.sh`, `python3 tests/model.py` and the other tests.

- Footprints: OpenStreetMap only (`parks/<park>/footprints.json`, `src/data.txt`). `tests/model.py` fails if a building moves more than 0.15 m off its OSM ring.
- Heights, colours, roof styles and window rhythm: `parks/<park>/model.json` (heights estimated; the style is generic and illustrative).
- `park.blend` is the scene the last export came from, for looking at in Blender.

## Rolling back to the model from Android test build 80

The model before the December 2026 Blender rebuild is commit `9908451` (branch `claude/project-thread-5r6nx0`). From the repo root:

    git checkout 9908451 -- park.json src/blender src/template3d.html src/build.py build.sh
    git rm -r --cached -q parks/epic-universe/model.json parks/epic-universe/footprints.json tests/model.py src/blender/park.blend src/blender/README.md
    ./build.sh && ./build.sh app

A copy of that `park.json`, its `.blend` and sources is also in the project files under `map-backup/build80/`.

## Windows

`windows.py` draws `tex/windows.jpg`, a 4 x 4 atlas of generic window designs (Paris tall windows with shutters or an iron balcony, hotel grid, glass bay, arched, shopfront, timber, pointed arch, square, modern band, stone-mullioned leaded window, timber balcony, arched plank door). Each land's `facade` in `model.json` picks cells, sizes, bay spacing and storey height; each window is one textured quad 5 cm in front of the wall.

## Land and special options

`model.json` can also give a land steep slate roofs (`roofStyle: steep`: hipped roofs with real ridges over the rectangles that fit inside the OSM footprint, on a flat deck), chimneys, a second wall finish (`wallAlt`), plain show-box colours (`showWall`, `showRoof`) and a facade plinth and door. Specials add a themed face to a show building (`front`), square towers (`keeps`), round turrets (`towers`), a windmill and a spire over a gate (`needle`). Spots and sizes are estimates from photos; the shapes are generic, never traced from photos or artwork.

A building whose OSM outline is a multipolygon gets its inner rings (open courtyards) as `holes` in `footprints.json`, and an unnamed one can be styled by its OSM `ref` (Super Nintendo World's Super Mario Land Building). Its special `terraces` draws layered-earth walls with a grass lip on the outer ring and around each courtyard, a deck with the courtyards left open, and stepped blocks with grass tops, bushes and plain coloured blocks on the rectangles that fit. Other specials: `peak` (a tall stepped hill), `mushroom` (spotted dome), `castle` (body with a hipped roof and round towers with cone roofs), towers with cone 0 (flat top with battlements), `front.crenels`, `temple` (stepped block) and `waterfall`. Land `zones` restyle an area inside a land (the jungle huts). All spots, heights and colours of these are estimates.

More specials (December 2026, from the owner's photos): `arch` turns a land gate into a solid triumphal arch with one round-headed passage along a mapped walkway (no reliefs or statues), `pavilion` draws a glass pavilion with corner columns and a gilded cornice, `ribDomes` puts ribbed glass domes on the lobes of a ride outline, `barrels` and `plane` add a big barrel and a plain crashed plane, and a land zone can use `roofStyle: thatch` for round huts. Spots, sizes and heights are estimates.

`steps` makes a building's roof step down towards its ends (cut lines across the OSM outline, each with a height), with `cope` (coping colour), `glassBays` (x, y, radius of tall glass stretches of the front) and `penthouse` (glazed roof block with a hipped metal roof). `vaults` puts a barrel-vault glass roof on a flat one. Heights and lines are estimates; the outline stays OSM.

`ground` on a land draws paving only near mapped walks, squares, canopies, buildings and water; the rest of the land's outline is lawn (illustrative, OSM has no surface there). `canopy` on a land or special styles OSM canopies (colours, raised middle, corner `pillars`, paved `pad`), `facade.houses` splits long street fronts into town houses in different stone tones, `passage` opens the ground tier of a stepped tower along a mapped walk, `crags` are rock spires and `gables` arched timber fronts on a building, and `statues` are tall plain-shaped figures at OSM artwork points. `trees` on a land gives the shares of the tree shapes (`conifer`, `slim`, `round`; the rest is the default tree); the app places them on the surveyed tree points.

Coaster tracks are drawn by the app, not by this script. The app joins the OSM pieces of a track into one smooth line with heights from the OSM layers; the pack's `park.json` `coasters` gives a mapped circuit its height profile, colours, supports and trains (`src/core/track.js`, tests in `tests/test_track.mjs`).

Missing OSM water, planting and trees are added to `src/data.txt` with `tools/osm-check/make_nature.py`.

`portal` turns a land gate into a walk-through portal on its OSM outline: `walk` (front mouth, back mouth, along the mapped walkway), `open` (tunnel width), `rings` (half-round bands from the opening outwards: width, how far it stands out, colour), `studs`, `orb`, `backRing`, `body` (`h`, colours, `rough` > 0 for rockwork), `aisles` (other mapped walks through the outline) and one landmark on top: `pipes`/`cubes`/`trees`, `lookout`, `needle` with `limbs` and `crags`, `column` (and a plain metal `frame` on the land side) or `lattice`. Shapes are generic; sizes and heights are estimates.

Dressing for themed buildings: `checks`, `pyramids`, `pipes`, `ballTrees`, `palms`, `scrims`, `doorways`, `ruins`, `banners` and `coneHouse`; the field order is in `dress()` in `gen.py`. `terraces.outer` paints the backstage walls plain (layered earth stays within `strataNear`), `terraces.clear` keeps spots free. `groundPaint` paints the ground inside a mapped courtyard. All of it is illustrative and placed by eye.

`ghost` marks walk-through structures (gates, unnamed upper-level buildings) so the app never takes one for the place you are at. They are drawn solid like everything else: the app itself clears a narrow band along the walk drawn now, wherever that walk passes under a building (`seePaths`, `seeThru` in `src/template3d.html`).

`parks/<park>/props.json` holds set pieces that have no OSM outline: ride entrances, small landmarks and rides without a building. Each piece has `at` (map x, y), `face` (the way its front looks) and `parts`, simple shapes in metres in the piece's own frame (x to the right as you face it, y away from you, z up); the list of parts and their field order is `part()` in `gen.py`. `mirror` draws its parts on both sides of the middle, `copies` repeats them at offsets. `artwork: true` replaces the app's plain statue at an OSM artwork point. `spinRides` are rides whose arm turns: `spots` (x, y, start phase of each copy), `hub` height, `tilt` of the turning plane, `low` (the side where the arm comes down), `turn` (seconds per turn) and `parts` in the arm's frame (x along the arm, y across, z along the axle). The app turns them while the map is moving and keeps them still with reduced motion. Generic shapes only: no logos, lettering or characters.

More building options: `front.top`, `front.depth` and `front.mansard` make the themed front of a show building lower than the plain box behind it (the build tells the app, `PACK.model.lowFronts`, so seasonal lights and garlands hang at the front's own height); `bays` (x, y, width, depth, eaves, gable rise) add projecting gabled bays to the nearest wall, `balconies` (x, y, width, height) timber balconies, `tents` (x, y, radius, eaves, top, sides) marquee roofs in `tentColors`, and a seventh number on a `keeps` entry puts round turrets on that tower's corners. An unnamed OSM building without a `ref` is styled by the key `@x,y` of its first corner in `data.txt`. `lowWall` on a land colours its OSM walls in the app.

More than one park: `./build.sh model <park-id>` builds one park's model (`park.json` for Epic Universe, `<park-id>.json` for the others), and `python3 tests/model.py parks/<park-id>` checks it. Only `park.blend` is kept in the repo.

Options for parks with a lot of nature (first used by Animal Kingdom; everything sits on OSM outlines, shapes and unlisted heights are estimates): `greens` tints planting by its OSM kind (`wood`, `meadow`, `marsh`, `sand`; `order` = which one is drawn on top), `tracks` draws unpaved vehicle roads and railways on their OSM centre lines, `woods.mix` gives the shares of tree shapes for the app's scattered woodland trees. As specials on a building outline: `mountain` (`peaks`: x, y, height, reach, steepness; `edge` height at the outline, `snow` line) and `greatTree` (`at`, `h`, `trunk` and `crown` radius; a plain tree with nothing carved in it).

Rock over mapped roofs (first used by Animal Kingdom's Pandora; outlines OSM, heights and shapes estimates, checked by eye against photos, never copied from them): a special on an OSM roof can have `rock` (`z` = foot, widest, top in metres; a foot above the ground makes it float; `foot` = its width there, `knobs`, `moss`, `drip`), `mountain` with `columns` (upright rock columns: size, height jump) and `pillars`, or its own `canopy`. The land's `rockwork` gives the colours. `vines` ties rocks together with root bundles (rock to rock, never as legs to the ground) and `falls` adds falling water over mapped water. `noTrim` keeps seasonal lights off a plain ride box; mountains and great trees are left out by themselves, and a `greatTree` gets its lights wound round the crown.

Roofs over the whole outline: `roofStyle: hipped` slopes the roof up from every wall of the OSM footprint and meets in ridges (`full_roof()`), so wings and corners never sit as loose blocks on a flat deck. `roofPitch` is the slope, `roofRise` the most a roof may rise. Prefer it to `steep` for new parks.

Tidy hipped roofs on stepped outlines: `roofTidy` (metres, in a land or a special) leaves out steps of the wall smaller than that when the roof is made, so no slivers appear; `roofDeck: [area, rise]` gives buildings above that area (m²) a flat deck after `rise` metres of slope instead of one huge peak.

More parts for `props.json` pieces: `pagoda` (`[x, y, width, z, tiers, tier height, wall, roof, trim]`), `flags` (`[from, to, sag, count, colours, size]`), `lit` (`[x, y, width, bottom, top, atlas cell, [left, bottom, right, top]]`, a window from the shared window designs that glows at night like the buildings' own; the last list is the share of the cell to show) and `turn` with a quarter or free angle. `clear` (metres) keeps the app's illustrative trees out of the space in front of a piece. Rails take `tieGap`, the distance between ties: wider gaps save a lot of data on a long railway.

`seedSkips` in `model.json` lists building numbers (their place in the pack's map) that left the list, for example because a building became a roof on posts (`shelters` in `osm.json`). The buildings after them then keep their wall and roof tones.

`playColor` in `model.json` (a hex colour): the ground of mapped play areas, for a park whose play areas shouldn't have the usual one. Colours are by eye.

Open-air seating (`stands` in `model.json`, first used by Animal Kingdom; the outline comes from an OSM `theatre:type=amphi` way, rows and heights are estimates): `outline`, `front` (the line nearest the water or stage; the rows step up away from it), `rows`, `depth`, `rise`, `lower` (how many rows are stone, the rest are timber), `aisles` (middle lines of the stairs), `keep` (mapped walks left free) and `colors`. A level deck fills what is left of the outline at the back. `clear` in `model.json` (`[x, y, r]`) keeps the app's illustrative trees off it. A mountain's `snow` can also be `[from, to]`: streaks of white paint that grow denser with height.

`glb2json.py` stores normals as signed bytes and drops mesh names; the app reads both the old and the new form.

Curved-roof halls and straw awnings (first used by Animal Kingdom's Pandora): `vaults` on a flat roof can take `vaultBay` (metres between ribs) and `vaultPatch` (a second colour for weathered panels). `props.json` parts `thatch` (`[x0, x1, back y, front y, back z, front z, colour]`, a straw awning with a ragged edge) and `paint` (`[[[x, z]...], y, width, colour]`, a painted ribbon on a wall).

Ground layers whose texture lies flat over the map are stored without texture coordinates: `glb2json.py` notes the tile size on the node (`extras.uvs`) and the app fills them in. This saves about 0.3 MB on a large park.

Parts first used by Hollywood Studios: `plate` (`[[x, z]...], front y, back y, colour, edge colour`: a flat shape standing upright, such as a sign fin, a wing or a stepped wall top), `hips` (`x, y, [[width, depth, z]...], colour, top colour`: a tapering block from ring to ring) and a fifth value under 1 in a `domes` entry for a low dome without a finial. `tallpalm` is a slim street palm for the `trees` shares of a land. A roof level with fewer than three corners is skipped, so steep hipped roofs may rise as far as they like.

Open-air theatre (`archHall` in a building's `special`, first used by Hollywood Studios): one wide arched roof on lattice arches with open sides, a cloth screen with a scalloped edge in the front arch (`screen`, plain `cloths` on it), bench rows and a stage house with nested arches (`stage`, `bands`, `curtain`). The floor slab is the OSM outline; the field list is in `arch_hall()` in `gen.py`. Add `noTrim` so the app hangs no roofline lights where there is no flat roofline.

Hotel hall with leaning sides (`slantHall` in a building's `special`, first used by Magic Kingdom): room storeys behind sloping concrete frames, solid slabs and a set-back glass wall at both ends, openings that a railway runs through. The fields are explained at `slant_hall()` in gen.py. It stands on a plinth in the mapped outline; parts of the outline beside the hall become low blocks. Its windows light up at night like all others.

Hotels and other big buildings with many equal rooms (`lodge` in a building's `special`, first used by Magic Kingdom): the mapped outline is cut into wings of different height, each with its own flat, hipped or gabled roof, dormers, gables, turrets, chimneys and glazed stair strips. The fields are explained at `lodge()` in gen.py. gen.py builds walls and roofs; the room fronts (balconies, railings, posts, windows, dormers, gables) are only listed in the building's extras `front`, and the app draws them from that list (`src/core/fronts.js`), so a hotel costs the model 5 to 25 KB. How they look comes from `fronts` in `model.json`: colours of wall, trim, glass, rail and roof, balcony `depth`, `win` (share of the bay that is window), `posts` (`every` so many bays, width `w`, from `d0` to `d1` metres off the wall, `foot` = down to the ground), `bars` and `boards`. Glass lights up after dark, room by room. `tests/test_fronts.mjs` keeps them within 90,000 triangles a park. Storeys, heights and colours are estimates unless the survey has them; no signs, murals or patterns.

Tracks below ground (`trenches` in `model.json`): `line` (`[x, y, floor height]` along the mapped track), `half` (half the width), `cover` (outlines of mapped bridges where the ground stays closed) and `colors` (wall, floor, cope, rail, post, portal). Every ground layer is cut open there, a bridge over it lies level with the walk, the app's endless ground gets the same hole and its illustrative trees stay out. Only for tracks that OpenStreetMap maps below ground; depth and width are estimates. `tests/model.py` checks that no ground covers the open part. The coaster's height profile (`coasters` in `park.json`) has to go down with it (`tests/test_trench.mjs`).

`rail` in a land draws that land's mapped fences as thin railings in that colour.

Big ball (`sphere` in a building's `special`, first used by EPCOT; the outline comes from OSM, the pattern is plain facets): a ball of raised triangles standing on legs, with the space under it open.

Guideways (`beams` in `model.json`): draws mapped rail lines as a raised beam on pillars, such as a monorail. The lines are OSM ways; height and pillar spacing are estimates.

Raised blocks and roofs (`masses` in a building's `special`): `ring` (map points on the building's own outline), `top` (height of its walls), `base` (where they start, the building's height when not given), `style` `flat` or `hipped` with `pitch`, `rise` and `eaves`, `crenels`, and the colours. The build stops if a block leaves the outline, so take its points from `footprints.json` instead of guessing a box and an angle.

Other parts of an outline: `fins` (`w`, `h`, `color`) draws the parts narrower than `w` metres as free-standing walls; `low` (`ring`, `h`) keeps a part as a low base under a set piece. `rows` in a `canopy` puts posts along both long sides, for a narrow canopy that the 6 m grid of posts misses.

Fronts and roofs in `props.json` that belong to a building must stand on one of its mapped walls: take `at` and `face` from the wall. `python3 tests/placement.py parks/<id>` finds pieces that hang over, sit crooked or run into each other.

Trains through buildings: `station` in a building's `special` makes a raised station that the mapped railway lines run through (closed ground floor, platforms, posts, flat roof, covered ramps); its fields are explained at `station()` in gen.py. `mouths` in `model.json` lists the ids from `movers.json` whose line gets a dark framed tunnel opening wherever it enters or leaves a building (`mouthFrame` = colour of the frame). `tests/rides3d.py` fails when a moving vehicle has no room along its line. Only the lines and outlines are mapped; opening sizes, platform heights and posts are estimates.

Cable cars (`cables` in `movers.json`): `mover` (the id whose line and heights the rope follows), `grip` (height of the rope above the cabin's floor level), `towers` (map points, OSM `aerialway=pylon`) and colours. Rope and cabins use the same line and heights, so give every cabin of one line the same `heights`; more points in `z` make the rope sag between its towers. Heights and tower shape are estimates.

Doors: every building with room for one gets its doors from `plan_doors()`. First come the doors mapped in OpenStreetMap (`doors.json`), each on the nearest wall that has free room in front of it; then entrances on walls along a mapped walkway; the backs get a plain service door, and a small kiosk a serving counter with a short awning. A door always reaches the ground and never opens into water or a neighbour. A building with a themed entrance of its own (a set piece, `doorways`, `gables`, an entrance look) keeps that one. `door` in a land's palette picks the kind (`glass`, `timber`, `stone`, `steel`, `shop`), `noDoors` in a special leaves a building without. Their pictures are the last cells of the window atlas (`windows.py`), and each building's `doors` extra lists them (x, y, angle, kind) for the tests. Where OpenStreetMap maps no door, its place is an estimate.

Room to move: `off_walk()` keeps canopy posts out of the middle of mapped walks, bridges lie level with the walks (`G_bridge`), and the model tells the app how much room each tree near a wall has (`room` on `P_tree`), so crowns stay out of roofs.

Windows and doors that something covers: at the end `drop_cut()` leaves out every painted window or door that a set piece, a wing or a roof cuts in half or hides (awnings, posts and porches don't count). In `props.json` a door is `["door", x, y, width, height, frame, round, bottom]`; the build stops when a height stands where `round` belongs.

Trails with rocks and planting of their own (a water garden, an exploration trail): in `osm.json` `ground` names the mapped areas that get their own surface, `streams` = mapped streams with a width in metres, `woods.areas` / `woods.clear` = where trees may stand. In `model.json` `rocks.crags` = [{ `at`: a point in a mapped rock outline, `peaks`, `columns`, `gap` (kept open along mapped walks), `rock`, `moss`, `arches`, `falls`: [x, y, width, way it faces] }] (outlines are survey data, heights are estimates), `greens.<ground>` can have `walk` (the walk's own colours there), `bridge`, `shrubs` (step in metres) and `cut`; `woods.size` scales the trees. Prop part `clump` = a leafy mound.

A roof outline with a courtyard (an OSM hole) keeps it open under `mountain` rock too. Rock round a coaster or flume: `rocks.crags` and a building's `mountain` take `track` (the ride's id): the rock stays below the open track with a bank up either side and closes over the stretches that `park.json` marks `inside`. `half` = metres kept free either side of the line (2.3), `bank` = steepness of the bank (2.4). `buttes: [[x, y, half width, top], …]` are tall weathered rocks standing on it, `sides` their number of sides (9), `cap` the colour of their tops. A trench is always left open in the rock.

A roof over a ride: `canopy.over` (the ride's id) makes the roof follow the track underneath, at least `clear` metres above it; `droop` = how far its edges hang lower, `step` = size of its pieces, `gap` = metres between posts. `tests/rides3d.py` checks that it is above the track everywhere.

Embankments (`beams` with `solid`): `tieGap` = metres between the ties (1.5); a larger one saves faces.

No two faces in one plane: a building part mapped inside a bigger outline stands a few centimetres proud of it (`part_of()`), and painted ribbons lie in layers. `python3 tests/clean3d.py parks/<id>` finds faces that would flicker, posts on walkways, doors in the wrong place and large faces as red as the route.

Large parks (first used by Magic Kingdom), to stay under the size limit: `plain` on a building or land (`true`, or a number of dark window bands) leaves out doors, windows and roof edge, for backstage halls and far hotels; `style.panels: false` = no upright joints on walls; `rocks.step` and a crag's `outline` = coarser rock; `paths.tol` and `canopy.tol` = how far a drawn edge may cut a mapped bend; `tracks.rail` `names`, `skip` (`[x, y, radius]`, left out near a raised station) and `tol`; `trenches[].step` = length of a trench's pieces. `glb2json.py` stores every ground layer on one shared 16-bit grid and notes the colour of a one-colour layer on its node (`extras.tint`), which the app fills in.

`beams` can be a list: each entry takes the lines whose OSM name is in `names`, with `heights` (`at`, `z`: metres from that point and height, for a line that comes down to the ground), `solid` (an embankment, open where a walk passes under it), `tol`, `step` and `head`. All heights are estimates.

`props.json` part `spun` is `turn` with one colour per step of the profile (a dome with a coloured band). `arch_gate` keeps its rows and passage inside the arch, so no two faces share a plane.

Open shelters (`shelter` in a building's `special`, first used by Magic Kingdom's boat landings): the mapped outline becomes a floor under slim posts with braces, a beam and gabled metal roofs instead of a closed block. Posts leave mapped walks open. `roofs` lists the gables (`line` = ridge, `half` = half width, `h`, `rise`, `over`, `ends`, `side` for a raised middle roof with low glazed sides), `flat` adds a flat roof over the whole outline; the fields are explained at `shelter()` in gen.py. Add `noTrim`: there is no wall to hang lights on.

Boat landings (`docks` in `model.json`): the app draws every mapped pier (`PR` in `extra.txt`) as a planked deck level with the walks, with a timber edge, a dark fender and mooring posts on the sides that look onto open water; nothing of this counts towards the size of the model. Colours: `deck`, `edge`, `fender`, `pile`, `cap`, `rail`. `decks` are extra planked outlines (map metres) that join a pier to its shelter; `rails` are railings, best the exact mapped fences (they open where a mapped walk goes through); `benches` (`x, y, angle`), `lamps`, `dolphins` (mooring piles in the water) and `rings` (life rings, `x, y, angle`) are points. The walks and squares of the model stop at these decks. Without `docks` piers stay plain brown slabs.

Volcano Bay additions: `tiki` in a building's `special` = an open hut with posts and a thatched hip roof on the mapped outline. `cascades` = `{ at, heading, w: [top, foot], max? }`, waterfalls that run down the rock from a point; they are a mesh of their own (`R_falls`), so the app can light them after dark. `mossUp` in the rock options = moss only on flat ledges. `track` on a crag may be a list, each entry a ride's id or `[ride, half width, bank]`: the rock keeps clear of all of them. Heights and rock shape are estimates from photos.
