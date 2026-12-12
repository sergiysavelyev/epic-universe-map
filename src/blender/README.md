# 3D park model

`./build.sh model` (needs `pip install bpy pillow`) runs `gen.py` for the park pack and `glb2json.py`, which writes the app's `park.json`. Then run `./build.sh`, `python3 tests/model.py` and the other tests.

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

`windows.py` draws `tex/windows.jpg`, a 4 x 4 atlas of generic window designs (Paris tall windows with shutters or an iron balcony, hotel grid, glass bay, arched, shopfront, timber, pointed arch, square, modern band). Each land's `facade` in `model.json` picks cells, sizes, bay spacing and storey height; each window is one textured quad 5 cm in front of the wall.
