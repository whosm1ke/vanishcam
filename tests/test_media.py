import wave

import cv2
import numpy as np
import pytest

from vanishcam.common import Latest, smoothstep
from vanishcam.effects import SOUNDS
from vanishcam.guard import follow_edges, grow
from vanishcam.settings import HEIGHT, WIDTH
from vanishcam.sound import SOUND_TAIL, read_wav, synthesize_sound
from vanishcam.video import Background, fit_frame


@pytest.mark.parametrize("kind", [kind for kind in SOUNDS if kind != "none"])
@pytest.mark.parametrize("vanishing", [True, False])
def test_sounds_have_the_right_length_and_do_not_clip(kind, vanishing):
    sound = synthesize_sound(kind, vanishing, 1.0)
    assert sound.shape[1] == 2
    assert abs(len(sound) / 44_100 - 1.0) <= SOUND_TAIL + 0.01
    assert 0.05 < np.abs(sound).max() <= 1.0


@pytest.mark.parametrize("width", [1, 2, 4])
def test_reads_wav_of_different_depth(tmp_path, width):
    path = tmp_path / "a.wav"
    wanted = np.array([0.0, 0.5, -0.5, 0.25])
    top = 2 ** (8 * width - 1)
    data = (wanted * top + (128 if width == 1 else 0)).astype({1: np.uint8, 2: "<i2", 4: "<i4"}[width])
    with wave.open(str(path), "wb") as file:
        file.setnchannels(1)
        file.setsampwidth(width)
        file.setframerate(8000)
        file.writeframes(data.tobytes())
    sound, rate = read_wav(path)
    assert rate == 8000
    np.testing.assert_allclose(sound[:, 0], wanted, atol=0.01)


@pytest.mark.parametrize("shape", [(480, 640), (1080, 1920), (HEIGHT, WIDTH), (2000, 900)])
def test_any_camera_frame_is_fitted(shape):
    frame = fit_frame(np.zeros((*shape, 3), np.uint8))
    assert frame.shape == (HEIGHT, WIDTH, 3)


def test_median_removes_somebody_who_walked_by():
    frames = [np.full((HEIGHT, WIDTH, 3), 100, np.uint8) for _ in range(9)]
    for number, frame in enumerate(frames):
        frame[:, number * 40:number * 40 + 40] = 250
    assert (Background.from_frames(frames).image == 100).all()


def test_mask_grows_with_a_soft_edge():
    mask = np.zeros((216, 384), bool)
    mask[100:110, 100:110] = True
    grown = grow(mask, 10, 10)
    assert grown[105, 105] == pytest.approx(1.0)
    assert (grown > 0).sum() > 100
    assert grown[0, 0] == 0.0


def test_smoothstep():
    np.testing.assert_allclose(smoothstep(0.0, 1.0, np.array([-1.0, 0.0, 0.5, 1.0, 2.0])), [0, 0, 0.5, 1, 1])


def test_latest_gives_only_new_values():
    cell = Latest()
    assert cell.wait_newer(0, 0.01) == (0, None)
    cell.put("a")
    cell.put("b")
    assert cell.wait_newer(0, 0.01) == (2, "b")
    assert cell.wait_newer(2, 0.01) == (2, None)


@pytest.mark.skipif(not hasattr(cv2, "ximgproc"), reason="needs the extended build of OpenCV to compare with")
@pytest.mark.parametrize(("radius", "softness"), [(5, 1e-3), (4, 4e-4)])
def test_edges_are_followed_exactly_as_opencv_does_it(radius, softness):
    picture = cv2.GaussianBlur(np.random.default_rng(3).random((144, 256), np.float32), (0, 0), 2)
    mask = np.zeros_like(picture)
    mask[60:, 90:170] = 1                        # a person always touches the bottom of the frame
    wanted = cv2.ximgproc.guidedFilter(picture, mask, radius, softness)
    assert np.abs(follow_edges(picture, mask, radius, softness) - wanted).max() < 1e-4
