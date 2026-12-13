"""Bark maps made in code.

The maps are :class:`OpenGLContext.scenegraph.surfaces.Maps` that repeat
seamlessly both ways, so one tile covers any length of branch: furrows run
along the branch (the texture's v direction), wander as they go, and are
broken by a fine grain.
"""
from __future__ import annotations

import numpy as np
from OpenGLContext.scenegraph.surfaces import Maps, fbm

__all__ = ['bark_maps']

_FURROW_DARK = np.array([0.025, 0.017, 0.012])
_BARK_BROWN = np.array([0.20, 0.12, 0.07])
_BARK_PALE = np.array([0.72, 0.70, 0.66])


def bark_maps(tone: float = 0.25, size: int = 256, seed: int = 0) -> Maps:
    """Bark from dark furrowed brown (``tone`` 0) to pale grey-white (1).

    A pale bark is marked with dark horizontal lenticels, as a birch's is.
    """
    across = (np.arange(size) + 0.5) / size
    wander = fbm(size, 4, seed, octaves=3)
    grain = fbm(size, 24, seed + 1, octaves=2)
    ridges = 7
    furrow = np.abs(np.sin(np.pi * (across[None, :] * ridges + 1.6 * wander))) ** 0.55
    height = np.clip(0.75 * furrow + 0.25 * grain, 0.0, 1.0)
    surface = _BARK_BROWN * (1.0 - tone) + _BARK_PALE * tone
    base = _FURROW_DARK + (surface - _FURROW_DARK) * (0.35 + 0.65 * height)[..., None]
    if tone > 0.6:
        marks = fbm(size, 10, seed + 2, octaves=2)
        streak = np.clip((marks - 0.58) * 6.0, 0.0, 1.0) * (tone - 0.6) / 0.4
        base = base * (1.0 - 0.75 * streak[..., None])
    roughness = np.clip(0.78 + 0.2 * (1.0 - height), 0.0, 1.0)
    return Maps(np.clip(base, 0.0, 1.0), roughness, np.zeros((size, size)), height)
