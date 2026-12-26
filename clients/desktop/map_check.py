"""Checks of what the Linux program draws itself: the letters, the flat map, the globe and the round button."""
import base64, math, sys, time, zlib
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
import cairo
import app as client
from app import AMSTERDAM, App, Adw, Board, Dial, FlatMap, Globe, GLib, INK, SECTIONS, WheelMotion, lit_sections, place_at, server_place


def picture(width, height, scale=1):
    image = cairo.ImageSurface(cairo.FORMAT_ARGB32, round(width * scale), round(height * scale))
    image.set_device_scale(scale, scale)
    return image


def pixels(image):
    """Rows of colours without the transparency."""
    image.flush()
    data, stride, width = bytes(image.get_data()), image.get_stride(), image.get_width()
    return [[data[row * stride + col * 4:row * stride + col * 4 + 3] for col in range(width)] for row in range(image.get_height())]


def drawn(paint, width, height, scale=1):
    image = picture(width, height, scale)
    paint(Board(cairo.Context(image), width, height, scale))
    image.flush()
    return image


def packed_as_in_the_assets():
    root = Path(__file__).resolve().parents[1] / 'assets'
    if not root.is_dir():
        return      # An unpacked program without the sources of the look.
    for folder, packed in (('fonts', client.LETTERS), ('maps', client.MAPS)):
        for name, data in packed.items():
            found = [path for path in (root / folder).iterdir() if path.name in (name, name + '.ttf', name + '.bin')]
            assert len(found) == 1 and zlib.decompress(base64.b64decode(data)) == found[0].read_bytes(), f'{name} is not the one of the assets'
    assert set(client.MAPS) == {'land-dots.bin', 'coast.bin'} and len(client.LETTERS) >= 4
    assert len(client.LETTER_FILES) == len(client.LETTERS), 'The letters of the look are not loaded'


