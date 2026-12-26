"""The look of the applications for iPhone and Mac: words in two languages, letters, maps, pictures of the pages, and what is asked of the network."""
import importlib.util
import plistlib
import re
import sys
from pathlib import Path

import pytest

from test_client_look_assets import ASSETS, characters

ROOT = Path(__file__).resolve().parents[1]
IOS = ROOT / 'clients/ios'
RUSSIAN = re.compile('[а-яёА-ЯЁ]')
# Fixtures and expected answers of the isolated checks are not shown to anybody.
CHECKS = {'ProductTests.swift', 'LookTests.swift', 'SelfTests.swift', 'DevelopmentTests.swift'}


def load(name, path, **modules):
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    before = {one: sys.modules.get(one) for one in modules}
    sys.modules.update(modules)
    try:
        spec.loader.exec_module(module)
    finally:
        for one, old in before.items():
            sys.modules.pop(one) if old is None else sys.modules.update({one: old})
    return module


PROJECT = load('ios_project', IOS / 'project.py')
SCREENS = [path for path in PROJECT.swift_sources(IOS)[1] + PROJECT.swift_sources(IOS, 'macos')[1][:1] if path.name not in CHECKS]


def literals(text):
    """(start, end, text without its interpolated parts) of every string literal of a Swift file, nested ones included."""
    found = []

    def literal(at):
        begin, hashes = at, 0
        while text[at] == '#':
            hashes, at = hashes + 1, at + 1
        quote = '"""' if text.startswith('"""', at) else '"'
        at, end, escape, plain = at + len(quote), quote + '#' * hashes, '\\' + '#' * hashes, ''
        while not text.startswith(end, at):
            if text.startswith(escape + '(', at):
                at = code(at + len(escape) + 1, True)
            elif text.startswith(escape, at):
                plain, at = plain + text[at:at + len(escape) + 1], at + len(escape) + 1
            else:
                plain, at = plain + text[at], at + 1
        found.append((begin, at + len(end), plain))
        return at + len(end)

    def code(at, inside=False):
        depth = 0
        while at < len(text):
            if text.startswith('//', at):
                at = text.find('\n', at) if '\n' in text[at:] else len(text)
            elif text.startswith('/*', at):
                at = text.index('*/', at) + 2
            elif re.match(r'#*"', text[at:at + 4]):
                at = literal(at)
            else:
                if inside and text[at] == '(':
                    depth += 1
                elif inside and text[at] == ')':
                    if depth == 0:
                        return at + 1
                    depth -= 1
                at += 1
        return at

    code(0)
    return sorted(found)


def test_the_reader_of_literals_understands_swift():
    source = 'let a = "one \\(two("three", x: (1))) four" // "no"\nlet b = #"raw "quoted" \\(x)"# /* "no" */ + "\\"five\\""\n'
    assert [plain for _, _, plain in literals(source)] == ['one  four', 'three', 'raw "quoted" \\(x)', '\\"five\\"']


@pytest.mark.parametrize('path', SCREENS, ids=lambda path: path.name)
def test_every_sentence_is_written_in_two_languages(path):
    text = path.read_text(encoding='utf-8')
    every = literals(text)
    alone = []
    for start, end, plain in every:
        if not RUSSIAN.search(plain):
            continue
        other = next((one for one in every if one[0] >= end and re.fullmatch(r',\s*', text[end:one[0]])), None)
        if not (text[:start].endswith('T(') and other and other[2] and not RUSSIAN.search(other[2])):
            alone.append(plain)
    table = shared_words()
    # The name of the language itself, the table of the words of the tunnel, and what only the isolated checks and the
    # screens of the first application for Mac show.
    allowed = {'Pages.swift': {'Русский'}, 'FamilyConnectApp.swift': {'Идут изолированные проверки…'},
               'Texts.swift': {*table, 'загружен', 'не загружен', 'Файл активации HTTP/2: . HTTP/3: .'}}
    if path.name == 'FamilyConnectMac.swift':
        return
    assert set(alone) == allowed.get(path.name, set())


def shared_words():
    text = (IOS / 'App/Texts.swift').read_text(encoding='utf-8')
    table = re.search(r'private static let shared = \[\n(.*?)\n    \]', text, re.S).group(1)
    pairs = [plain for _, _, plain in literals(table)]
    assert len(pairs) % 2 == 0 and not any(RUSSIAN.search(english) for english in pairs[1::2])
    return dict(zip(pairs[::2], pairs[1::2]))


