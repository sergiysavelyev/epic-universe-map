#!/usr/bin/env bash
# Rebuild the site from src/. Run from the repo root.
#   ./build.sh          -> rebuild index.html and lite.html (website only; the app ships just the 3D map) from the templates and data
#   ./build.sh model    -> also regenerate the Blender park model from the park pack (needs: pip install bpy pillow;
#                          ground textures: python3 textures.py in src/blender)
#   ./build.sh app      -> build the offline web bundle for the mobile app into apps/mobile/www
#                          (needs: cd apps/mobile && npm ci, for the pinned three.js)
set -e
ROOT="$(cd "$(dirname "$0")" && pwd)"
cd "$ROOT/src"
if [ "$1" = "model" ]; then
  (cd blender && python3 windows.py && python3 gen.py && python3 glb2json.py park.glb ../../park.json)
fi
if [ "$1" = "app" ]; then
  WWW="$ROOT/apps/mobile/www"
  THREE="$ROOT/apps/mobile/node_modules/three"
  if [ ! -f "$THREE/build/three.min.js" ]; then
    echo "three.js is missing. Run: (cd apps/mobile && npm ci)" >&2; exit 1
  fi
  rm -rf "$WWW"; mkdir -p "$WWW/vendor/three/build" "$WWW/vendor/three/examples/js/loaders"
  python3 build.py template3d.html "$WWW/index.html" --local-libs
  if grep -q "cdn.jsdelivr.net" "$WWW/index.html"; then
    echo "The app bundle still loads a library from the CDN. Update the --local-libs rule in src/build.py." >&2; exit 1
  fi
  if grep -q "lite.html" "$WWW/index.html"; then
    echo "The app links to the old lite map. The app ships only the 3D map; remove the link from src/template3d.html." >&2; exit 1
  fi
  SCHEME=$(python3 -c "import json;print(json.load(open('app.json'))['scheme'])")
  if ! grep -q "android:scheme=\"$SCHEME\"" "$ROOT/apps/mobile/android/app/src/main/AndroidManifest.xml"; then
    echo "The Android app doesn't open $SCHEME:// links. Add the intent filter in AndroidManifest.xml (see src/app.json)." >&2; exit 1
  fi
  cp "$ROOT/park.json" "$WWW/park.json"
  cp "$THREE/build/three.min.js" "$WWW/vendor/three/build/"
  cp "$THREE/examples/js/loaders/GLTFLoader.js" "$WWW/vendor/three/examples/js/loaders/"
  cp "$THREE/LICENSE" "$WWW/vendor/three/LICENSE"
  echo "App web bundle ready in apps/mobile/www"
  exit 0
fi
python3 build.py template3d.html ../index.html
python3 build.py template.html ../lite.html
python3 build_day.py ../day.html
echo "Done. Test locally: python3 -m http.server 8765  (from the repo root), then open http://localhost:8765/"