def flat_map():
    sahara, pacific, patagonia = place_at(12, 23), place_at(-150, 10), place_at(-70, -50)
    # A strip of the world for a low window, and the whole of it.
    for scale, high in ((1, 96), (2, 96), (3, 96), (1, 151), (2, 151), (3, 151)):
        flat, wide = FlatMap(), 358
        drawn(lambda board: flat.paint(board, 'off', None, None, INK['amber']), wide, high, scale)
        rows = pixels(flat.ground)
        left, top, width, height = flat.frame(wide)
        one = scale * client.zoom()
        net_x = {math.floor((left + x + edge) * one) for x in range(0, math.ceil(width), 16) for edge in (-.25, 0, .249)}
        net_y = {math.floor((top + y + edge) * one) for y in range(0, math.ceil(height), 16) for edge in (-.25, 0, .249)}
        sea = tuple(round(part * 255) for part in reversed(INK['background']))
        size, _ = flat.dot(one)
        dots, ink = set(), set()
        for x, y in flat.land(width, height, high - top + 2):
            col, row = (math.floor((start + at) * one) - size // 2 for start, at in ((left, x), (top, y)))
            for down in range(row, row + size):
                for right in range(col, col + size):
                    dots.add((right, down))
                    if 0 <= down < len(rows) and 0 <= right < len(rows[0]) and right not in net_x and down not in net_y:
                        ink.add(rows[down][right])
        assert len(ink) == 1, ('Unequal dots of the land', scale, ink)
        assert abs((max(next(iter(ink))) - max(sea)) * (size / one) ** 2 - 84) < 3, ('The land is not as bright as in the earlier window', scale, ink)
        assert all(max(abs(a - b) for a, b in zip(rows[row][col], sea)) <= 1 for row in range(len(rows)) for col in range(len(rows[0]))
                   if (col, row) not in dots and col not in net_x and row not in net_y), 'Something is drawn on the sea'

        def near(place):
            x, y = (at * one for at in flat.spot(wide, place))
            return sum((col, row) in dots for row in range(round(y - 5 * one), round(y + 5 * one)) for col in range(round(x - 5 * one), round(x + 5 * one)))
        assert not near(pacific), 'The Pacific ocean contains dots'
        assert near(sahara) > 6, 'The land of the Sahara is missing'
        assert (top + height < high) == (high > 96) == (0 < flat.spot(wide, patagonia)[1] < high and bool(near(patagonia))), 'The whole world is not whole'
    here = place_at(37.6, 55.75)

    def view(sign, server=AMSTERDAM, own=here, march=0, wave=-1):
        flat = FlatMap()
        image = drawn(lambda board: flat.paint(board, sign, server, own, INK['mint'], march, wave), 358, 96, 2)
        return bytes(image.get_data()), flat
    # The dots of a connection move and come back to the same picture; so does the wave around a server just chosen.
    first = view('connecting')[0]
    assert first != view('connecting', march=2.5)[0] and first == view('connecting')[0] == view('connecting', march=10)[0]
    assert view('off')[0] != view('off', wave=.3)[0]
    # A line only stands for a connection, and only between two known places.
    for sign in ('off', 'offline', 'closed'):
        assert not view(sign)[1].line, f'A line without a connection: {sign}'
    for sign in ('connecting', 'connected', 'failed'):
        assert view(sign)[1].line and not view(sign, own=None)[1].line and not view(sign, own=None)[1].own
    assert view('off')[1].own and not view('closed')[1].own
    assert server_place('ru') is None, 'The city of this server has not been confirmed'
    empty = view('off', server=None, own=None)[0]
    assert empty != view('off', own=None)[0] and empty == view('closed')[0]


def globe():
    moscow = place_at(37.6, 55.75)

    def view(sign, here=None, name='Амстердам 1', march=0):
        ball = Globe()
        ball.update(AMSTERDAM, here, name, 'Выбран', sign, False)
        return bytes(drawn(lambda board: ball.paint(board, INK['mint'], march, -1), 358, 262, 2).get_data()), ball
    off, ball = view('off', moscow)
    assert not ball.line and ball.own
    assert view('connected', moscow)[1].line and not view('connected')[1].line and not view('connected')[1].own
    assert off != view('off')[0] and view('off')[0] != view('off', name='Амстердам 2')[0], 'Both servers of a city look the same'
    assert view('connecting', moscow)[0] != view('connecting', moscow, march=2.5)[0] and view('connecting', moscow)[0] == view('connecting', moscow)[0]
    assert view('connected', moscow)[0] != view('failed', moscow)[0]


def dial():
    motion, clicks = WheelMotion(), []
    wheel = Dial(motion, False)
    face = dict(sign='open', first='OFF', second='ПОДКЛЮЧИТЬ', phrase=False, on=False, busy=False, lit=0, load=INK['load'])
    wheel.tell('Подключить', 'VPN выключен', **face)
    wheel.connect('clicked', lambda *_: clicks.append(True))
    wheel.emit('clicked')
    assert len(clicks) == 1 and wheel.get_tooltip_text() == 'Подключить'

    def view(**change):
        wheel.tell('Подключить', 'VPN выключен', **{**face, **change})
        return bytes(drawn(wheel.paint, 338, 298, 2).get_data())
    states = [view(), view(on=True, sign='closed', first='ON', second='ОТКЛЮЧИТЬ'), view(busy=True, first='…', second='ПОДКЛЮЧАЕМ'),
              view(sign='cross', second='ПОВТОРИТЬ'), view(sign='nonetwork', second='НЕТ СЕТИ'), view(lit=22), view(lit=64), view(lit=64, load=INK['hot'])]
    assert len(set(states)) == len(states), 'Two states of the button look the same'
    assert view() == states[0]
    # The runner of a connection moves; the whole circle of sections is 100 %.
    motion.start()
    motion.advance(26.9)
    assert motion.moving
    motion.advance(.1)
    assert not motion.moving, 'Three rounds of nine seconds, not more'
    motion.start()
    motion.advance(1)
    assert view(busy=True, first='…', second='ПОДКЛЮЧАЕМ') != states[2]
    motion.advance(100)
    assert not motion.moving and view(busy=True, first='…', second='ПОДКЛЮЧАЕМ') == states[2], 'The wheel does not stop after three rounds'
    assert [lit_sections(value) for value in (None, 0, .1, 34, 50, 80, 100, 250)] == [0, 0, 1, 22, 32, 52, SECTIONS, SECTIONS]


def load():
    """A missing, an old or a foreign answer is never shown as a server without load."""
    app = App(smoke=True)
    app.ru, app.driver, app.active, app.items = True, object(), False, [('other', 'Other'), ('fixture', 'Fixture')]
    app.selected_id = app.load_ident = 'fixture'
    app.paint()
    context = GLib.MainContext.default()

    def shown():
        while context.pending():
            context.iteration(False)
        app.render_server_load()
        return app.gauge.lit, app.load_label.get_text(), app.load_label.get_tooltip_text()

    def nothing(what):
        lit, text, whole = shown()
        assert lit == 0 and '%' not in text and '—' in text and 'Нет данных' in whole, (what, lit, text, whole)
    try:
        app.load_sample = dict(country='nl', observed_at=time.time(), cpu=30, rx=80, tx=70, percent=80)
        lit, text, whole = shown()
        assert lit == lit_sections(80) == 52 and '80%' in text and '80%' in whole
        assert not app.toggle.get_visible() and app.toggle.get_parent() is None
        for percent, hot in ((84, False), (84.4, False), (84.6, True), (85, True), (100, True)):
            app.load_sample['percent'] = percent
            shown()
            assert (client.COLOURS['hot'] in app.load_label.get_label()) is hot and (app.gauge.face['load'] == INK['hot']) is hot, percent
        app.load_sample['percent'] = None
        lit, text, whole = shown()
        assert lit == 0 and '—' in text and '%' not in text and 'Ёмкость канала ещё не задана' in whole
        app.load_sample.update(percent=80, observed_at=time.time() - 46)
        nothing('old')
        app.load_sample['observed_at'] = time.time()
        assert shown()[0] == 52
        app.selected_id = 'other'
        nothing('another server')
        app.selected_id, app.load_sample = 'fixture', None
        nothing('none')
    finally:
        app.close(True)


if __name__ == '__main__':
    try:
        Adw.init()
        for check, words in ((load, 'Load: percentage, missing capacity, stale data and server switch passed'),
                             (packed_as_in_the_assets, 'Look: letters and maps are those of the assets'),
                             (flat_map, 'Map: 3 scales, equal dots, empty sea, land, motion and no line without a connection passed'),
                             (globe, 'Globe: both servers of a city, no place without permission, line, motion passed'),
                             (dial, 'Button: one callback for a press, every state has its picture, three rounds passed')):
            check()
            print(words, flush=True)
    except Exception:
        import os, traceback
        if os.environ.get('GITHUB_ACTIONS'):
            detail = traceback.format_exc().replace('%', '%25').replace('\r', '%0D').replace('\n', '%0A')
            print('::error title=Native map check::' + detail, flush=True)
        raise
