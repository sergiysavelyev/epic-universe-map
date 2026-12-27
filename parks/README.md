# Park packs

Every park is a folder here; the app, the planner and the 3D generator hold nothing about any one park. Epic Universe came first, so its map files still sit in `src/` and its page is `index.html` + `park.json`. Every other park keeps everything in its pack and gets its own page, `<park-id>.html` + `<park-id>.json`. All pages come from `src/template3d.html`; Home lists every park and opens the right page.

## Adding a park

1. **Map data.** Download the area from OpenStreetMap (`https://api.openstreetmap.org/api/0.6/map?bbox=...`), write `osm.json` (what belongs to the park), then run `python3 tools/osm-extract/extract.py parks/<id> area.osm`. Nothing is drawn that OpenStreetMap doesn't have.
2. **Pack.** `park.json` (hours, lands, hotels and their early or late hours, arrival, line-skip products, crowd weights, live feed id), `attractions.json`, `dining.json`, `stops.json` (where each stop is) and `steps.json` (its texts). Look up everything that changes and note the source and date.
3. **Walks.** `cd src && python3 route.py --park=<id>` writes `legs.json`, the default walks on the mapped paths.
4. **3D model.** `model.json` (heights, colours, roof styles), then `./build.sh model <id>`. No logos, signs, characters or artwork.
5. `./build.sh`, `python3 tests/model.py parks/<id>`, `python3 tests/placement.py parks/<id>` (roofs and fronts line up with the mapped walls), `python3 tests/clean3d.py parks/<id>` (no flickering faces, posts on walkways or misplaced doors), `node --test tests/test_*.mjs`, and browser tests like `tests/animalkingdom.py` and `tests/twoparks.py`.

## Fields worth knowing

