"""Render the Android mark as the picture the icon of the application for Mac is made of.

The build (clients/macos/build.py) turns clients/assets/macos-door.png into the icon file
with the tools of macOS. A Mac icon is a rounded square that leaves a margin on its canvas:
824 of 1024 points, as the system's own icons do.
"""
from pathlib import Path
import re
import xml.etree.ElementTree as ET
from PIL import Image, ImageDraw

ROOT = Path(__file__).resolve().parents[1]
ANDROID = '{http://schemas.android.com/apk/res/android}'
# Exported unchanged from Android res/drawable/ic_brand.xml.
source = ROOT/'clients/assets/linux-door.xml'
SCALE = 2  # drawn twice as large and reduced, for smooth edges
CANVAS, BODY, RADIUS = 1024*SCALE, 824*SCALE, 185*SCALE
margin = (CANVAS-BODY)/2
image = Image.new('RGBA', (CANVAS, CANVAS))
draw = ImageDraw.Draw(image)
draw.rounded_rectangle((margin, margin, margin+BODY-1, margin+BODY-1), radius=RADIUS, fill='#04130F')
# The mark takes the same share of the square as in the Linux and Windows pictures.
unit = BODY*8.66/1024
origin = margin+BODY/2-50*unit
# Reuse the Android vector paths rather than maintaining a second logo geometry.
for path in ET.parse(source).getroot().iter('path'):
    data = path.attrib[ANDROID+'pathData']
    fill = path.attrib[ANDROID+'fillColor']
    for i, polygon in enumerate(data.split('Z')):
        if not polygon.strip():
            continue
        points = [tuple(map(float, pair)) for pair in re.findall(r'(-?[\d.]+),(-?[\d.]+)', polygon)]
        assert len(points) >= 3
        draw.polygon([(origin+x*unit, origin+y*unit) for x, y in points],
                     fill='#04130F' if i and path.attrib.get(ANDROID+'fillType') == 'evenOdd' else fill)
image = image.resize((1024, 1024), Image.Resampling.LANCZOS)
image.save(ROOT/'clients/assets/macos-door.png', optimize=True)
