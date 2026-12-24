""""Invisible household": tells the owner of the frame from everybody who appears behind."""

from __future__ import annotations

from collections import deque
from dataclasses import dataclass

import cv2
import numpy as np

from .common import MASK_H, MASK_W
from .faces import Face
from .options import opt
from .settings import HEIGHT

_Y, _X = np.mgrid[0:MASK_H, 0:MASK_W].astype(np.float32)
_PX = MASK_H / HEIGHT            # frame pixels to mask pixels


def grow(mask: np.ndarray, radius: float, feather: float) -> np.ndarray:
    """Grows a binary mask by radius pixels and adds a soft edge that is feather pixels wide."""
    if not mask.any():
        return np.zeros(mask.shape, np.float32)
    distance = cv2.distanceTransform((~mask).astype(np.uint8), cv2.DIST_L2, 5)
    return np.clip(1.0 - (distance - radius) / max(feather, 0.5), 0.0, 1.0)


def follow_edges(picture: np.ndarray, mask: np.ndarray, radius: int, softness: float) -> np.ndarray:
    """The guided filter: moves the edge of a mask to the nearest edge in the grey picture, 0..1.

    Written out because OpenCV has it only in its extended build, which is a quarter larger.
    """
    def mean(values: np.ndarray) -> np.ndarray:
        return cv2.blur(values, (2 * radius + 1, 2 * radius + 1), borderType=cv2.BORDER_REFLECT)

    picture_mean, mask_mean = mean(picture), mean(mask)
    slope = (mean(picture * mask) - picture_mean * mask_mean) / (mean(picture * picture) - picture_mean ** 2 + softness)
    return mean(slope) * picture + mean(mask_mean - slope * picture_mean)


@dataclass(frozen=True)
class Split:
    own: np.ndarray              # float32: the owner (or everybody who is allowed)
    hide: np.ndarray             # float32: what to cover, with a margin and a soft edge
    intruder: np.ndarray         # float32: the stranger's silhouette itself, without the margin
    visitors: float              # share of the frame taken by strangers
    present: bool                # whether the owner is in the frame


def _body_cost(face: Face) -> np.ndarray:
    """How far every point is from the body of a person with this face: 0 at the face, more farther away."""
    cx, cy = face.center[0] * MASK_W, face.center[1] * MASK_H
    w, h = max(face.box[2] * MASK_W, 4.0), max(face.box[3] * MASK_H, 4.0)
    below = np.clip((_Y - cy) / h, 0.0, 2.2)
    half_width = w * (0.75 + 0.85 * below)           # the shoulders are wider than the head
    side = np.abs(_X - cx) / half_width
    above = np.clip((cy - _Y) / (1.1 * h), 0.0, None)
    return side * side + above * above


