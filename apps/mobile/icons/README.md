# App icon sets (iOS, Google Play, web)

Artwork: an original coaster track cresting a hill at sunset with a small train (no park branding).
Sources are the SVG layers in `tools/app-icon/src/`, drawn by `tools/app-icon/make_svgs.py`.
The Android launcher icons and splash screens are written straight into the Android project by
`tools/app-icon/make_icons.py`.

- `ios/AppIcon.appiconset/`: 1024 px light, dark and tinted icons plus `Contents.json` (Xcode 16+).
  When the iOS app is added (`npx cap add ios`), replace `ios/App/App/Assets.xcassets/AppIcon.appiconset/` with this folder.
- `ios/icon-composer-layers/`: background and foreground layers for Apple's Icon Composer (iOS 26 layered icons).
- `play-store-512.png`: Google Play listing icon (512 px, opaque, square; Play adds the corners).
- `web/`: favicon, apple-touch-icon and PWA icons, if the site ever needs them.

These were exported with the app-icon-design skill's `icon_tool.py export`. Its circle-mask check
flags the track running off both edges; that bleed is deliberate (the track continues out of frame).
