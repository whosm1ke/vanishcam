import argparse
import time

import cv2
import numpy as np
import pytest

from vanishcam import simulation
from vanishcam.engine import open_virtual_camera
from vanishcam.gestures import Combo, ComboMachine
from vanishcam.settings import HEIGHT, WIDTH
from vanishcam.video import CameraThread, list_physical_cameras


@pytest.fixture
def clip(tmp_path):
    """Half a second of video: the brightness tells the frames apart."""
    path = tmp_path / "clip.avi"
    writer = cv2.VideoWriter(str(path), cv2.VideoWriter_fourcc(*"MJPG"), 30, (320, 180))
    for number in range(15):
        writer.write(np.full((180, 320, 3), number * 15, np.uint8))
    writer.release()
    return path


@pytest.fixture
def options(monkeypatch):
    def configure(*arguments):
        parser = argparse.ArgumentParser()
        simulation.add_arguments(parser)
        monkeypatch.setattr(simulation, "active", simulation.active)
        return simulation.configure(parser.parse_args([str(argument) for argument in arguments]))
    return configure


def test_nothing_is_simulated_by_default(options):
    assert options() is False
    assert simulation.active.video is None


def test_video_replaces_the_webcam_and_plays_in_a_loop(options, clip):
    assert options("--video", clip)
    cameras = list_physical_cameras()
    assert [camera.name for camera in cameras] == ["clip.avi"]
    thread = CameraThread(cameras[0], lambda text: None)
    thread.start()
    seen, version, end = set(), 0, time.perf_counter() + 1.3
    while time.perf_counter() < end:
        version, frame = thread.frames.wait_newer(version, 0.5)
        assert frame.image.shape == (HEIGHT, WIDTH, 3)
        seen.add(int(frame.image[0, 0, 0]) // 15)
    thread.stop_event.set()
    thread.join(2)
    assert version > 25, "about 30 frames a second, so the file has started over"
    assert len(seen) > 12


def test_scheduled_gesture_fires_the_combination(options):
    options("--gestures", "1:Victory 3:Closed_Fist+Closed_Fist")
    machine = ComboMachine([Combo("v", "", (("Victory",),), "ash"),
                            Combo("r", "", (("Closed_Fist", "Closed_Fist"),), "do/record")])
    moments = [simulation.active.started + n / 10 for n in range(50)]
    fired = [machine.update(list(simulation.active.poses(now)), now) for now in moments]
    assert [combo.id for combo in fired if combo] == ["v", "r"]


def test_wrong_schedule_is_explained():
    with pytest.raises(argparse.ArgumentTypeError, match="seconds:gesture"):
        simulation.schedule("12")


def test_output_without_obs_can_be_saved(options, tmp_path):
    options("--no-obs", "--save", tmp_path / "call.mp4")
    with open_virtual_camera() as output:
        for _ in range(10):
            output.send(np.zeros((HEIGHT, WIDTH, 3), np.uint8))
            output.sleep_until_next_frame()
    assert cv2.VideoCapture(str(tmp_path / "call.mp4")).get(cv2.CAP_PROP_FRAME_COUNT) == 10
