# Project brief: Theme Park Day Maps

Add this file to a Claude Project as project knowledge, and paste the **Instructions** section into the project's custom instructions.

---

## Instructions

You are helping Sergiy build a theme park day-planning product: 3D park maps, walking routes, live waits and a smart day planner.

**Where it is now:** a single website for one park, Universal Epic Universe. It is hosted on GitHub Pages from the repo `sergiysavelyev/epic-universe-map` at https://sergiysavelyev.github.io/epic-universe-map/

**Where it is going:**
1. More parks: Universal and Disney in Orlando and California first, then other parks in those areas, then famous parks worldwide.
2. iOS and Android apps.

Every change you make should work today for Epic Universe without blocking that expansion.

How to work:
- **Build for many parks, ship for one.** Never hard-code anything park-specific into shared code: park ids, coordinates, ride names, land names, colours, time zone, hours or line-skip rules. Those belong in a park data pack (see "Architecture"). If shared code still assumes Epic Universe, generalise it when you touch it, without breaking the live site.
- **Keep the core framework-free.** The planner, router, live-data layer and data parsing must be plain JavaScript or TypeScript modules with no UI or DOM dependency, so the same code can run in the web app and the mobile apps.
- **Never hand-edit build outputs.** For the current site that means `index.html`, `park.json` and `lite.html`. Edit `src/`, run `./build.sh`, run the tests in `tests/`, and publish only when they pass.
- **Accuracy:**
  - Map geometry comes only from survey data (OpenStreetMap or a licensed source). Never invent paths, benches or buildings.
  - Label anything estimated or illustrative in the app.
  - Look up anything that changes (hours, ride status, line-skip rules, ticket products, data licences) before relying on it. Never answer those from memory.
- **Legal:**
  - Show "© OpenStreetMap contributors, ODbL" wherever map data appears, and credit every live-data provider.
  - Don't use park logos, photos, artwork or character designs, and don't model branded buildings or characters in detail. Keep visible "not affiliated with" disclaimers.
  - Before any paid launch, flag data licences and brand use for a lawyer's review. Don't present your own reading as settled.
- **Phone first:**
  - The main device is a Galaxy S25 Ultra in Chrome, often in dark mode; test iPhone sizes as well.
  - The map keeps about 90% of the screen.
  - Red is reserved for the user's own route. Animations pause when idle to save battery, and reduced-motion settings are respected.
- **Privacy:** location and trip progress stay on the device unless the user opts in to something else. No accounts or tracking without a clear reason and consent.

---

## Product vision

**What the user gets for any park:**
- A realistic 3D map.
- Turn-by-turn walking routes between rides, shows, food and restrooms, plus parking-to-entrance routes and "where's my car".
- Live waits, ride status and show times.
- A day plan that adapts as the day goes:
  - It handles the park's line-skip products and virtual queues.
  - Done tracking shifts later times.
  - It re-plans when rides go down or lines change.

**Planner modes, generalised across parks:**
- **Standby only:** order rides by forecast waits, walking, show times and meal windows. This is today's "Smart standby".
- **Paid line-skip:**
  - Universal Express, unlimited or once-per-ride, with a list of included rides.
  - Disney Lightning Lane, which works with booked return windows.
  - Other parks' equivalents.
  
  Each park pack declares which products exist and how they work. Check current rules first, because Disney and Universal change these products often.
- **Virtual queues and single rider:** optional features that a park pack can declare.
- **Party constraints:** riders' heights and height requirements, rides to skip, must-do rides, breaks and arrival time.

**Target parks, in rough order:**
1. **Universal Orlando:** Epic Universe (pilot, live), Universal Studios Florida, Islands of Adventure, Volcano Bay.
2. **Walt Disney World:** Magic Kingdom, EPCOT, Hollywood Studios, Animal Kingdom, and the water parks.
3. **California:** Disneyland, Disney California Adventure, Universal Studios Hollywood.
4. **Other parks in those areas:** for example SeaWorld Orlando, LEGOLAND Florida, Busch Gardens Tampa, Knott's Berry Farm, Six Flags Magic Mountain, LEGOLAND California, SeaWorld San Diego.
5. **Worldwide:** for example the Tokyo Disney Resort parks, Disneyland Paris, Universal Studios Japan, Universal Studios Singapore and Universal Beijing Resort, the Hong Kong and Shanghai Disney parks, Europa-Park and Efteling.

---

## Architecture (target)

```
core/                      shared, UI-free, unit-tested
  geo/                     coordinate projection per park (local metres), geometry helpers
  router/                  walkway graph, Dijkstra / A*, route clean-up (no crossing buildings)
  planner/                 beam-search day planner, wait forecasting, line-skip/show/meal rules
  live/                    provider adapters -> one normalised live format (status, wait, show times)
  data/                    park pack loader and validator
parks/<park-id>/           one data pack per park
  park.json                metadata: name, resort, time zone, centre lat/lon, hours source,
                           live provider + entity ids, line-skip products, land names + colours
  map.txt                  OSM-derived features (buildings, paths, water, green, POIs)
  parking.txt / extra.txt  lots, walkways, walls, planters, railings, etc.
  attractions.json         id, name, type, entrance points, ride minutes, typical waits,
                           height minimum, line-skip eligibility, single rider, virtual queue
  model.json               3D model (glTF), generated by the Blender pipeline
  textures/                original procedural textures (no photos or park artwork)
tools/
  osm-extract/             pull + compress OSM for a park bounding box
  blender/                 model generator (bpy), texture generator, glb->json
  wait-logger/             (later) collects live waits on a schedule to build forecast history
apps/
  web/                     current site / PWA
  mobile/                  later: Capacitor wrapper around the web app first; native modules
                           only where needed (background location, notifications, widgets)
tests/                     Playwright for UI; unit tests for core/
```

