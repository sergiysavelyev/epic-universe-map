#!/usr/bin/env bash
# Rebuild the site from src/. Run from the repo root.
#   ./build.sh          -> rebuild index.html and lite.html from the templates and data
#   ./build.sh model    -> also regenerate textures + the Blender park model (needs: pip install bpy pillow)
set -e
cd "$(dirname "$0")/src"
if [ "$1" = "model" ]; then
  (cd blender && python3 textures.py && python3 gen.py && python3 glb2json.py park.glb ../../park.json)
fi
python3 build.py template3d.html ../index.html
python3 build.py template.html ../lite.html
echo "Done. Test locally: python3 -m http.server 8765  (from the repo root), then open http://localhost:8765/"
