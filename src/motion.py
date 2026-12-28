"""Character movement between two drawn poses of the same shot.

A second pose (a blink, a head turn, a small hand movement) is drawn from the first picture, and optical
flow carries the pixels from one to the other, so the figure itself moves rather than only the camera.
"""
from __future__ import annotations

import cv2
import numpy as np
from PIL import Image

HOLD_A, CHANGE, HOLD_B = 0.6, 0.3, 0.7  # seconds; a quick change hides any blending
TOO_DIFFERENT = 28  # average grey difference above which the second picture was recomposed


def alike(first: Image.Image, second: Image.Image) -> bool:
    a, b = (np.asarray(i.convert("L").resize((96, 170)), np.float32) for i in (first, second))
    return float(np.abs(a - b).mean()) <= TOO_DIFFERENT


def weight(t: float) -> float:
    """How far into the second pose we are: hold, move, hold, move back, repeat."""
    t %= HOLD_A + CHANGE + HOLD_B + CHANGE
    if t < HOLD_A:
        return 0.0
    if t < HOLD_A + CHANGE:
        p = (t - HOLD_A) / CHANGE
    elif t < HOLD_A + CHANGE + HOLD_B:
        return 1.0
    else:
        p = 1 - (t - HOLD_A - CHANGE - HOLD_B) / CHANGE
    return p * p * (3 - 2 * p)


class Poses:
    def __init__(self, first: Image.Image, second: Image.Image):
        self.first, self.second = first, second
        self.a, self.b = np.asarray(first), np.asarray(second.resize(first.size))
        height, width = self.a.shape[:2]
        small = (width // 2, height // 2)
        grey = [cv2.resize(cv2.cvtColor(i, cv2.COLOR_RGB2GRAY), small) for i in (self.a, self.b)]
        search = cv2.DISOpticalFlow_create(cv2.DISOPTICAL_FLOW_PRESET_MEDIUM)
        self.forward, self.backward = (
            cv2.resize(search.calc(x, y, None), (width, height)) * 2 for x, y in (grey, grey[::-1]))
        y, x = np.mgrid[0:height, 0:width].astype(np.float32)
        self.x, self.y = x, y

    def _warp(self, picture: np.ndarray, flow: np.ndarray, amount: float) -> np.ndarray:
        return cv2.remap(picture, self.x - flow[..., 0] * amount, self.y - flow[..., 1] * amount,
                         cv2.INTER_LINEAR, borderMode=cv2.BORDER_REPLICATE)

    def at(self, w: float) -> Image.Image:
        if w <= 0:
            return self.first
        if w >= 1:
            return Image.fromarray(self.b)
        return Image.fromarray(cv2.addWeighted(self._warp(self.a, self.forward, w), 1 - w,
                                               self._warp(self.b, self.backward, 1 - w), w, 0))