def test_sentences_of_the_tunnel_have_their_english():
    # The packet tunnel has no language of its own; the application translates the sentences both of them say.
    table = shared_words()
    for name in ('SecureStore.swift', 'ProviderLifecycle.swift'):
        for _, _, plain in literals((IOS / 'Shared' / name).read_text(encoding='utf-8')):
            assert not RUSSIAN.search(plain) or any(plain.startswith(russian) for russian in table), plain


@pytest.mark.parametrize('name', ['Roboto-Light', 'Roboto-Regular', 'Roboto-Medium'])
def test_every_letter_of_the_applications_has_its_glyph(name):
    used = {one for path in SCREENS for _, _, plain in literals(path.read_text(encoding='utf-8')) for one in re.sub(r'\\u\{(\w+)\}', lambda code: chr(int(code[1], 16)), plain)}
    used = {one for one in used if one.isprintable() or one == '\u00a0'}
    assert set('яёZ«…≈“−') <= used, 'the texts were not read'
    assert not used - characters(ASSETS / 'fonts' / f'{name}.ttf')


@pytest.mark.parametrize('platform', ['ios', 'macos'])
def test_letters_and_maps_are_resources_of_the_application_only(tmp_path, platform):
    text = (PROJECT.generate(IOS, tmp_path, tmp_path / 'native', tmp_path / 'notices', platform=platform) / 'project.pbxproj').read_text()
    assert {path.name for path in (ASSETS / 'fonts').glob('*.ttf')} == set(PROJECT.LETTERS)
    assert {path.name for path in (ASSETS / 'maps').glob('*.bin')} == set(PROJECT.MAPS)
    phases = dict(re.findall(r'"([0-9A-F]{24})" = \{\n"isa" = "PBXResourcesBuildPhase";\n"buildActionMask" = \d+;\n"files" = \(([^)]*)\)', text))
    assert len(phases) == 2
    for path in [ASSETS / 'fonts' / name for name in PROJECT.LETTERS] + [ASSETS / 'maps' / name for name in PROJECT.MAPS]:
        reference = re.search(r'"([0-9A-F]{24})" = \{\n"isa" = "PBXFileReference";\n"path" = "' + re.escape(str(path)) + '"', text).group(1)
        files = re.findall(r'"([0-9A-F]{24})" = \{\n"isa" = "PBXBuildFile";\n"fileRef" = "' + reference + '"', text)
        assert len(files) == 1 and sum(files[0] in phase for phase in phases.values()) == 1
        # It lies in the phase of the target that has the words of the question about the place as well.
        application = next(phase for phase in phases.values() if files[0] in phase)
        words = re.search(r'"([0-9A-F]{24})" = \{\n"isa" = "PBXVariantGroup"', text).group(1)
        assert re.search(r'"([0-9A-F]{24})" = \{\n"isa" = "PBXBuildFile";\n"fileRef" = "' + words + '"', text).group(1) in application
    # The names in the code are the names inside of the files, which are also the names of the files.
    faces = re.search(r'enum Face: String, CaseIterable \{\n(.*)\n', (IOS / 'App/Look.swift').read_text(encoding='utf-8')).group(1)
    assert set(re.findall(r'"([^"]+)"', faces)) == {Path(name).stem for name in PROJECT.LETTERS}
    for name in PROJECT.LETTERS:
        assert Path(name).stem.encode('utf-16-be') in (ASSETS / 'fonts' / name).read_bytes()


def test_the_iphone_shows_its_letters_turns_and_explains_the_place(tmp_path):
    PROJECT.generate(IOS, tmp_path, tmp_path / 'native', tmp_path / 'notices')
    info = plistlib.loads((tmp_path / 'FamilyConnect.plist').read_bytes())
    assert info['UIAppFonts'] == list(PROJECT.LETTERS) and info['UIUserInterfaceStyle'] == 'Dark'
    assert 'UIInterfaceOrientationLandscapeLeft' in info['UISupportedInterfaceOrientations'] and len(info['UISupportedInterfaceOrientations~ipad']) == 4
    # The place is the only thing the system is asked for, and an approximate one is enough.
    assert [name for name in info if name.endswith('UsageDescription')] == ['NSLocationWhenInUseUsageDescription'] and info['NSLocationDefaultAccuracyReduced'] is True
    assert info['CFBundleLocalizations'] == ['ru', 'en'] and info['CFBundleDevelopmentRegion'] == 'ru'
    for language, sentence in PROJECT.PLACE.items():
        assert (tmp_path / f'{language}.lproj/InfoPlist.strings').read_text(encoding='utf-8') == f'"NSLocationWhenInUseUsageDescription" = "{sentence}";\n'
        assert bool(RUSSIAN.search(sentence)) == (language == 'ru')
    tunnel = plistlib.loads((tmp_path / 'MeshPacketTunnel.plist').read_bytes())
    assert not {'UIAppFonts', 'NSLocationWhenInUseUsageDescription', 'CFBundleLocalizations'} & set(tunnel)


