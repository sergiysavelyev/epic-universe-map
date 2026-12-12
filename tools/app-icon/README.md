# App icon

1. `python3 tools/app-icon/make_svgs.py` draws the SVG layers in `src/` (3D-shaded coaster on a sunset hill; `render3d.py` does the projection and shading).
2. `python3 tools/app-icon/make_icons.py` writes the Android adaptive icon (background, foreground, monochrome), legacy icons, the Android 12+ splash icon and the full-screen splash images.

Needs numpy, pillow and cairosvg. iOS / Play / web sets are in `apps/mobile/icons/`.
Red is never used: it is reserved for the user's route in the app.
