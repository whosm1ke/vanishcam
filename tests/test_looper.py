"""Recording copies: when the microphone listens and when it does not."""

import time

import numpy as np
import pytest

from vanishcam.looper import LoopStation


class Hub:
    def __init__(self):
        self.listening = self.playing = False
        self.opened = 0

    def open_mic(self):
        self.listening = True
        self.opened += 1

    def close_mic(self):
        self.listening = False

    def play(self, _mix):
        self.playing = True

    def stop(self):
        self.playing = False

    def take(self, _start, count):
        return np.zeros(count, np.float32)

    def heard_until(self):
        return time.perf_counter() + 10

    def close(self):
        pass


@pytest.fixture
def station():
    loops = LoopStation(Hub(), lambda text: None)
    yield loops
    loops.close()


def test_microphone_is_off_while_the_copies_play(station):
    station.record()
    station.tick()
    assert station.recording and station._hub.listening
    assert station.finishing
    station.record()                             # finished: the copy plays, the last sounds are still being taken
    station.tick()
    assert station.layers and station._hub.listening
    station._mic_until = 0.0                     # a few seconds later
    station.tick()
    assert not station._hub.listening
    assert station._hub.playing, "the copy must keep playing"
    station.record()
    assert station._hub.listening and station._hub.opened == 2
    assert station.recording and not station.finishing, "the next copy has a set length: the button cancels it"
