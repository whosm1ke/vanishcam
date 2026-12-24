"""The room picture belongs to one camera."""

import queue
from types import SimpleNamespace

import pytest

from vanishcam.engine import Engine


@pytest.mark.parametrize("hidden, moving", [(False, False), (True, False), (False, True)])
def test_picture_of_another_camera_is_forgotten_only_while_the_person_is_visible(hidden, moving):
    """With it the call would see the wrong room. But a hidden person must stay hidden."""
    engine = Engine.__new__(Engine)
    engine._commands = queue.Queue()
    engine._matting = SimpleNamespace(background="room")
    engine._background, engine.has_background = "room", True
    engine.hidden, engine.in_transition = hidden, moving
    engine.forget_background()
    engine._run_commands(0.0)
    keeps = hidden or moving
    assert engine.has_background is keeps
    assert (engine._background, engine._matting.background) == (("room", "room") if keeps else (None, None))
