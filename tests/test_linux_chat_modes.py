"""The Codec2 modes of the Linux voice adapter, checked without the real library and without sound."""
from types import SimpleNamespace

import pytest

from messenger.v2 import model
from provisioning import chat_audio
from provisioning.chat_audio import COMMON, OPUS, RADIO, AudioError, RadioCodec, radio_modes

# Library mode: (samples in a frame, bits in a frame), as libcodec2 1.2.0 answers.
RELEASED = {0: (160, 64), 1: (160, 48), 2: (320, 64), 3: (320, 56), 4: (320, 52), 5: (320, 48), 8: (320, 28)}


def library(frames):
    """libcodec2 as ``ctypes`` shows it, reduced to what is asked before any sound is coded."""
    opened = []
    def create(mode):
        if mode not in frames:
            return None
        opened.append(mode)
        return mode + 1
    return SimpleNamespace(opened=opened, codec2_create=create,
                           codec2_destroy=lambda handle: opened.remove(handle - 1),
                           codec2_samples_per_frame=lambda handle: frames[handle - 1][0],
                           codec2_bits_per_frame=lambda handle: frames[handle - 1][1],
                           codec2_encode=lambda *_: None, codec2_decode=lambda *_: None)


@pytest.fixture
def installed(monkeypatch):
    def install(frames):
        fake = library(frames)
        monkeypatch.setattr(chat_audio.ctypes, 'CDLL', lambda name: fake)
        return fake
    return install


def test_every_mode_has_the_frames_that_the_second_core_sends():
    assert OPUS == model.OPUS and set(RADIO) == set(model.RADIO_FRAMES)
    for mode, (_, samples, size) in RADIO.items():
        assert model.RADIO_FRAMES[mode] == (size, samples * 1000 // 8000)
    # Bytes for a second of speech, lightest first: 700C, 1200, 1600, 2400, 3200.
    weights = {mode: size * 8000 // samples for mode, (_, samples, size) in RADIO.items()}
    assert weights == {3: 100, 4: 150, 7: 200, 8: 300, 9: 400}
    assert COMMON == min(model.LEGACY_RADIO, key=weights.get) == 7


def test_a_computer_tells_only_the_modes_that_its_library_has(installed):
    fake = installed(RELEASED)
    assert radio_modes() == (3, 4, 7, 8, 9) and fake.opened == []
    older = installed({mode: frame for mode, frame in RELEASED.items() if mode != 8})      # No 700C.
    assert radio_modes() == (4, 7, 8, 9) and older.opened == []
    # A library whose 1200 has another frame would produce what no application reads.
    other = installed({**RELEASED, 5: (320, 40)})
    assert radio_modes() == (3, 7, 8, 9) and other.opened == []


def test_without_the_library_no_codec2_mode_is_told(monkeypatch):
    def missing(name):
        raise OSError(name)
    monkeypatch.setattr(chat_audio.ctypes, 'CDLL', missing)
    assert radio_modes() == ()
    with pytest.raises(AudioError, match='audio_unavailable'):
        RadioCodec()


def test_a_library_that_is_not_the_expected_one_does_not_stop_an_account_from_opening(installed):
    fake = installed(RELEASED)
    del fake.codec2_bits_per_frame      # Another library under the same name.
    assert radio_modes() == ()
    def broken(mode):
        raise RuntimeError('unexpected')
    fake = installed(RELEASED)
    fake.codec2_create = broken
    assert radio_modes() == ()


@pytest.mark.parametrize('bits, fits', [(28, True), (25, True), (32, True), (24, False), (33, False)])
def test_a_frame_of_700c_is_its_bits_in_four_bytes(installed, bits, fits):
    fake = installed({**RELEASED, 8: (320, bits)})
    assert RadioCodec().supports(3) is fits and fake.opened == []


def test_sound_is_not_coded_with_a_frame_that_differs(installed):
    fake = installed({**RELEASED, 8: (320, 56), 2: (160, 64)})
    for mode, raw in ((3, bytes(640)), (7, bytes(640))):
        with pytest.raises(AudioError, match='unsupported_codec'):
            RadioCodec().transform(raw, mode)
        with pytest.raises(AudioError, match='unsupported_codec'):
            RadioCodec().transform(bytes(RADIO[mode][2]), mode, decode=True)
    assert fake.opened == []
    for mode in (True, 5, 16, '3', None):
        with pytest.raises(AudioError, match='unsupported_codec'):
            RadioCodec().transform(bytes(640), mode)