class Guard:
    REENTER = 0.7                # s; how long a person must stay in the frame to become the owner

    def __init__(self) -> None:
        self.reset()

    def reset(self) -> None:
        self._own = np.zeros((MASK_H, MASK_W), np.float32)
        self._hide = np.zeros((MASK_H, MASK_W), np.float32)
        self._present = False
        self._seen_at = -1e9
        self._face_size = 0.0                        # size of the owner's face, share of the height
        self._level = 0.62                           # its depth
        self._stranger_since: float | None = None
        self._candidate_since: float | None = None
        self._last = 0.0
        self._timer = np.zeros((MASK_H, MASK_W), np.float32)
        self._colors = np.zeros(4096, np.float32)    # colour histogram of the owner: 16 x 16 x 16
        self._others = np.zeros((MASK_H, MASK_W), bool)

    # ── Who the owner is ──

    def _owners(self, faces: list[Face], now: float) -> tuple[list[Face], list[Face]]:
        """Splits the faces into the owner's and the strangers'."""
        if not faces:
            self._candidate_since = None
            return [], []
        keep = opt["guard.keep"]
        biggest = max(faces, key=lambda f: f.box[3])
        overlap = {id(f): self._inside_own(f) for f in faces}
        tracked = max(faces, key=lambda f: overlap[id(f)])
        if keep == "face" and any(f.checked for f in faces):
            known = [f for f in faces if f.name]
            if known:
                self._stranger_since = None
                return known, [f for f in faces if not f.name]
            # The known person was not recognised: maybe they turned away. Give them a second and a half.
            if self._present and overlap[id(tracked)] > 0.4:
                self._stranger_since = now if self._stranger_since is None else self._stranger_since
                if now - self._stranger_since < 1.5:
                    return [tracked], [f for f in faces if f is not tracked]
            return [], faces
        if self._present and overlap[id(tracked)] > 0.4:
            owner = tracked
            if keep == "near" and biggest is not tracked and biggest.box[3] > 1.3 * tracked.box[3]:
                owner = biggest
            return [owner], [f for f in faces if f is not owner]
        if self._present and now - self._seen_at < 1.0:
            return [], [f for f in faces if overlap[id(f)] <= 0.4]
        # Nobody was in the frame. A person clearly farther than the owner does not become one: it is a passer-by.
        if keep == "tracked" and self._face_size and biggest.box[3] < 0.62 * self._face_size:
            self._candidate_since = None
            return [], faces
        self._candidate_since = now if self._candidate_since is None else self._candidate_since
        if self._face_size and now - self._candidate_since < self.REENTER:
            return [], faces
        return [biggest], [f for f in faces if f is not biggest]

    def _inside_own(self, face: Face) -> float:
        x0, y0 = int(face.box[0] * MASK_W), int(face.box[1] * MASK_H)
        x1, y1 = int((face.box[0] + face.box[2]) * MASK_W) + 1, int((face.box[1] + face.box[3]) * MASK_H) + 1
        patch = self._own[max(y0, 0):max(y1, 0), max(x0, 0):max(x1, 0)]
        return float(patch.mean()) if patch.size else 0.0

    @staticmethod
    def _face_level(face: Face, height: np.ndarray) -> float:
        cx, cy = int(face.center[0] * MASK_W), int(face.center[1] * MASK_H)
        rw, rh = max(int(face.box[2] * MASK_W * 0.25), 1), max(int(face.box[3] * MASK_H * 0.25), 1)
        patch = height[max(cy - rh, 0):cy + rh + 1, max(cx - rw, 0):cx + rw + 1]
        return float(np.median(patch)) if patch.size else 0.0

    # ── Splitting the frame ──

    def split(self, small: np.ndarray, person: np.ndarray, difference: np.ndarray, height: np.ndarray | None,
              faces: list[Face], hands: list[tuple[float, float]], now: float, late_depth: bool = False) -> Split:
        """small: the frame; person: probability of a person; difference: from the room; height: depth or None.

        late_depth: the depth is a few frames older than the frame (a weak graphics card).
        """
        self._late = late_depth
        elapsed = min(max(now - self._last, 0.0), 0.5)
        self._last = now
        if not opt["guard.depth"]:
            height = None
        people = person > 0.5
        active = (difference > opt["guard.sensitivity"]) | people
        owners, strangers = self._owners(faces, now)
        tracking = self._present and (owners or now - self._seen_at < 1.0 or not strangers)

        own = np.zeros((MASK_H, MASK_W), bool)
        if owners or tracking:
            own = self._own_region(small, active, people, height, owners, strangers, hands)
        elif not self._present and not faces and people.mean() > 0.10 and not self._face_size:
            own = people.copy()                      # no face seen yet, but somebody big is in front of the camera

        area = float(own.mean())
        if area > 0.015:
            if not self._present:
                self._own = own.astype(np.float32)
                self._colors[:] = 0.0
            self._present = True
            self._seen_at = now
            soft = self._own * 0.35 + own * 0.65
            self._own = soft.astype(np.float32)
            if owners and opt["guard.keep"] != "face":
                size = max(f.box[3] for f in owners)
                self._face_size = size if not self._face_size else self._face_size * 0.97 + size * 0.03
            if height is not None:
                level = float(np.median(height[own][::5]))
                self._level = level if abs(level - self._level) > 0.25 else self._level * 0.85 + level * 0.15
            self._remember_colors(small, own)
        else:
            self._own *= 0.0
            if now - self._seen_at > 0.4:
                self._present = False

        away_everyone = not self._present and opt["guard.away"] == "everyone"
        intruder = active & (self._own < 0.4)
        intruder = self._significant(intruder, people, faces if not owners else strangers)
        if self._present:
            sliver = active & (self._own < 0.4) & ~intruder & (cv2.blur(self._own, (9, 9)) > 0.05)
            self._own = np.where(sliver, 0.65, self._own).astype(np.float32)     # the moving edge of the owner
        self._others = intruder & people
        visitors = float((intruder & people).mean())
        if away_everyone:
            blank = np.zeros((MASK_H, MASK_W), np.float32)
            return Split(person, blank, blank, 0.0, False)

        hide = grow(intruder, opt["guard.margin"] * _PX, opt["guard.feather"] * _PX)
        own_edge = self._own
        if intruder.any() and self._present:         # the owner's edge next to a stranger is refined by the frame itself
            gray = cv2.cvtColor(small, cv2.COLOR_BGR2GRAY).astype(np.float32) / 255.0
            own_edge = follow_edges(gray, cv2.GaussianBlur(self._own, (0, 0), 0.8), 4, 4e-4)
        keep = np.clip((own_edge - 0.15) * 1.7, 0.0, 1.0)    # the stranger's margin does not go over the owner
        hide = hide * (1.0 - keep)
        hold, fade = opt["guard.hold"], opt["guard.fade"]
        if hold + fade > 0:
            # Cover quickly, uncover slowly.
            self._timer = np.where(hide > 0.02, hold + fade, np.maximum(self._timer - elapsed, 0.0))
            released = np.clip(self._timer / max(fade, 1e-3), 0.0, 1.0)
            self._hide = np.maximum(hide, self._hide * released * (1.0 - keep))
        else:
            self._hide = hide
        return Split(self._own.copy(), self._hide.astype(np.float32), intruder.astype(np.float32), visitors, self._present)

    def _own_region(self, small: np.ndarray, active: np.ndarray, people: np.ndarray, height: np.ndarray | None,
                    owners: list[Face], strangers: list[Face], hands: list[tuple[float, float]]) -> np.ndarray:
        """The part of active that belongs to the owner."""
        if opt["guard.touching"] == "keep":          # a hug: keep both
            strangers = [f for f in strangers if not self._beside(f, height, owners)]
        if height is not None and self._level > 0.15:
            parts = self._parts_by_depth(active, height)
        else:
            parts = active & self._familiar(small, active, hands)
        count, labels, stats, _centers = cv2.connectedComponentsWithStats(parts.astype(np.uint8), connectivity=4)
        flat, size = labels.ravel(), np.maximum(stats[:, cv2.CC_STAT_AREA], 1)
        overlap = np.bincount(flat, weights=self._own.ravel(), minlength=count) / size
        human = np.bincount(flat, weights=people.ravel(), minlength=count) / size
        own = overlap > 0.4
        if height is not None:
            level = np.bincount(flat, weights=height.ravel(), minlength=count) / size
            limit = self._level * (1.0 - opt["guard.behind"])
            touching = np.bincount(flat, weights=(cv2.blur(self._own, (15, 15)) > 0.02).ravel(), minlength=count) > 0
            own &= level > limit * 0.75
            own |= (overlap > 0.12) & (level > limit)
            known = np.bincount(flat, weights=(self._colors[self._bins(small)] > 0.002).ravel(), minlength=count) / size
            alien = np.bincount(flat, weights=self._others.ravel(), minlength=count) / size
            own &= alien < 0.5
            # A hand in front of the body: touches the owner, is closer than them and has their colours.
            own |= touching & (human > 0.3) & (level > self._level * 0.97) & (size > 30) & (known > 0.35) & (alien < 0.15)

        def part_at(x: float, y: float) -> int:
            return int(labels[min(max(int(y * MASK_H), 0), MASK_H - 1), min(max(int(x * MASK_W), 0), MASK_W - 1)])

        for x, y in [f.center for f in owners] + hands:
            own[part_at(x, y)] = True
        shared: list[Face] = []                      # a stranger at the same distance merged with the owner
        for stranger in strangers:
            number = part_at(*stranger.center)
            if any(part_at(*f.center) == number for f in owners) or overlap[number] > 0.4:
                shared.append(stranger)
            else:
                own[number] = False
        own[0] = False
        result = own[labels]
        if shared:
            mine = np.minimum.reduce([_body_cost(f) for f in owners]) if owners else 3.0 * (1.0 - self._own)
            result &= mine <= np.minimum.reduce([_body_cost(f) for f in shared])

        # Points on the borders go to the nearest part.
        rest = active & ~parts
        if rest.any() and result.any():
            others = parts & ~result & (size[labels] > 12)
            to_own = cv2.distanceTransform((~result).astype(np.uint8), cv2.DIST_L2, 3)
            if others.any():
                to_other = cv2.distanceTransform((~others).astype(np.uint8), cv2.DIST_L2, 3)
                result |= rest & (to_own <= to_other) & (to_own < 6)
            else:
                result |= rest & (to_own < 6)
        if height is not None and self._present:
            result &= (self._own > 0.4) | self._may_join(small, height, hands)
        return result

    def _may_join(self, small: np.ndarray, height: np.ndarray, hands: list[tuple[float, float]]) -> np.ndarray:
        """Which new points may belong to the owner: at their distance and in their colours, or next to their hand."""
        known = self._colors[self._bins(small)] > 0.002
        if self._late:                               # the depth does not know yet that the hand is here
            result = known & (grow(self._others, 5.0, 1.0) <= 0)
        else:
            result = known & (height > self._level * (1.0 - opt["guard.behind"]))
        result |= height > self._level * 0.97
        result &= ~(self._others & ~known)
        for x, y in hands:                           # an object in the hand can have any colour
            result |= np.hypot(_X - x * MASK_W, _Y - y * MASK_H) < 0.16 * MASK_H
        return result

    @staticmethod
    def _parts_by_depth(active: np.ndarray, height: np.ndarray) -> np.ndarray:
        """Removes points where the depth jumps: there is always a gap between a person and somebody behind."""
        kernel = np.ones((3, 3), np.uint8)
        return active & (cv2.dilate(height, kernel) - cv2.erode(height, kernel) < 0.07)

    def _familiar(self, small: np.ndarray, active: np.ndarray, hands: list[tuple[float, float]]) -> np.ndarray:
        """Without depth: take new points next to the owner only if they already had this colour."""
        if not self._present or self._colors.sum() < 1e-3:
            return active
        before = self._own > 0.4
        share = self._colors[self._bins(small)]
        near_others = grow(self._others, 7.0, 1.0) > 0
        distance = cv2.distanceTransform((~before).astype(np.uint8), cv2.DIST_L2, 3)
        result = (before & (share > 0.0003)) | (~near_others & (
            ((distance < 3) & (share > 0.0003)) | ((distance < 22) & (share > 0.004))))
        for x, y in hands:                           # an object in the hand can have any colour
            result |= np.hypot(_X - x * MASK_W, _Y - y * MASK_H) < 0.16 * MASK_H
        return result

    @staticmethod
    def _bins(small: np.ndarray) -> np.ndarray:
        reduced = (small >> 4).astype(np.int32)
        return reduced[..., 0] * 256 + reduced[..., 1] * 16 + reduced[..., 2]

    def _remember_colors(self, small: np.ndarray, own: np.ndarray) -> None:
        counts = np.bincount(self._bins(small)[own], minlength=4096).astype(np.float32)
        counts = counts / max(counts.sum(), 1.0)
        cube = cv2.blur(counts.reshape(16, 16, 16).transpose(1, 2, 0), (3, 3)).transpose(2, 0, 1).ravel()
        self._colors = cube if self._colors.sum() < 1e-3 else self._colors * 0.95 + cube * 0.05

    def _beside(self, stranger: Face, height: np.ndarray | None, owners: list[Face]) -> bool:
        """A stranger next to the owner, not behind them."""
        if not self._touches(stranger):
            return False
        if height is not None:
            return self._face_level(stranger, height) > self._level * (1.0 - opt["guard.behind"])
        size = max((f.box[3] for f in owners), default=self._face_size or stranger.box[3])
        return stranger.box[3] > 0.7 * size          # a smaller face = farther away

    def _touches(self, stranger: Face) -> bool:
        x, y = stranger.center
        reach = stranger.box[3] * 1.6
        x0, x1 = int((x - reach) * MASK_W), int((x + reach) * MASK_W) + 1
        y0, y1 = int((y - reach) * MASK_H), int((y + reach) * MASK_H) + 1
        return float(self._own[max(y0, 0):max(y1, 0), max(x0, 0):max(x1, 0)].sum()) > 30

    def _significant(self, mask: np.ndarray, people: np.ndarray, faces: list[Face]) -> np.ndarray:
        """Keeps the areas that matter: no noise, no fringe of the owner and, if chosen, only people."""
        count, labels, stats, _centers = cv2.connectedComponentsWithStats(mask.astype(np.uint8), connectivity=8)
        if count < 2:
            return mask
        keep = stats[:, cv2.CC_STAT_AREA] >= max(opt["guard.min_size"] / 100.0 * mask.size, 6)
        if self._present:                            # a narrow strip right next to the owner is the owner moving
            width = 9 if self._late else 5
            core = cv2.erode(mask.astype(np.uint8), np.ones((width, width), np.uint8))
            beside = cv2.dilate((self._own > 0.4).astype(np.uint8), np.ones((5, 5), np.uint8)) > 0
            thin = np.bincount(labels.ravel(), weights=core.ravel(), minlength=count) < 1
            keep &= ~(thin & (np.bincount(labels.ravel(), weights=beside.ravel(), minlength=count) > 0))
        if opt["guard.hide"] == "people":
            share = np.bincount(labels.ravel(), weights=people.ravel(), minlength=count) / np.maximum(
                stats[:, cv2.CC_STAT_AREA], 1)
            keep &= share > 0.2
        for face in faces:
            column, row = int(face.center[0] * MASK_W), int(face.center[1] * MASK_H)
            if 0 <= row < MASK_H and 0 <= column < MASK_W:
                keep[labels[row, column]] = True
        keep[0] = False
        return keep[labels]


