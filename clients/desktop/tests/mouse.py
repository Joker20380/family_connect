"""Real presses of the mouse and the keyboard through XTest, for tests with a virtual display."""
import ctypes
import ctypes.util
import os
import time

from app import Gdk, GLib
from gi.repository import Graphene


def wait(seconds=.1):
    deadline = time.monotonic() + seconds
    while time.monotonic() < deadline:
        while GLib.MainContext.default().pending():
            GLib.MainContext.default().iteration(False)
        time.sleep(.004)


def wait_for(ready, seconds=5):
    deadline = time.monotonic() + seconds
    while time.monotonic() < deadline:
        wait(.02)
        if ready():
            return
    raise AssertionError('This did not happen in time')


class Input:
    """One connection to the display. Places are given in pixels of a part of the window."""

    def __init__(self):
        self.x11, self.xtest = (ctypes.CDLL(ctypes.util.find_library(name)) for name in ('X11', 'Xtst'))
        number, pointer, whole, real = ctypes.c_int, ctypes.c_void_p, ctypes.c_ulong, ctypes.c_uint
        for library, name, result, arguments in (
                (self.x11, 'XOpenDisplay', pointer, [ctypes.c_char_p]), (self.x11, 'XDefaultRootWindow', whole, [pointer]),
                (self.x11, 'XSync', number, [pointer, number]), (self.x11, 'XCloseDisplay', number, [pointer]),
                (self.x11, 'XKeysymToKeycode', ctypes.c_ubyte, [pointer, whole]),
                (self.x11, 'XTranslateCoordinates', number, [pointer, whole, whole, number, number, pointer, pointer, pointer]),
                (self.xtest, 'XTestFakeMotionEvent', number, [pointer, number, number, number, whole]),
                (self.xtest, 'XTestFakeButtonEvent', number, [pointer, real, number, whole]),
                (self.xtest, 'XTestFakeKeyEvent', number, [pointer, real, number, whole])):
            getattr(library, name).restype, getattr(library, name).argtypes = result, arguments
        self.display = self.x11.XOpenDisplay(os.environ['DISPLAY'].encode())
        assert self.display

    def place(self, widget, x, y):
        window = widget.get_root()
        found, point = widget.compute_point(window, Graphene.Point().init(x, y))
        assert found and widget.get_mapped()
        scale, left, top, child = window.get_scale_factor(), ctypes.c_int(), ctypes.c_int(), ctypes.c_ulong()
        assert self.x11.XTranslateCoordinates(self.display, window.get_surface().get_xid(), self.x11.XDefaultRootWindow(self.display),
                                              round(point.x * scale), round(point.y * scale), ctypes.byref(left), ctypes.byref(top), ctypes.byref(child))
        return left.value, top.value

    def move(self, widget, x=None, y=None):
        x, y = widget.get_width() / 2 if x is None else x, widget.get_height() / 2 if y is None else y
        self.xtest.XTestFakeMotionEvent(self.display, -1, *self.place(widget, x, y), 0)
        self.done()

    def button(self, pressed, number=1):
        self.xtest.XTestFakeButtonEvent(self.display, number, int(pressed), 0)
        self.done()

    def done(self):
        self.x11.XSync(self.display, 0)
        wait(.04)

    def click(self, widget, x=None, y=None, number=1, times=1):
        self.move(widget, x, y)
        for _ in range(times):
            self.button(True, number)
            self.button(False, number)
        wait(.06)

    def drag(self, widget, start, *places):
        """Pressed at the start, held over the places and let go at the last one."""
        self.move(widget, *start)
        self.button(True)
        for place in places:
            self.move(widget, *place)
        self.button(False)
        wait(.06)

    def key(self, value, *held):
        codes = [self.x11.XKeysymToKeycode(self.display, code) for code in (*held, value)]
        assert all(codes), 'This keyboard has no such key'
        for code in codes:
            self.xtest.XTestFakeKeyEvent(self.display, code, 1, 0)
        for code in reversed(codes):
            self.xtest.XTestFakeKeyEvent(self.display, code, 0, 0)
        self.done()
        wait(.06)

    def close(self):
        self.x11.XCloseDisplay(self.display)


def click(widget, *place, **options):
    """One press where nothing else is needed."""
    pointer = Input()
    try:
        pointer.click(widget, *place, **options)
    finally:
        pointer.close()


TAB, ESCAPE, ENTER, SPACE = Gdk.KEY_Tab, Gdk.KEY_Escape, Gdk.KEY_Return, Gdk.KEY_space
