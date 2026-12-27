"""The mark of Tact VPN is one drawing: every program, its icons, the panel and the page of an invitation carry it alike."""
import ast
import base64
import math
import re
import struct
import xml.etree.ElementTree as ET
import zlib
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
ANDROID = '{http://schemas.android.com/apk/res/android}'
RES = ROOT / 'clients/android/app/src/main/res'
MINT, YELLOW, GROUND = '#98f5d9', '#ddb678', '#04130f'


def polygons(outline):
    """The corners of every closed part of an outline that is made of straight lines only."""
    assert not re.search(r'[^MLZ\d\s,.]', outline)
    parts = []
    for part in outline.split('Z'):
        numbers = [float(one) for one in re.findall(r'\d+(?:\.\d+)?', part)]
        if numbers:
            parts.append(list(zip(numbers[::2], numbers[1::2])))
    return parts


def drawable(name):
    return [(one.attrib[ANDROID+'fillColor'].lower(), polygons(one.attrib[ANDROID+'pathData']))
            for one in ET.parse(RES / 'drawable' / name).getroot().iter('path')]


def strings(text):
    return ''.join(re.findall(r'"([^"]*)"', text))


def linux():
    values = {}
    for node in ast.parse((ROOT / 'clients/desktop/app.py').read_text()).body:
        if isinstance(node, ast.Assign) and getattr(node.targets[0], 'id', '') in ('MINT_PART', 'LETTER_PART', 'ICON_PNG'):
            values[node.targets[0].id] = ast.literal_eval(node.value)
    colours = dict(re.findall(r"\b(logo|letter)='(#\w+)'", (ROOT / 'clients/desktop/app.py').read_text()))
    return [(colours['logo'], polygons(values['MINT_PART'])), (colours['letter'], polygons(values['LETTER_PART']))], values['ICON_PNG']


def windows():
    page = (ROOT / 'clients/windows/MainForm.Pages.cs').read_text()
    colours = dict(re.findall(r'(LogoMint|LogoLetter)=Rgb\(0x(\w+)\)', (ROOT / 'clients/windows/Look.cs').read_text()))
    assert page.count('board.Solid(MintPart,Look.LogoMint,') == page.count('board.Solid(LetterPart,Look.LogoLetter,') == 2
    return [('#'+colours['LogoMint'], polygons(strings(re.search(r'MintPart=(.*?)LetterPart=', page, re.S)[1]))),
            ('#'+colours['LogoLetter'], polygons(re.search(r'LetterPart="([^"]*)"', page)[1]))]


def apple():
    look = (ROOT / 'clients/ios/App/Look.swift').read_text()
    colours = dict(re.findall(r'\b(logo|letter) = Tint\(0x(\w+)\)', look))
    assert 'Sign(code: Look.logoMint, view: 100).fill(Look.logo.color)' in look
    assert 'Sign(code: Look.logoLetter, view: 100).fill(Look.letter.color)' in look
    return [('#'+colours['logo'], polygons(strings(re.search(r'logoMint = (.*?)logoLetter', look, re.S)[1]))),
            ('#'+colours['letter'], polygons(re.search(r'logoLetter = "([^"]*)"', look)[1]))]


def page(name):
    return [(colour, polygons(outline)) for colour, outline in re.findall(r'<path fill="(#\w+)" d="([^"]*)"/>', (ROOT / name).read_text())]


def drawing():
    """The drawing as it was given, in the box of 100 by 100 of the programs: the hexagon around it has a radius of 48."""
    scale, parts = 48*math.sqrt(3)/720, {MINT: [], YELLOW: []}
    for one in ET.parse(ROOT / 'clients/assets/tact-mark.svg').getroot().iter('{http://www.w3.org/2000/svg}polygon'):
        angle = math.radians(int(re.fullmatch(r'rotate\((\d+)\)', one.attrib['transform'])[1]))
        corners = [tuple(map(float, corner.split(','))) for corner in one.attrib['points'].split()]
        parts[one.attrib['fill'].lower()].append([(50+scale*(x*math.cos(angle)-y*math.sin(angle)),
                                                   50+scale*(x*math.sin(angle)+y*math.cos(angle))) for x, y in corners])
    return parts


def test_the_mark_is_the_given_drawing():
    given = drawing()
    assert [(colour, len(parts)) for colour, parts in given.items()] == [(MINT, 5), (YELLOW, 1)]
    for colour, parts in drawable('ic_brand.xml'):
        for ours, theirs in zip(parts, given[colour], strict=True):
            # Three figures after the point, as the programs keep them.
            assert [n for corner in ours for n in corner] == pytest.approx([n for corner in theirs for n in corner], abs=.00051)