class LookAhead:
    """Delays the frames and covers the place of a stranger before they appear in it."""

    def __init__(self) -> None:
        self._queue: deque = deque()

    def clear(self) -> None:
        self._queue.clear()

    def push(self, item, hide: np.ndarray, frames: int):
        """Returns (frame, mask) delayed by frames, or None while the queue is filling."""
        self._queue.append((item, hide))
        while len(self._queue) > frames + 1:
            self._queue.popleft()
        if len(self._queue) <= frames:
            return None
        return self._queue[0][0], np.maximum.reduce([mask for _item, mask in self._queue])


class PlateLearner:
    """"Smart background": updates the captured room where there has been nobody for a long time."""

    EVERY = 1.0                  # s

    def __init__(self) -> None:
        self._still = np.zeros((MASK_H, MASK_W), np.float32)     # seconds a point has been still and without a person
        self._previous: np.ndarray | None = None
        self._last = 0.0

    def reset(self) -> None:
        self._still[:] = 0.0
        self._previous = None

    def update(self, image: np.ndarray, small: np.ndarray, person: np.ndarray, own: np.ndarray, plate: np.ndarray,
               difference: np.ndarray, gain: np.ndarray, now: float) -> np.ndarray | None:
        """Returns a new background, or None when there is nothing to change."""
        if now - self._last < self.EVERY:
            return None
        elapsed, self._last = min(now - self._last, 3.0), now
        current = cv2.GaussianBlur(small, (0, 0), 1.2).astype(np.float32)
        if self._previous is None:
            self._previous = current
            return None
        moved = np.abs(current - self._previous).max(axis=2) > 7
        self._previous = current
        near_person = grow((person > 0.15) | (own > 0.1), 0.07 * MASK_H, 1.0) > 0
        self._still = np.where(moved | near_person, 0.0, self._still + elapsed)

        settled = self._still > opt["guard.learn_after"]
        same = (difference < 14) & (self._still > 2.0)
        if not settled.any() and not same.any():
            return None
        weight = np.where(settled, 0.6, np.where(same, 0.06, 0.0)).astype(np.float32)
        if weight.sum() < 40:
            return None
        weight = cv2.GaussianBlur(weight, (0, 0), 2.0)
        height, width = plate.shape[:2]
        full = cv2.resize(weight, (width, height), interpolation=cv2.INTER_LINEAR)[..., None]
        fresh = image.astype(np.float32) / np.maximum(gain, 0.2)
        # Rounded, not cut: cutting darkened the room a little every second, except behind the person. After
        # vanishing the call saw their pale silhouette there.
        return np.clip(np.rint(plate + (fresh - plate) * full), 0, 255).astype(np.uint8)
