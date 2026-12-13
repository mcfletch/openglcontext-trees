"""A picture of a grown tree on its own, without the editor: the tree on grass under a sky, with a scale bar.

The tree is drawn by the offscreen engine context that bakes impostors (:func:`~openglcontext_trees.impostor.bake_card`),
so no window or display is needed, only a context the engine can make offscreen. The picture is the
tree from the side, ``elevation`` radians above the horizon, lit from above and from the viewer.
"""
from __future__ import annotations

import math

import numpy as np
from PIL import Image, ImageDraw, ImageFont

from openglcontext_trees.build import GrownTree
from openglcontext_trees.impostor import CARD_ELEVATION, bake_card

__all__ = ['tree_picture', 'SCALE_BARS']

#: The lengths, metres, a scale bar can be, shortest first; the longest that fits is drawn.
SCALE_BARS = (1.0, 2.0, 5.0, 10.0, 20.0)
_SKY_TOP = np.array([0.40, 0.57, 0.80])
_SKY_HORIZON = np.array([0.80, 0.88, 0.95])
_GRASS = np.array([0.36, 0.47, 0.25])
_MARGIN = 0.07


def _gradient(width: int, height: int, top: np.ndarray, bottom: np.ndarray) -> np.ndarray:
    fade = np.linspace(0.0, 1.0, height)[:, None, None]
    return np.broadcast_to(top * (1.0 - fade) + bottom * fade, (height, width, 3)).copy()


def _font(size: int) -> ImageFont.FreeTypeFont | ImageFont.ImageFont:
    try:
        return ImageFont.load_default(size=size)
    except TypeError:  # Pillow before 10.1 has one size
        return ImageFont.load_default()


def tree_picture(tree: GrownTree, size: int = 640, elevation: float = CARD_ELEVATION, supersample: int = 4,
                 scale_bar: bool = True) -> Image.Image:
    """``tree`` as a picture ``size`` pixels tall: the tree standing on grass under a sky.

    ``scale_bar`` draws a vertical bar of a round number of metres beside it, on the same scale as the tree.
    Raises :class:`~openglcontext_trees.impostor.ImpostorError` where no offscreen context can be made.
    """
    cutout, _aspect = bake_card(tree, size=int(size * (1.0 - 2.0 * _MARGIN)), supersample=supersample,
                                elevation=elevation)
    points = np.concatenate([tree.bark.positions, tree.foliage.positions]).astype(float)
    up = points[:, 1] * math.cos(elevation) - points[:, 2] * math.sin(elevation)
    metres_tall = float(up.max() - up.min())
    pixels_per_metre = cutout.shape[0] / max(metres_tall, 1e-6)
    margin = int(size * _MARGIN)
    ground = size - margin
    width = max(cutout.shape[1] + 2 * margin, int(size * 0.55))
    canvas = _gradient(width, size, _SKY_TOP, _SKY_HORIZON)
    horizon = ground - int(0.02 * size)
    canvas[horizon:] = _gradient(width, size - horizon, _GRASS * 1.15, _GRASS * 0.8)
    shadow = Image.new('L', (width, size), 0)
    reach = cutout.shape[1] * 0.42
    ImageDraw.Draw(shadow).ellipse((width / 2 - reach, ground - 0.03 * size, width / 2 + reach, ground + 0.03 * size),
                                   fill=90)
    canvas[horizon:] *= (1.0 - np.asarray(shadow, float)[horizon:, :, None] / 255.0 * 0.6)
    left = (width - cutout.shape[1]) // 2
    top = ground - cutout.shape[0]
    alpha = cutout[..., 3:4].astype(float) / 255.0
    window = canvas[top:top + cutout.shape[0], left:left + cutout.shape[1]]
    window[:] = window * (1.0 - alpha) + cutout[..., :3].astype(float) / 255.0 * alpha
    picture = Image.fromarray(np.clip(canvas * 255.0, 0, 255).astype(np.uint8))
    if scale_bar:
        fits = [length for length in SCALE_BARS if length * pixels_per_metre <= 0.5 * cutout.shape[0]]
        length = fits[-1] if fits else SCALE_BARS[0]
        draw = ImageDraw.Draw(picture)
        x = int(margin * 0.55)
        bottom = ground
        high = bottom - int(length * pixels_per_metre)
        draw.line((x, high, x, bottom), fill=(255, 255, 255), width=3)
        for y in (high, bottom):
            draw.line((x - 6, y, x + 6, y), fill=(255, 255, 255), width=3)
        draw.text((x + 10, (high + bottom) // 2), '%g m' % length, fill=(255, 255, 255), font=_font(max(12, size // 40)),
                  anchor='lm')
    return picture