@pytest.mark.parametrize('where', [lambda: drawable('ic_launcher_foreground.xml'), lambda: linux()[0], windows, apple,
                                   lambda: page('control_plane/templates/mark.html'),
                                   lambda: page('deploy/friends/invite/index.html')],
                         ids=['android-launcher', 'linux', 'windows', 'apple', 'panel', 'invitation'])
def test_every_place_carries_the_same_drawing(where):
    assert where() == drawable('ic_brand.xml')


def test_pages_of_the_panel_take_the_mark_from_its_one_file():
    for name in ('console/base.html', 'admin/base_site.html', 'admin/login.html'):
        assert "{% include 'mark.html' %}" in (ROOT / 'control_plane/templates' / name).read_text(), name


def test_android_signs_of_one_colour_have_the_same_outline():
    (_, sides), (_, letter) = drawable('ic_brand.xml')
    for name in ('ic_shield.xml', 'ic_launcher_monochrome.xml'):
        assert drawable(name) == [('#ffffff', letter+sides)], name


def test_icons_are_drawn_from_the_android_mark_on_its_ground():
    assert (ROOT / 'clients/assets/linux-door.xml').read_bytes() == (RES / 'drawable/ic_brand.xml').read_bytes()
    assert re.search(r'name="launcher_background">(#\w+)<', (RES / 'values/colors.xml').read_text())[1].lower() == GROUND
    for name in ('linux', 'windows', 'macos'):
        generator = (ROOT / f'scripts/generate_{name}_icon.py').read_text().lower()
        assert set(re.findall(r"'(#[0-9a-f]{6})'", generator)) == {GROUND}, name
    # The program for Linux carries the picture inside of itself.
    assert base64.b64decode(linux()[1]) == (ROOT / 'clients/assets/linux-door.png').read_bytes()


def colours(png, points):
    """The colours of a PNG of eight bits with transparency at the given points, which are shares of its side."""
    assert png[:8] == b'\x89PNG\r\n\x1a\n'
    (width, height, *kind), packed, at = struct.unpack('>2I5B', png[16:29]), b'', 8
    assert kind == [8, 6, 0, 0, 0]
    while at < len(png):
        size, name = struct.unpack('>I4s', png[at:at+8])
        packed += png[at+8:at+8+size] if name == b'IDAT' else b''
        at += 12+size
    data, step, above, found = zlib.decompress(packed), width*4+1, bytes(width*4), {}
    wanted = [(int(x*width), int(y*height)) for x, y in points]
    for y in range(max(row for _, row in wanted)+1):
        method, line = data[y*step], bytearray(data[y*step+1:(y+1)*step])
        for i in range(len(line) if method else 0):
            left, up, corner = line[i-4] if i > 3 else 0, above[i], above[i-4] if i > 3 else 0
            near = min((left, up, corner), key=lambda one: abs(left+up-corner-one))
            line[i] = (line[i]+(0, left, up, (left+up)//2, near)[method]) & 255
        found.update({(x, row): line[x*4:x*4+4].hex() for x, row in wanted if row == y})
        above = line
    return [found[one] for one in wanted]


def test_pictures_of_the_computers_show_this_mark():
    # Points of the box of the mark: the stem of the letter, the lower side, the right one above, the middle of the left half.
    points, right = [(50, 40), (50, 85), (80, 32.5), (30, 50)], [colour[1:]+'ff' for colour in (YELLOW, MINT, MINT, GROUND)]
    whole = [(.5+(x-50)*8.66/1024, .5+(y-50)*8.66/1024) for x, y in points]
    assert colours((ROOT / 'clients/assets/linux-door.png').read_bytes(), whole) == right
    icon = (ROOT / 'clients/windows/app.ico').read_bytes()
    entries = [struct.unpack('<4B2H2I', icon[6+16*i:22+16*i]) for i in range(struct.unpack('<3H', icon[:6])[2])]
    assert [entry[0] or 256 for entry in entries] == [16, 24, 32, 48, 64, 128, 256]
    for side, *_, size, start in entries[4:]:
        assert colours(icon[start:start+size], whole) == right, side
    # The square of a Mac icon is 824 of 1024 points.
    small = [(.5+(x-.5)*824/1024, .5+(y-.5)*824/1024) for x, y in whole]
    assert colours((ROOT / 'clients/assets/macos-door.png').read_bytes(), small) == right