- `group`: the company that runs the park, in plain words (`Disney`, `Universal`). The lists that pick a park (adding a visit, **Preview a park**, moving a visit to another park) keep one group's parks together under its name. A park without one comes last, under "More parks".
- `lineSkip.products`: passes the visitor can buy. `kind: booked` = a return window per ride (`ahead` = how many can be held at once), `anytime` = one walk-up per ride, `alone` = replaces the others. `groups` = rides of which only `max` can be held until the first pass has been used (`name` is what the app calls them). `scheduleName` is the pass's name in the ThemeParks.wiki schedule, which says for each date whether any are left (the app shows no prices). A pack without `products` (Epic Universe) keeps the Express mode.
- `extraHours`: `rides` or `lands` = what is open then; `match` = the name the schedule uses for these hours.
- `attractions.json`: `hours` (`from`, `until`, a time or `sunset-55`) for what closes before the park, or a list of those when it runs in parts of the day (a film shown early and again in the evening); on the day the live feed's hours win. `times` = usual show times. `liveName` = the feed's name when it differs. `building` = the mapped building it is in, when that has another name or stands away from the entrance. `noun` (`trail`, `meet`) and `icon` for what isn't a ride. `pick: false` = not ticked to begin with.
- `mapLook`: palette and label tweaks for one park's map.
- `attractions[].icon`: the glyph from `src/core/icons.js` that shows what kind of ride it is, on every screen and on the map. Set one for every ride that is not a plain roller coaster (`ride`): `boat`, `waterboat`, `safari`, `train`, `carousel`, `kart`, `tour` (slow cars on a track), `cabin` (moves every way), `robotarm`, `flight`, `skyarm`, `spincoaster`, `glider`, `minecart`, `mountain`, `slinkycoaster`, `loopcoaster`, `saucer`, `shooter`, `engine`, `rover`, `cockpit`, `droptower`, and for quiet stops `pencil`, `exhibit`, `film`. Draw a new plain one when none fits; no characters or logos. `tests/test_icons.mjs` checks that each exists. Also `rocket` and `fountain`.
- `places.json` `approx`: park-listed places OSM has no point for, such as stroller rental (`k: b`), with sources and a check date.
- `movers.json` (optional): vehicles that move along mapped lines, such as safari trucks, a train and rafts. List the OSM ways in `osm`, then `python3 tools/osm-extract/movers.py <id> area.osm` fills `line`. `units`, `speed` (m/s), `stops` (`at`, `wait` in seconds), `cars` (shape and length) and `spin` are illustrative, never live positions. Shapes are plain blocks in `shapes`. For a line used both ways, `pair` runs the two directions beside it, `clip` keeps the part inside the map and `fade` is the point where vehicles leave it; `heights` lets a cable car climb out of its station. They stand still with reduced motion. Logic: `src/core/movers.js`. `close: true` joins the two ends of a line that leaves the map. A third number in `fade` is the radius where vehicles are fully gone. Cabins that hang from a rope also need `cables` (src/blender/README.md).
- `coasters[]` options for a road ride such as a test track: `deck` (width of a road slab with low walls), `road` (its colour), `carSize` (`[width, height, length]`) and `trains` (how many run at once; they all rest near the station when the ride stops).
- `lands[].areas`: names of other outlines on the map that belong to this land of the plan (a pavilion, a plaza). In `osm.json`, `within` (map points) cuts a land out of an outline that several lands share.
- `arrival.modes[].xy`: a second entrance. A visit that arrives that way starts there.
- A show whose only start left is around the park's closing time (a night show) is planned last and may end after close. The planner sees this from the show times; nothing to set.
- `ride` on everything that moves (`movers.json`, `coasters` with `cars` in `park.json`, `spinRides` in `props.json`): the id of its attraction. It stops while the park or that ride is closed or down, waiting at its station. `null` = no ride of its own (a cable car, a boat): it follows the park's hours.
- No snow or frost on a park where it does not snow: the winter look only adds lights, garlands and trees.
- Parking garages: a lot mapped as `parking=multi-storey` keeps its levels, outline and light wells (`parking.json` lots `levels`, `p`, `wells`) and is drawn as a building with open sides; level height, piers and painted spaces are illustrative. `osm.json` `parking.roofs` = mapped buildings that are only a roof (a toll plaza, a covered walkway); `parkingWalks: true` in `park.json` adds the walks beside the lots to the router; `lotGo` = where the walk to a lot ends.
- `osm.json` options: `streets: true` counts the park's streets (`highway=living_street`) as walks; `noLabel` keeps a mapped name (shops, food) off the map; `boxes` adds areas outside the walls; `drop` leaves out single OSM objects; `parking.walk` + `parking.walkCut` (two points) = the part of a mapped walk used as the way in from the parking lot.
- `park.json` `solidGaps: true`: the short steps the app adds between walkways, and the edges of plazas, never go through a building's wall. For parks where streets run close behind the shops.
- Land names can be written in full in `model.json` (`Star Wars: Galaxy's Edge`) when two lands end in the same word; the last word alone is enough otherwise.

## Parks on the same day (park hopping)

`links.json` says how guests get from one park to another over the resorts' own transport: one entry per pair of parks, in both directions. Two parks without an entry can still be planned on the same day, but nothing connects their days.

- `options[]`: each way there. `modes` names the `arrival.modes` entry of each park that stands for its stop, so the walk to the stop and from there to the gate come from that park's own map. `min` = usual minutes with the usual wait, an estimate, always shown with ~. `from`, `closed`, `storm`: when it doesn't run. Look these up again and set `checked`.
- `groups`: the ticket and parking lines for one company's parks.
- Route pictures: give an option an `osm` entry and run `python3 tools/osm-extract/links.py area.osm`, which writes `links-lines.json`. Nothing is drawn that OpenStreetMap doesn't have; an option without `osm` has no picture.
- The rules (order, when to leave, when you get there) are in `src/core/hops.js`, tested by `tests/test_hops.mjs`; the screens by `tests/parkhop.py`.