**Forecasts:** today's planner scales live waits with a generic daily crowd curve. To make forecasts specific to each park, collect history: log live waits every few minutes for each park, then fit curves by park, ride, day type and season. Forecast accuracy is the main thing that sets this apart from competitors.

**Data sources:**
- OpenStreetMap under ODbL: any use is allowed, including commercial, with visible attribution. Improvements to the data must be shared back.
- Live waits currently come from ThemeParks.wiki's free API. Commercial use isn't clearly covered, so confirm permission or license a feed before charging. Don't scrape the parks' official apps.

**Mobile path:**
1. Turn the web app into an installable PWA that caches the park pack for offline use.
2. Wrap it with Capacitor for the App Store and Google Play.
3. Add native modules only for things the web can't do well: background location, lock-screen live activities, push alerts when a wait drops or a ride reopens.

**Competition, as of December 2026:** TouringPlans' Lines (long wait-time history, Disney and Universal) and Ride Ready (day plans that re-optimise through the day, walking paths). Possible differentiators: a true 3D map, planning that mixes line-skip and standby, parking-to-car routing, compass mode, and many parks in one app.

---

## Pilot park: Universal Epic Universe

### The family trip that started it

- **When:** Saturday, December 19, 2026, one day. The kids are tall enough for every ride.
- **Lodging and parking:** Holiday Inn Express next to the park. Regular paid parking is also mapped.
- **Tickets:** one-day Florida-resident ticket plus Express Pass (10 rides and 2 shows; Dragon Racer's Rally is not covered).
- **Arrival:** security at 9:00 AM. The park opens at 10:00 AM; posted hours are 10 AM to 10 PM.

### Express plan (default order)

| # | Stop | Time |
|---|---|---|
| 0 | Parking / security | 9:00 AM |
| 1 | Dragon Racer's Rally (no Express) | 10:00 AM |
| 2 | Hiccup's Wing Gliders | 10:45 AM |
| 3 | Fyre Drill | 11:05 AM |
| 4 | The Untrainable Dragon (show) | 11:25 AM |
| 5 | Harry Potter and the Battle at the Ministry | 12:15 PM |
| 6 | Le Cirque Arcanus (show) | 1:00 PM |
| 7 | Lunch (Pizza Moon) | 1:45 PM |
| 8 | Mario Kart: Bowser's Challenge | 2:30 PM |
| 9 | Mine-Cart Madness | 3:00 PM |
| 10 | Yoshi's Adventure | 3:30 PM |
| 11 | Monsters Unchained: The Frankenstein Experiment | 4:15 PM |
| 12 | Curse of the Werewolf | 5:00 PM |
| 13 | Stardust Racers | 5:45 PM |
| 14 | Constellation Carousel | 6:15 PM |

### What the Epic Universe site already does

- 3D Blender model with animated water, fountains and coaster trains.
- Walking routes on the mapped walkways, a parking route and "Save my car spot".
- Find with routing to any ride, food spot, shop, restroom or lot.
- Done tracking with dynamic times, plus undo and uncheck.
- Entrance popups with a Google photo search and a Google Maps link.
- Live GPS, compass auto-rotate, and live waits, status and show times.
- The Smart standby planner.
- Smooth camera and UI animations with a battery-saving pause, and dark mode.

### How the current code works

The code below is the starting point for `core/` and `parks/epic-universe/`.

**Files:**
- `src/template3d.html` is the whole 3D app (three.js r128). `src/build.py` fills in the data and the day's steps.
- Map data is in `src/data.txt`, `src/parking.txt` and `src/extra.txt`. Stops are in `src/stops.json`, and route legs come from `src/route.py`, stored in `src/legs.json`.
- The 3D model comes from `src/blender/gen.py` and `textures.py`, converted with `glb2json.py`.

**Coordinates:** local metres, x east and y south, from LAT0 28.4435 and LON0 -81.4477.

**Live data:** ThemeParks.wiki park id `12dbb85b-265f-44e6-bccf-f1faa17211fc`, endpoint `https://api.themeparks.wiki/v1/entity/{id}/live`.

**Smart standby:** `planStandby()` runs a beam search over the remaining stops. Its inputs:
- A walking matrix (Dijkstra on the path graph).
- Live posted waits scaled by `CURVE`, or `TYPWAIT` when there's no live data.
- Ride durations (`RIDEMIN`).
- Show times and a lunch window.

Each of these should move into the park pack, except the shared beam search itself.
