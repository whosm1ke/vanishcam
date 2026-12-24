"""The way to the virtual camera, on a block of memory with another name: OBS is not needed and is not disturbed."""

import mmap
import struct

import numpy as np
import pytest

from vanishcam import obs

WIDTH, HEIGHT = 64, 32
PICTURE = WIDTH * HEIGHT * 3 // 2


@pytest.fixture(autouse=True)
def own_block(monkeypatch):
    monkeypatch.setattr(obs, "_BLOCK", "VanishCamTestVideo")
    monkeypatch.setattr(obs, "installed", lambda: True)


def read(size: int, start: int = 0) -> bytes:
    with mmap.mmap(-1, start + size, tagname="VanishCamTestVideo", access=mmap.ACCESS_READ) as block:
        return block[start:start + size]


def test_header_is_what_the_driver_expects():
    with obs.ObsCamera(WIDTH, HEIGHT, 30):
        header = struct.unpack("<9I4xQ32x", read(80))
    assert header == (0, 0, 1, 96, 3200, 6304, 0, WIDTH, HEIGHT, 333333)


def test_frames_are_written_in_turn_and_then_announced():
    with obs.ObsCamera(WIDTH, HEIGHT, 30) as camera:
        for shade, start in ((50, 3200), (150, 6304), (250, 96), (100, 3200)):
            camera.send(np.full((HEIGHT, WIDTH, 3), shade, np.uint8))
            picture = np.frombuffer(read(PICTURE, start + 32), np.uint8)
            assert np.abs(picture[:WIDTH * HEIGHT].astype(int) - (16 + shade * 219 / 255)).max() <= 1
            assert np.abs(picture[WIDTH * HEIGHT:].astype(int) - 128).max() <= 1          # grey has no colour
        assert struct.unpack("<3I", read(12)) == (4, 4, 2)


@pytest.mark.parametrize(("colour", "expected"), [((255, 0, 0), (41, 240, 110)), ((0, 255, 0), (145, 54, 34)),
                                                  ((0, 0, 255), (82, 90, 240)), ((255, 255, 255), (235, 128, 128))])
def test_colours_are_those_of_video(colour, expected):
    out = np.zeros(PICTURE, np.uint8)
    obs.to_nv12(np.full((HEIGHT, WIDTH, 3), colour, np.uint8), out)
    found = out[0], out[WIDTH * HEIGHT], out[WIDTH * HEIGHT + 1]
    assert np.abs(np.array(found, int) - expected).max() <= 1


def test_only_one_program_can_send_at_a_time():
    with obs.ObsCamera(WIDTH, HEIGHT, 30), pytest.raises(obs.CameraBusy):
        obs.ObsCamera(WIDTH, HEIGHT, 30)
    obs.ObsCamera(WIDTH, HEIGHT, 30).close()


def test_driver_that_is_not_installed_is_named(monkeypatch):
    monkeypatch.setattr(obs, "installed", lambda: False)
    with pytest.raises(obs.CameraMissing):
        obs.ObsCamera(WIDTH, HEIGHT, 30)


def test_closing_twice_does_no_harm():
    camera = obs.ObsCamera(WIDTH, HEIGHT, 30)
    camera.send(np.zeros((HEIGHT, WIDTH, 3), np.uint8))
    camera.close()
    camera.close()
