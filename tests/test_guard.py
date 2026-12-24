"""The room picture that the app keeps up to date by itself."""

import numpy as np

from vanishcam.common import MASK_H, MASK_W
from vanishcam.guard import PlateLearner


def test_still_room_does_not_get_darker_second_by_second():
    """Cut fractions darkened everything but the place behind the person: after vanishing their silhouette was seen."""
    learner = PlateLearner()
    room = np.full((720, 1280, 3), 150, np.uint8)
    small = np.full((MASK_H, MASK_W, 3), 150, np.uint8)
    person = np.zeros((MASK_H, MASK_W), np.float32)
    person[40:, 100:180] = 1.0
    difference = np.zeros((MASK_H, MASK_W), np.float32)
    plate, noise = room.copy(), np.random.default_rng(1)
    for second in range(1, 60):
        frame = np.clip(room + noise.normal(0, 1.5, room.shape), 0, 255).astype(np.uint8)
        fresh = learner.update(frame, small, person, person, plate, difference, np.ones(3, np.float32), float(second))
        plate = plate if fresh is None else fresh
    assert abs(plate.astype(float)[:, :200].mean() - 150) < 0.7
