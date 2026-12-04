# Assets and rights — «Ты же программист», v001

## Original production assets

- Character, object-based animation rig, hair, clothes, hands, three primary poses
  (calm, expert, embarrassed), room, furniture, telephone, floating diagrams and
  server cabinet: original procedural geometry in `scripts/build_scene.py`.
  No downloaded character, paid generator, third-party mesh or image texture.
- Typography layout, placeholder card, contact sheet and end card: original
  code-native graphics in `scripts/assemble.py`. No generated application UI.
- Ring, transition noises, pause click and ending chord: original deterministic
  synthesis (NumPy, seed 42); `build/audio/effects.wav`. No sampled library or music.
- These newly authored project sources are delivered to the owner for this project;
  this document does not impose a new license on Family Connect branding.

## Owner-provided brand

- Local source: `clients/android/app/src/main/res/drawable/ic_brand.xml` in the
  parent Family Connect repository, copied unchanged to `assets/brand-source.xml`.
  Used under the owner's task authorization; not a third-party/public-domain logo.
- The postproduction renderer reproduces the four vector paths and original mint
  colors at their 100×100 coordinate scale. The icon is a real supplied brand
  asset, not a new invented logo. No other application source was imported or edited.
- Display name: **Family Connect**. No implication of a new application release.

## Fonts (redistributed)

- **DejaVu Sans / DejaVu Sans Bold**, installed Debian `fonts-dejavu-core` files.
  Copied to `assets/fonts/DejaVuSans.ttf` and `DejaVuSans-Bold.ttf`.
- Source: <https://dejavu-fonts.github.io/>; upstream source
  <https://github.com/dejavu-fonts/dejavu-fonts>.
- License: Bitstream Vera font license, with DejaVu changes in the public domain;
  full copyright/license notice retained in `assets/fonts/LICENSE-DejaVu.txt`.
  Attribution: Bitstream, Inc.; DejaVu authors. Fonts are not renamed or sold alone.
- Cyrillic verified visually in both Blender's telephone/panels and burned-in titles.
  Blender's used font is packed in the `.blend`; both fonts also remain in the project.

## Tools (not media assets)

- Blender 5.3.0, installed Snap, GPL; <https://www.blender.org/>.
- FFmpeg 7.0.2-static (GPLv3-enabled build), supplied by `imageio-ffmpeg==0.6.0`;
  <https://github.com/imageio/imageio-ffmpeg>, <https://johnvansickle.com/ffmpeg/>.
  Binary is in the ignored local virtual environment, not redistributed in Git.
- Pillow 12.1.1 and NumPy 2.3.5: pinned build/postproduction tools, no asset content.

## Missing supplied material

- No finished voice recordings or authorized TTS used. Mother and son are separate
  configurable input tracks; current exports contain **effects, not spoken dialogue**.
- No application recording was supplied or found among tracked video assets.
  Private state directories were not mined for recordings. Seconds 15–21 use a large,
  explicit placeholder. `assets/recordings/` is the isolated input location for a
  future approved recording. Inspect and redact personal data before using one.
- No voice cloning, external uploads or stock-service generation was performed.
