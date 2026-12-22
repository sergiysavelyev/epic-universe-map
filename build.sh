#!/usr/bin/env bash
# Rebuild the site from src/. Run from the repo root.
#   ./build.sh          -> rebuild every park's page (index.html, <park id>.html) and lite.html (website only; the app ships just the 3D map) from the templates and data
#   ./build.sh model [park id] -> also regenerate the Blender park model from the park pack (needs: pip install bpy pillow shapely;
#                          ground textures: python3 textures.py in src/blender)
#   ./build.sh app      -> build the offline web bundle for the mobile app into apps/mobile/www
#                          (needs: cd apps/mobile && npm ci, for the pinned three.js)
set -e
ROOT="$(cd "$(dirname "$0")" && pwd)"
# every park with map data gets its own page and model; the first one keeps index.html and park.json
PARKS="epic-universe $(cd "$ROOT/parks" && for d in */; do id="${d%/}"; [ "$id" != epic-universe ] && [ -f "$id/legs.json" ] && echo "$id"; done; true)"
page_of() { [ "$1" = epic-universe ] && echo index.html || echo "$1.html"; }
model_of() { [ "$1" = epic-universe ] && echo park.json || echo "$1.json"; }
cd "$ROOT/src"
if [ "$1" = "model" ]; then
  # one park's model with "./build.sh model <id>", else every park's
  (cd blender && python3 windows.py
   for id in ${2:-$PARKS}; do python3 gen.py "../../parks/$id" && python3 glb2json.py park.glb "../../$(model_of "$id")"; done)
fi
if [ "$1" = "app" ]; then
  WWW="$ROOT/apps/mobile/www"
  THREE="$ROOT/apps/mobile/node_modules/three"
  if [ ! -f "$THREE/build/three.min.js" ]; then
    echo "three.js is missing. Run: (cd apps/mobile && npm ci)" >&2; exit 1
  fi
  rm -rf "$WWW"; mkdir -p "$WWW/vendor/three/build" "$WWW/vendor/three/examples/js/loaders"
  for id in $PARKS; do
    page="$WWW/$(page_of "$id")"
    python3 build.py template3d.html "$page" --local-libs --park="$id"
    if grep -q "cdn.jsdelivr.net" "$page"; then
      echo "The app bundle still loads a library from the CDN. Update the --local-libs rule in src/build.py." >&2; exit 1
    fi
    if grep -q "lite.html" "$page"; then
      echo "The app links to the old lite map. The app ships only the 3D map; remove the link from src/template3d.html." >&2; exit 1
    fi
    cp "$ROOT/$(model_of "$id")" "$WWW/"
  done
  cp "$THREE/build/three.min.js" "$WWW/vendor/three/build/"
  cp "$THREE/examples/js/loaders/GLTFLoader.js" "$WWW/vendor/three/examples/js/loaders/"
  cp "$THREE/LICENSE" "$WWW/vendor/three/LICENSE"
  echo "App web bundle ready in apps/mobile/www"
  exit 0
fi
for id in $PARKS; do python3 build.py template3d.html "../$(page_of "$id")" --park="$id"; done
python3 build.py template.html ../lite.html
echo "Done. Test locally: python3 -m http.server 8765  (from the repo root), then open http://localhost:8765/"
