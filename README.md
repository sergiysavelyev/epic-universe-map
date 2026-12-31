# Epic Universe Day Map

A phone-first 3D map and day planner for one visit to Universal Epic Universe (Saturday, December 19, 2026), built for a Galaxy S25 Ultra in Chrome.

**Live site:** https://sergiysavelyev.github.io/epic-universe-map/
(`lite.html` is a lighter 2D version for weak signal or older phones.)

**Android test app:** [download the latest APK](https://github.com/sergiysavelyev/epic-universe-map/releases/download/android-test/park-day-map.apk) on the phone. Install steps are in [apps/mobile/README.md](apps/mobile/README.md).

## What it does

- **Home** (the start screen): your upcoming visits as cards with a countdown, centred on the screen, and one **Add a visit** card at the bottom. Adding opens a full-screen page: pick a day on a compact month calendar, then the park (from the park packs in `parks/`). Tap a visit to open the map and plan. A visit's pencil opens a full-screen page with **My day** (its picks, food and arrival), the same calendar to move it, and Remove. The house button (or the phone's Back) returns home. Pop-ups have no close buttons: they swipe away. Visits are saved on the phone only. Opening `index.html#map` goes straight to the map.
- **Visit day hours and arrival:** a day that isn't today is planned from opening, or from your own arrival time (**My day** › When you get there), using that date's hours from the park's published schedule (ThemeParks.wiki) or the pack's usual hours, labelled as an estimate. Live waits and closures only apply on the day itself.
- **3D park model** built in Blender from OpenStreetMap survey data: buildings, roofs, water, gardens, trees, lamps, fountains, coaster tracks, walls, planters, railings, statues and the parking lots.
- **Your picks and arrival** (the **My day** chip; opens by itself on first visit): choose the rides, shows and lunch break to plan for, with quick picks (Everything, Big thrills, Family) and a shortest-rider height filter. Choose how you arrive: drive and park, Universal hotel shuttle, rideshare or drop-off, walk from a nearby hotel, or the Helios Grand hotel entrance. Changing picks mid-visit re-plans the rest of the day and keeps finished stops; **Skip this stop** on a stop card drops one. The sheet also holds **Start this day over** (fresh picks, nothing done, car spot forgotten); the date itself is set on the calendar. Progress is saved per date, and each calendar visit keeps its own progress. Saved on the phone only.
- **Bottom bar:** Home, My day, Search and Layers sit in one bar at the bottom of the map, within thumb reach, with the stop bar just above it. Search and layers open upwards from it and swipe down to close.
- **Progress and recap:** ticking a stop shows a small cheer with how many of the day's stops are done. Once every stop is done, a recap card shows rides, shows, the mapped walking distance (an estimate) and the times of each stop; it is also on the plan card.
- **Seasons:** when the visit date falls in a seasonal event listed in the park pack (`seasons`, dates from the park's announcements), the plan card names it, visit cards show a small icon, and the map gets a light tint and twinkling lights in the decorated lands' trees. No park artwork; lights never use red and only twinkle while the map animates.
- **Type and spacing:** four text sizes (12, 14, 16 and 28 px), two weights, and spacing on a 4 px grid.
- **Your own stops and repeat rides:** the **+** on any search result adds that place where it fits best. **My day** is a short list (Rides and shows, Meal, Extra stops, Getting there, Lines); each row opens its own page. Extra stops: Add a stop searches places inside My day, then *Where in your day?* puts it right after the stop you pick (or where it fits best); tap a stop later to move it. The day list ends with an Add a stop row. Ride something again with the repeat button on Rides. The meal has an on/off switch, and tapping the chosen food place again goes back to Any food spot.
- **Extra hours** (in **My day**, when they apply to the date): early entry for eligible guests (Epic Universe: Universal hotel guests, about an hour before opening; only the lands the park opens early are planned before regular opening) and late hours, which appear only when the park's schedule lists an after-hours event or extra evening hours for that date. Rules come from `extraHours` in the park pack, checked December 2026.
- **Thirteen parks:** Disneyland Park (`disneyland.html`), Disney California Adventure (`disney-california-adventure.html`) and Universal Studios Hollywood (`universal-studios-hollywood.html`) in California and ten in Orlando: Epic Universe, Universal Studios Florida (`universal-studios-florida.html`), Islands of Adventure (`islands-of-adventure.html`), the water parks Volcano Bay (`volcano-bay.html`), Blizzard Beach (`blizzard-beach.html`) and Typhoon Lagoon (`typhoon-lagoon.html`), Magic Kingdom (`magic-kingdom.html`), Animal Kingdom (`animal-kingdom.html`), Hollywood Studios (`hollywood-studios.html`) and EPCOT (`epcot.html`). Home lists the visits of all of them; opening one goes to that park's page, and the app starts on the park of today's or the next visit. How to add another: `parks/README.md`.
- **Passes** (parks with `lineSkip.products`, so Animal Kingdom's Lightning Lane): switch on Multi Pass, Single Pass or Premier Pass, and enter the return times you booked. The plan keeps booked times, uses the pass line, and says what to book next and for about when. Sold-out passes and today's next return times come from ThemeParks.wiki. The app never buys or books anything.
- **Crowd level**: on the day, from live posted waits against typical waits. For any other date, an estimate from `src/core/crowd.js` (no network, no keys): day of week and month weights, US holidays and long weekends, Thanksgiving and Easter weeks, holiday periods and local school breaks from `crowdModel` in the park pack, that date's published hours, and the NWS forecast when the date is within about a week. Shown on visit cards, as dots in the day picker and on the plan card, always labelled an estimate; the plan scales expected waits to it.
- **Food stop** (inside **My day**, under the lunch break): pick a place to eat from the park pack's dining list (quick service, table service, snacks, bars; filters for mobile order and reservations), a time slot (lunch, early or late lunch, dinner), ordering ahead in the park app, or a reservation time. Both plans use it: Express moves the meal into time order and keeps a reservation fixed; Smart standby fits rides around it and counts the estimated (or posted, when the live feed has one) line. Data: `parks/epic-universe/dining.json`, located by name from the map data at build time.
- **Two plans**, chosen under **My day** › Lines:
  - **Express plan:** the fixed order built around the Express Pass. Dragon Racer's Rally (not on Express) is at opening.
  - **Smart standby:** re-orders the remaining stops to finish soonest. It also reads the US National Weather Service hourly forecast and plans outdoor rides (which close for lightning and sometimes heavy rain) around storms, re-slots a ride that is down for after it is likely back (after the storm, or a typical 30-minute breakdown), says when a planned ride goes down or comes back, and uses the park's own wait forecasts when the live feed carries them. It uses live posted waits, rides that are down or closed, show times, walking time on the mapped paths and a lunch window. It re-plans every 2 minutes and on every ✓. It only swaps your next ride if that saves 8 minutes or more.
- **Walking routes** on the mapped walkways, including parking to security, **Find** (search any ride, food, shop, restroom or lot and route to it) and **Save my car spot** for the walk back.
- **Done tracking:** ✓ marks a stop finished, later times shift, and Undo/Uncheck fix mistakes. Progress is saved on the phone.
- **AR walking view:** tap **AR** and hold the phone up to see your route drawn on the ground through the camera, with a turn arrow. Uses GPS and the compass, so it is approximate. Camera frames stay on the phone.
- **Night mode** (moon button): a dim, warm map for dark queues. Your route stays red.
- **Live GPS** dot, **compass mode** (map turns with the phone) and **live waits, status and show times** from ThemeParks.wiki, and the hourly weather forecast from the US National Weather Service.

## Project layout

```
index.html, park.json, lite.html   the published site (GitHub Pages serves the repo root)
build.sh                           rebuilds the site from src/
src/
  template3d.html                  the 3D app (three.js r128); placeholders are filled by build.py
  template.html                    the 2D lite app
  core/arview.js                   AR view geometry (no DOM, no park data), inlined by build.py
  core/planner.js                  day planner beam search and wait forecast (no DOM, no park data)
  core/setup.js                    ride picks, presets, height filter, arrival modes and time, park hours per date, plan start, fixed-plan re-timing (no DOM)
  core/visits.js                   the home calendar's visits and month grid (no DOM, no park data)
  build.py                         injects data, stops, routes and the day's steps into a template
  data.txt                         park features from OpenStreetMap (compact, delta-encoded)
  parking.txt                      parking lots, drive aisles and the center walkway
  extra.txt                        walls, retaining walls, railings, shrubs, pier, caves, splash pad
  stops.json                       the 15 stops (entrance points) and route waypoints
  route.py / legs.json             builds and stores the walking leg between consecutive stops
  check.py                         verifies no route crosses a building
  load.py                          reader for data.txt
  blender/
    textures.py                    draws the original wall/roof/ground textures (PIL)
    gen.py                         builds the park model in Blender (bpy) and exports park.glb
    glb2json.py                    converts park.glb into the self-contained park.json the app loads
    EpicUniverseMap.blend          the Blender scene, for editing by hand
parks/epic-universe/               park data pack: park.json (hours, lands, presets, arrival modes, line-skip name)
                                   and attractions.json (heights, ride minutes, typical waits); build.py merges both
tests/                             Playwright checks (headless Chromium with software WebGL)
apps/mobile/                       Android app (Capacitor) around the same web app; see apps/mobile/README.md
tools/app-icon/                    draws the app's launcher icon and splash screen
.github/workflows/android.yml      builds a test APK on GitHub for sideloading
```

## Building

```bash
./build.sh            # rebuild index.html and lite.html after editing src/
./build.sh model      # also rebuild textures and the 3D model (pip install bpy pillow)
./build.sh app        # build the offline bundle for the Android app (cd apps/mobile && npm ci first)
python3 -m http.server 8765    # from the repo root, then open http://localhost:8765/
```

To change the day: edit the `S` list in `src/build.py` (times, titles, directions) and `src/stops.json` (where each stop is). Then run `python3 route.py` and `python3 check.py` in `src/`, and `./build.sh`.

## Testing

```bash
pip install playwright==1.63.0 shapely numpy && playwright install chromium
npm i three@0.128.0 --prefix /tmp                  # the tests load three.js from here, so they work offline
python3 tests/run.py --since <commit>              # the tests that what changed since <commit> can affect
python3 tests/run.py --since <commit> --list       # only say which, and why
python3 tests/run.py                               # every test
python3 tests/run.py home.py food.py               # just these
python3 tests/run.py home.py --pictures            # and save the screenshots they make for people to look at (slow)
```

The tests don't draw the 3D park unless `tests/areas.json` says `"draws": true`: drawing without a graphics card is by far the slowest part. A test that needs time to pass on the map should put the page's clock forward (as `tests/ridesclosed.py` does) rather than wait, and change the clock or the live feed on one open page rather than open the park again.

`<commit>` is the build your work started from (the last one that passed), not your own last commit. The script builds the pages, compares them park by park with that commit's and picks the tests:

| What changed | Browser tests that run |
|---|---|
| Only 3D: a model file, `model.json`, drawing code listed in `tests/areas.json` | those marked `3d` that open the park |
| One park's data, routes, stops or texts | those that open that park's page |
| Shared code or styles, or a file the script doesn't know | all |
| Documentation, tools | none |

The quick checks (unit tests of `src/core`, checks of the 3D models) take seconds and always run. Drawing code that starts to use or change something of the plan counts as shared code. The script serves the site itself, runs several tests at a time where it can (Linux, as root) and counts a `FAIL` line as a failure even when the test script ends normally.

A new test runs every time until it is in `tests/areas.json`; the run prints the line to add. `python3 tests/run.py --check-3d` proves the `3d` marks: it runs the other tests on parks without buildings and rides, and on parks three times as high.

## Accuracy and limits

- Footprints and paths come from OpenStreetMap and are typically accurate to about a meter. Heights are estimates.
- Statues are simple figures on plinths, not likenesses. Shrub placement inside a bed and the coaster trains are illustrative.
- Super Nintendo World indoor paths and the walkway between Parking North and South are approximate.
- Smart standby forecasts later waits with a typical-day crowd curve, scaled to the live waits. It is a model, not a promise. Show times are estimates until live times load.
- GPS and compass need the https GitHub link and location permission in Chrome.

## Data and credits

- Map data © OpenStreetMap contributors, available under the Open Database License (ODbL).
- Live waits, ride status and show times: Powered by ThemeParks.wiki.
- Textures are original procedural drawings. No park photos or artwork are included. The photo links open a Google image search.
- Not affiliated with or endorsed by Universal.
