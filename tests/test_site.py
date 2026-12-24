"""The public page in site/: it must work from its own folder alone and offer the versions of the invitation page."""
from html.parser import HTMLParser
from pathlib import Path
import re

SITE = Path(__file__).resolve().parents[1] / 'site'
INVITATION = SITE.parent / 'deploy/friends/invite/index.html'
PAGE = (SITE / 'index.html').read_text(encoding='utf-8')
STYLE = (SITE / 'style.css').read_text(encoding='utf-8')
SCRIPT = (SITE / 'app.js').read_text(encoding='utf-8')
DOWNLOAD = re.compile(r'''/downloads/([^"'\s?#]+)''')


class Elements(HTMLParser):
    def __init__(self, html):
        super().__init__()
        self.found = []
        self.feed(html)

    def handle_starttag(self, tag, attrs):
        self.found.append((tag, dict(attrs)))


ELEMENTS = Elements(PAGE).found


def values(name):
    return [attrs[name] for _, attrs in ELEMENTS if attrs.get(name)]


def test_downloads_are_the_versions_of_the_invitation_page():
    offered = DOWNLOAD.findall(PAGE)
    assert len(offered) == 4
    assert set(offered) <= set(DOWNLOAD.findall(INVITATION.read_text(encoding='utf-8')))
    assert {name.rsplit('.', 1)[1] for name in offered} == {'apk', 'exe', 'AppImage', 'deb'}


def test_page_loads_nothing_from_other_hosts():
    outside = [value for value in values('href') + values('src') if '//' in value]
    allowed = ('https://185.251.89.19:8443/downloads/', 'https://github.com/Joker20380/family_connect', 'https://t.me/connectfamily_bot')
    assert all(value.startswith(allowed) for value in outside)
    assert not [attrs for tag, attrs in ELEMENTS if tag != 'a' and '//' in attrs.get('href', attrs.get('src', ''))]
    assert '//' not in ''.join(re.findall(r'url\(([^)]*)\)', STYLE))
    assert not re.search(r'https?:|fetch\(|XMLHttpRequest|localStorage|cookie', SCRIPT)


def test_strict_content_security_policy_holds():
    policy = next(attrs['content'] for tag, attrs in ELEMENTS if attrs.get('http-equiv') == 'Content-Security-Policy')
    assert "default-src 'none'" in policy and 'unsafe' not in policy and 'http' not in policy
    assert not values('style')
    assert not [name for _, attrs in ELEMENTS for name in attrs if name.startswith('on')]
    assert not [tag for tag, attrs in ELEMENTS if tag == 'style' or tag == 'script' and 'src' not in attrs]


def test_every_file_and_anchor_exists():
    ids = values('id')
    assert len(ids) == len(set(ids))
    links = values('href') + values('src') + re.findall(r'url\((?!#)([^)]*)\)', STYLE) + re.findall(r"src = '([^']+)'", SCRIPT)
    anchors = {link[1:] for link in links if link.startswith('#')} | set(re.findall(r'url\(#([^)]+)\)', PAGE + STYLE))
    assert anchors <= set(ids)
    files = {link for link in links if '//' not in link and not link.startswith('#')}
    assert {'style.css', 'app.js', 'voice.mp3', 'icon.svg'} <= files
    assert not [name for name in files if not (SITE / name).is_file()]


def test_no_placeholders_left():
    assert not re.search(r'\{\{|\[\[|\[[А-ЯЁ ]{4,}\]|TODO|lorem', PAGE)