def test_the_look_asks_one_address_and_keeps_the_place_to_itself():
    addresses = {address for path in SCREENS if path.name != 'Scenes.swift' for address in re.findall(r'https?://[^"\\\s]+', path.read_text(encoding='utf-8'))}
    assert addresses == {'https://185.251.89.19:8443/status/server-load.json', 'https://t.me/connectfamily_bot'}
    # The load of the server is the public file the other applications read. It is asked for without cookies, a cache or anything about the device.
    signals = (IOS / 'App/Signals.swift').read_text(encoding='utf-8')
    assert signals.count('web.data(from: Signals.address)') == 1 and '.ephemeral' in signals and 'httpCookieStorage = nil' in signals
    for path in ('clients/windows/ServerLoad.cs', 'clients/android/app/src/main/java/com/familyconnect/app/ServerLoad.java'):
        assert '"https://185.251.89.19:8443/status/server-load.json"' in (ROOT / path).read_text(encoding='utf-8')
    for path in SCREENS:
        for line in path.read_text(encoding='utf-8').splitlines():
            assert not ('settings.set(' in line and re.search(r'\bhere\b|longitude|latitude', line)), line
    assert signals.count('CLLocation') and all('CLLocationManager' not in path.read_text(encoding='utf-8') for path in SCREENS if path.name != 'Signals.swift')


def test_the_build_draws_every_page_of_the_application():
    simulator = load('ios_simulator', IOS / 'simulator.py')
    scenes = (IOS / 'App/Scenes.swift').read_text(encoding='utf-8')
    names = re.findall(r'Shot\(name: "([a-z-]+)"', scenes[:scenes.index('static func load(')])
    assert len(names) == len(set(names)) > 60
    kinds, prefixes, wanted = zip(*simulator.DEVICES)
    assert wanted[0] == 'all' and prefixes[0] == '' and len(set(prefixes)) == len(set(kinds)) == len(kinds)
    for kind, prefix, some in simulator.DEVICES[1:]:
        assert set(some.split(',')) <= set(names) and kind.startswith(('iPhone-', 'iPad-'))
    drawn = set(names) | {prefix + name for _, prefix, some in simulator.DEVICES[1:] for name in some.split(',')}
    assert set(simulator.PRINTED) <= drawn
    # Every page and every sheet stands on at least one of the pictures.
    shell = (IOS / 'App/Shell.swift').read_text(encoding='utf-8')
    pages, sheets = (re.search(r'enum ' + kind + r'[^{]*\{ case ([\w, ]+)', shell).group(1).split(', ') for kind in ('Page', 'Sheet'))
    assert {page for page in pages if f'page: .{page.strip()}' not in scenes and page.strip() != 'home'} == set()
    assert {sheet for sheet in sheets if f'sheet: .{sheet.strip()}' not in scenes} == set()


def test_the_build_carries_the_licences_of_the_letters_and_the_maps():
    build = load('ios_build', IOS / 'build.py', project=PROJECT)
    assert build.LOOK == ('clients/assets/fonts', 'clients/assets/maps')
    for name, path in build.LOOK_NOTICES:
        assert path.is_file() and name.endswith(('LICENSE.txt', 'NOTICE.txt')) and str(path.parent.relative_to(ROOT)) in build.LOOK
    # What is signed on the owner's Mac is built from the committed letters and maps as well.
    for system in ('ios', 'macos'):
        clean = re.search(r"\['git', 'diff', '--exit-code', 'HEAD', '--', ([^]]+)\]", (ROOT / 'clients' / system / 'development.py').read_text(encoding='utf-8')).group(1)
        assert all(f"'{folder}'" in clean for folder in ('clients/ios', *build.LOOK)), system
    for workflow in ('ios-mesh.yml', 'macos-app.yml'):
        text = (ROOT / '.github/workflows' / workflow).read_text(encoding='utf-8')
        for path in ('clients/assets/fonts/**', 'clients/assets/maps/**', 'clients/ios/**'):
            assert text.count(f"'{path}'") == 2, (workflow, path)
