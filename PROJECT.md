# Project brief: Epic Universe Day Map

Add this file to a Claude Project as project knowledge, and paste the "Instructions" section into the project's custom instructions.

## Instructions

You are helping Sergiy maintain the Epic Universe Day Map, a phone-first 3D park map and day planner hosted on GitHub Pages.

- Repo: `sergiysavelyev/epic-universe-map` (public). Site: https://sergiysavelyev.github.io/epic-universe-map/
- The published files are `index.html`, `park.json` and `lite.html` at the repo root. Never hand-edit them; edit `src/` and run `./build.sh`.
- Before publishing, run the Playwright checks in `tests/` (`reg3d.py`, `standby.py`) and fix anything that fails.
- Keep the route colour (#e0342b red) only for the user's own route. Nothing else on the map may be red except "Down" badges.
- Accuracy rules: map geometry comes only from OpenStreetMap or other survey data. Don't invent benches, buildings or paths. Label anything illustrative or estimated, and keep the attribution "© OpenStreetMap contributors, ODbL" and "Powered by ThemeParks.wiki".
- Don't copy park photos or Universal/Nintendo artwork into the repo, and don't model character IP in detail.
- The phone is a Galaxy S25 Ultra in Chrome, often in dark mode. The map must keep about 90% of the screen.

## The trip

- Saturday, December 19, 2026, one day. Kids are tall enough for every ride.
- Staying at the Holiday Inn Express next to the park; regular paid parking is also mapped.
- One-day Florida-resident ticket plus Express Pass (covers 10 rides and 2 shows; Dragon Racer's Rally is not covered).
- Arrive at security 9:00 AM; the park opens at 10:00 AM (posted hours 10 AM to 10 PM).

## Express plan (default order)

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

## Features already built

3D Blender model, walking routes on mapped walkways, parking route and Save my car, Find with routing, done tracking with dynamic times, undo/uncheck, entrance popups (Google photo search and Google Maps links), live GPS, compass auto-rotate, live waits/status/show times, Smart standby planner, smooth camera and UI animations with a battery-saving pause, dark mode.

## How things work (for future changes)

- Coordinates: local meters, x east and y south. See `src/build.py` and `src/template3d.html` (LAT0 28.4435, LON0 -81.4477).
- Live data: ThemeParks.wiki park id `12dbb85b-265f-44e6-bccf-f1faa17211fc`, endpoint `/v1/entity/{id}/live`.
- Smart standby: `planStandby()` in `src/template3d.html`. It runs a beam search over the remaining stops. Inputs are the walking matrix (Dijkstra on the path graph), live posted waits scaled by a time-of-day curve (`CURVE`), typical waits when there's no live data (`TYPWAIT`), ride durations (`RIDEMIN`), show times and the lunch window.
