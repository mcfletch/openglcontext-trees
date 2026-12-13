"""Foliage: leaf pictures drawn in code, and the cards that carry them.

A tree's leaves are not modelled one by one. Each *card* is a quad bearing a
picture of a leaf, or of a spray of needles, cut out by its alpha channel, and
cards are put on the thin twigs of the crown. :func:`leaf_atlas` draws
:data:`VARIANTS` variants of one kind side by side in a single image;
:func:`leaf_cards` makes the quads.

A picture is grey: its colour is a card's vertex colour, so the colour of the
leaves, the turn of the season and the colour they fall in change no texture. A
card is one of a fixed set for a tree, and the time of year (:mod:`openglcontext_trees.seasons`)
takes cards away, shrinks them in spring and tints them, leaf by leaf.

The normals of a card are blended toward those of an ellipsoid round the crown
(``normal_blend``), so the foliage shades as one rounded volume instead of a
heap of flat cards each lit on its own. Both faces of a card are drawn from the
same vertices, wound oppositely, because the engine's PBR shader turns the
normal of a back face over and that would undo the blend.
"""
from __future__ import annotations

import functools
import math
from collections.abc import Callable

import numpy as np
from PIL import Image, ImageChops, ImageDraw

from openglcontext_trees.allocation import subtree_sums
from openglcontext_trees.exposure import clump_pattern, sky_exposure
from openglcontext_trees.mesh import MeshArrays
from openglcontext_trees.parameters import TreeParameters
from openglcontext_trees.seasons import FoliageState
from openglcontext_trees.skeleton import Skeleton

__all__ = ['VARIANTS', 'LEAF_ASPECT', 'FULL_LEAF', 'SPRAYED', 'card_aspect', 'card_fill',
           'spray_leaf_share', 'leaf_atlas', 'leaf_cards', 'tone_colour',
           'tone_colours', 'bluish']

#: Variants of a leaf drawn side by side in an atlas.
VARIANTS = 4
#: Pictures are drawn this many times larger and reduced, which smooths the edge of the cut-out.
SUPERSAMPLE = 4
#: How far a card leans from the branch it grows from, degrees.
CARD_TILT = 50.0

#: Colours ``tone`` runs through: conifer green, leaf green, yellow-green, gold, orange, red.
_TONES = np.array([
    (0.07, 0.22, 0.08), (0.22, 0.50, 0.12), (0.50, 0.62, 0.14), (0.92, 0.70, 0.12),
    (0.95, 0.42, 0.08), (0.82, 0.18, 0.06)])

Colour = tuple[float, float, float]
#: Draws the veins of a leaf on a layer of its own; the layer is cut to the leaf's outline afterwards.
Veins = Callable[[ImageDraw.ImageDraw], None]
#: Draws a leaf on a tile, and returns what draws its veins, if it has any.
Painter = Callable[[ImageDraw.ImageDraw, int, np.random.Generator, Colour], Veins | None]


def tone_colour(tone: float) -> Colour:
    """The linear-ish RGB (0 to 1) of a leaf of the given tone."""
    position = float(np.clip(tone, 0.0, 1.0)) * (len(_TONES) - 1)
    low = min(int(position), len(_TONES) - 2)
    mix = position - low
    colour = _TONES[low] * (1.0 - mix) + _TONES[low + 1] * mix
    return (float(colour[0]), float(colour[1]), float(colour[2]))


def tone_colours(tones: np.ndarray) -> np.ndarray:
    """The RGB (N, 3) of each tone in ``tones``, as the linear colours a vertex colour multiplies by.

    The tones are colours as they are seen, so they are brought into linear light, less steeply than
    a display's curve (:data:`LINEAR_POWER`) because leaves are lit from behind as well as in front and
    glow more than a matte surface of the same colour.
    """
    positions = np.clip(np.asarray(tones, float), 0.0, 1.0) * (len(_TONES) - 1)
    steps = np.arange(len(_TONES))
    seen = np.stack([np.interp(positions, steps, _TONES[:, channel]) for channel in range(3)], axis=-1)
    return np.asarray(seen ** LINEAR_POWER)


def bluish(rgb: np.ndarray, amount: float) -> np.ndarray:
    """``rgb`` (N, 3) shifted toward a blue-green by ``amount`` (0 to 1), at the brightness it had.

    A glaucous conifer needle carries a waxy bloom that turns its green blue-grey.
    """
    if amount <= 0.0:
        return rgb
    mean = rgb.mean(axis=1, keepdims=True)
    cast = mean * np.array([0.7, 1.0, 1.25])
    shifted = (1.0 - amount) * rgb + amount * cast
    return np.asarray(np.clip(shifted * (mean / np.maximum(shifted.mean(axis=1, keepdims=True), 1e-9)), 0.0, 1.0))


#: The colour a picture is drawn in, which a card's vertex colour then gives its own.
NEUTRAL: Colour = (1.0, 1.0, 1.0)
#: How far the crown's rounded normals are lifted toward up before they are blended in. A leaf is
#: translucent, so the underside of a crown is lit through its leaves and is not as dark as a
#: surface that faces down.
NORMAL_LIFT = 0.8
#: The power a tone is raised to for a vertex colour. 2.2 is the display's curve.
LINEAR_POWER = 1.7
#: The tone a sick tree's leaves yellow toward.
CHLOROTIC_TONE = 0.52
#: Leaves of a card are tinted toward this tone as they open in spring.
SPRING_TONE = 0.42
#: How much later than the first one the last leaf of a tree turns, as a share of the turning.
STAGGER = 0.6

#: A tree with all its leaves, full size and in their summer colour.
FULL_LEAF = FoliageState(cover=1.0, size=1.0, spring=0.0, autumn=0.0)


def _rgb(colour: Colour, scale: float = 1.0) -> tuple[int, int, int]:
    return tuple(int(np.clip(c * scale, 0.0, 1.0) * 255) for c in colour)  # type: ignore[return-value]


def _line(draw: ImageDraw.ImageDraw, points: list[tuple[float, float]], width: float,
          colour: tuple[int, int, int]) -> None:
    draw.line(points, fill=colour + (255,), width=max(1, int(width)), joint='curve')


def _blade(centre: tuple[float, float], angle: float, length: float, width: float,
           count: int = 10) -> list[tuple[float, float]]:
    """A pointed leaf shape of ``length`` from ``centre`` along ``angle`` (radians, 0 is up)."""
    along = np.linspace(0.0, 1.0, count)
    half = width * np.sin(math.pi * along ** 0.8) ** 0.9
    sine, cosine = math.sin(angle), math.cos(angle)
    right = [(centre[0] + sine * length * t + cosine * h, centre[1] - cosine * length * t + sine * h)
             for t, h in zip(along.tolist(), half.tolist(), strict=True)]
    left = [(centre[0] + sine * length * t - cosine * h, centre[1] - cosine * length * t - sine * h)
            for t, h in zip(along[::-1].tolist(), half[::-1].tolist(), strict=True)]
    return right + left


def _veined(draw: ImageDraw.ImageDraw, size: int, colour: Colour, top: float, bottom: float,
            spread: float) -> None:
    """A midrib and the veins off it, darker than the blade."""
    dark = _rgb(colour, 0.6)
    middle = size / 2
    _line(draw, [(middle, bottom * size), (middle, top * size)], size * 0.012, dark)
    for t in np.linspace(0.2, 0.8, 5):
        y = (bottom + (top - bottom) * t) * size
        reach = spread * size * math.sin(math.pi * t)
        for side in (-1, 1):
            _line(draw, [(middle, y), (middle + side * reach, y - reach * 0.7)], size * 0.007, dark)


def _broadleaf(draw: ImageDraw.ImageDraw, size: int, rng: np.random.Generator, colour: Colour) -> Veins:
    width = rng.uniform(0.26, 0.36)
    shade = rng.uniform(0.85, 1.1)
    draw.polygon(_blade((size / 2, size * 0.96), 0.0, size * 0.92, size * width, 24),
                 fill=_rgb(colour, shade) + (255,))
    return lambda veins: _veined(veins, size, colour, 0.06, 0.96, width * 0.9)


def _heart(draw: ImageDraw.ImageDraw, size: int, rng: np.random.Generator, colour: Colour) -> Veins:
    width = rng.uniform(0.40, 0.46)
    along = np.linspace(0.0, 1.0, 30)
    half = width * np.sin(math.pi * along ** 0.55) ** 0.8 * (1.0 - 0.25 * along)
    top, bottom = size * 0.05, size * 0.94
    right = [(size / 2 + h * size, bottom - (bottom - top) * t)
             for t, h in zip(along.tolist(), half.tolist(), strict=True)]
    left = [(size / 2 - h * size, bottom - (bottom - top) * t)
            for t, h in zip(along[::-1].tolist(), half[::-1].tolist(), strict=True)]
    notch = [(size / 2, bottom - size * 0.07)]
    draw.polygon(notch + right + left, fill=_rgb(colour, rng.uniform(0.85, 1.1)) + (255,))
    return lambda veins: _veined(veins, size, colour, 0.08, 0.9, width * 0.9)


def _palmate(draw: ImageDraw.ImageDraw, size: int, rng: np.random.Generator, colour: Colour, *,
             lobes: int, spread: float, sinus: float, sharp: float, reach: float,
             serrate: float = 0.0) -> Veins:
    """A leaf of ``lobes`` (odd) lobes fanned over ``spread`` degrees each side of the middle.

    ``sinus`` is the radius of the notch between lobes as a share of that at a tip, ``sharp``
    how pointed the lobes are, ``reach`` the radius of the leaf as a share of the picture and
    ``serrate`` the depth of the teeth along its edge.
    """
    centre = (size / 2, size * 0.62)
    radius_of_leaf = size * reach * rng.uniform(0.92, 1.05)
    angles = np.radians(np.linspace(-spread, spread, 220))
    spacing = 2.0 * math.radians(spread) / (lobes - 1)
    lobe = np.abs(np.cos(math.pi * angles / spacing)) ** sharp
    teeth = 1.0 + serrate * np.sign(np.sin(angles * 34.0))
    radius = radius_of_leaf * (sinus + (1.0 - sinus) * lobe) * teeth
    points = [(centre[0] + r * math.sin(a), centre[1] - r * math.cos(a))
              for r, a in zip(radius.tolist(), angles.tolist(), strict=True)]
    draw.polygon([centre] + points, fill=_rgb(colour, rng.uniform(0.85, 1.1)) + (255,))
    dark = _rgb(colour, 0.6)
    _line(draw, [centre, (size / 2, size * 0.96)], size * 0.014, dark)
    tips = [(centre[0] + radius_of_leaf * 0.85 * math.sin(a), centre[1] - radius_of_leaf * 0.85 * math.cos(a))
            for a in np.arange(-(lobes - 1) / 2, (lobes - 1) / 2 + 1) * spacing]

    def veins(layer: ImageDraw.ImageDraw) -> None:
        for tip in tips:
            _line(layer, [centre, tip], size * 0.008, dark)

    return veins


def _maple(draw: ImageDraw.ImageDraw, size: int, rng: np.random.Generator, colour: Colour) -> Veins:
    """Five broad lobes: sugar and Norway maple."""
    return _palmate(draw, size, rng, colour, lobes=5, spread=84.0, sinus=0.50, sharp=0.9, reach=0.44)


def _maple_red(draw: ImageDraw.ImageDraw, size: int, rng: np.random.Generator, colour: Colour) -> Veins:
    """Three pointed lobes with toothed edges: red maple."""
    return _palmate(draw, size, rng, colour, lobes=3, spread=62.0, sinus=0.42, sharp=0.8, reach=0.46,
                    serrate=0.06)


def _maple_silver(draw: ImageDraw.ImageDraw, size: int, rng: np.random.Generator, colour: Colour) -> Veins:
    """Five narrow lobes cut deep toward the stalk: silver maple."""
    return _palmate(draw, size, rng, colour, lobes=5, spread=88.0, sinus=0.20, sharp=1.8, reach=0.47,
                    serrate=0.04)


def _maple_japanese(draw: ImageDraw.ImageDraw, size: int, rng: np.random.Generator,
                    colour: Colour) -> Veins:
    """Seven slender lobes: Japanese maple."""
    return _palmate(draw, size, rng, colour, lobes=7, spread=96.0, sinus=0.16, sharp=2.2, reach=0.40,
                    serrate=0.03)


def _oak(draw: ImageDraw.ImageDraw, size: int, rng: np.random.Generator, colour: Colour) -> Veins:
    along = np.linspace(0.0, 1.0, 60)
    lobes = rng.integers(3, 5)
    half = 0.24 * np.sin(math.pi * along ** 0.75) * (1.0 + 0.42 * np.sin(2 * math.pi * lobes * along + 1.0))
    top, bottom = size * 0.05, size * 0.96
    right = [(size / 2 + h * size, bottom - (bottom - top) * t) for t, h in zip(along, half, strict=True)]
    left = [(size / 2 - h * size, bottom - (bottom - top) * t)
            for t, h in zip(along[::-1], half[::-1], strict=True)]
    draw.polygon(right + left, fill=_rgb(colour, rng.uniform(0.85, 1.1)) + (255,))
    return lambda veins: _veined(veins, size, colour, 0.08, 0.95, 0.2)


def _compound(draw: ImageDraw.ImageDraw, size: int, rng: np.random.Generator, colour: Colour) -> None:
    stem = _rgb(colour, 0.55)
    _line(draw, [(size / 2, size * 0.97), (size / 2, size * 0.04)], size * 0.008, stem)
    pairs = int(rng.integers(7, 10))
    for pair in range(pairs):
        t = 0.1 + 0.8 * pair / (pairs - 1)
        y = size * (0.96 - 0.9 * t)
        reach = size * 0.46 * math.sin(math.pi * (0.15 + 0.7 * t))
        for side in (-1, 1):
            tip = (size / 2 + side * reach, y - reach * 0.35)
            _line(draw, [(size / 2, y), tip], size * 0.006, stem)
            for step in np.linspace(0.2, 1.0, 6):
                base = (size / 2 + side * reach * step, y - reach * 0.35 * step)
                draw.polygon(_blade(base, side * math.radians(80.0), size * 0.13, size * 0.05, 8),
                             fill=_rgb(colour, rng.uniform(0.85, 1.1)) + (255,))


def _needle_pine(draw: ImageDraw.ImageDraw, size: int, rng: np.random.Generator, colour: Colour) -> None:
    for _ in range(int(rng.integers(52, 64))):
        angle = math.radians(rng.uniform(-44.0, 44.0))
        reach = size * rng.uniform(0.6, 0.9)
        bend = rng.uniform(-0.05, 0.05) * size
        start = (size / 2 + rng.uniform(-0.03, 0.03) * size, size * 0.97)
        middle = (start[0] + math.sin(angle) * reach * 0.5 + bend, start[1] - math.cos(angle) * reach * 0.5)
        end = (start[0] + math.sin(angle) * reach + bend * 2, start[1] - math.cos(angle) * reach)
        _line(draw, [start, middle, end], size * 0.022, _rgb(colour, rng.uniform(0.7, 1.15)))


def _needle_spruce(draw: ImageDraw.ImageDraw, size: int, rng: np.random.Generator, colour: Colour) -> None:
    """A twig set all round with short needles, swept toward its tip."""
    tip = (size / 2 + rng.uniform(-0.03, 0.03) * size, size * 0.04)
    _line(draw, [(size / 2, size * 0.97), tip], size * 0.014, _rgb((0.45, 0.4, 0.35)))
    for _ in range(190):
        t = rng.uniform(0.03, 0.95)
        base = (size / 2 + (tip[0] - size / 2) * t, size * (0.97 - 0.93 * t))
        side = rng.choice((-1.0, 1.0))
        angle = side * math.radians(rng.uniform(25.0, 80.0))
        length = size * rng.uniform(0.09, 0.22) * (1.2 - 0.55 * t)
        end = (base[0] + math.sin(angle) * length, base[1] - math.cos(angle) * length)
        _line(draw, [base, end], size * 0.013, _rgb(colour, rng.uniform(0.7, 1.15)))


def _needle_flat(draw: ImageDraw.ImageDraw, size: int, rng: np.random.Generator, colour: Colour) -> None:
    """A flat frond: a stem set in two ranks with fine needles that grow shorter toward the tip."""
    _line(draw, [(size / 2, size * 0.97), (size / 2, size * 0.04)], size * 0.012, _rgb((0.45, 0.4, 0.35)))
    for index in range(46):
        t = index / 46
        y = size * (0.94 - 0.86 * t)
        length = size * (0.36 - 0.2 * t) * rng.uniform(0.85, 1.15)
        for side in (-1, 1):
            angle = side * math.radians(rng.uniform(32.0, 68.0))
            end = (size / 2 + math.sin(angle) * length, y - math.cos(angle) * length * 0.8)
            _line(draw, [(size / 2, y), end], size * 0.016, _rgb(colour, rng.uniform(0.7, 1.15)))


def _scale(draw: ImageDraw.ImageDraw, size: int, rng: np.random.Generator, colour: Colour) -> None:
    along = np.linspace(0.0, 1.0, 36)
    half = 0.13 * np.sin(math.pi * along ** 0.7) * (1.0 + 0.3 * (np.arange(36) % 2 - 0.5))
    top, bottom = size * 0.04, size * 0.97
    right = [(size / 2 + h * size, bottom - (bottom - top) * t) for t, h in zip(along, half, strict=True)]
    left = [(size / 2 - h * size, bottom - (bottom - top) * t)
            for t, h in zip(along[::-1], half[::-1], strict=True)]
    draw.polygon(right + left, fill=_rgb(colour, rng.uniform(0.85, 1.1)) + (255,))
    for index in range(1, 12):
        y = bottom - (bottom - top) * index / 12
        reach = size * 0.11 * math.sin(math.pi * (index / 12) ** 0.7)
        _line(draw, [(size / 2 - reach, y), (size / 2, y - size * 0.03), (size / 2 + reach, y)],
              size * 0.008, _rgb(colour, 0.65))
    _line(draw, [(size / 2, bottom), (size / 2, top)], size * 0.012, _rgb(colour, 0.6))


_PAINTERS: dict[str, Painter] = {
    'broadleaf': _broadleaf, 'heart': _heart, 'maple': _maple, 'maple_red': _maple_red,
    'maple_silver': _maple_silver, 'maple_japanese': _maple_japanese, 'oak': _oak, 'compound': _compound,
    'needle_pine': _needle_pine, 'needle_spruce': _needle_spruce, 'needle_flat': _needle_flat,
    'scale': _scale,
}

#: Width over height of a card, so a picture is not stretched on it.
LEAF_ASPECT: dict[str, float] = {
    'broadleaf': 0.7, 'heart': 0.9, 'maple': 1.0, 'maple_red': 0.9, 'maple_silver': 1.0,
    'maple_japanese': 1.0, 'oak': 0.6, 'compound': 0.9,
    'needle_pine': 1.1, 'needle_spruce': 0.8, 'needle_flat': 1.0, 'scale': 0.5,
}


def _with_veins(leaf: Image.Image, veins: Veins) -> Image.Image:
    """``leaf`` with its veins drawn over it and cut to its outline, so none runs off the blade."""
    layer = Image.new('RGBA', leaf.size, (0, 0, 0, 0))
    veins(ImageDraw.Draw(layer))
    alpha = ImageChops.darker(layer.getchannel('A'), leaf.getchannel('A'))
    layer.putalpha(alpha)
    return Image.alpha_composite(leaf, layer)


def spray_leaf_share(count: int) -> float:
    """The length of one leaf in a spray of ``count`` as a share of the card: a twig with more leaves has smaller ones."""
    return min(0.5, 1.2 / math.sqrt(max(count, 1)))


#: The kinds of leaf a spray is made of: a single leaf, as opposed to needles or fronds that are already a spray.
SPRAYED = ('broadleaf', 'heart', 'maple', 'maple_red', 'maple_silver', 'maple_japanese', 'oak')


def card_aspect(kind: str, spray: int = 1) -> float:
    """Width over height of a card: that of its leaf, or 1 for a twig of leaves, whose picture is square."""
    return 1.0 if spray > 1 and kind in SPRAYED else LEAF_ASPECT[kind]


@functools.lru_cache(maxsize=64)
def card_fill(kind: str, spray: int = 1) -> float:
    """The share of a card's picture that is leaf, 0 to 1."""
    return float((np.asarray(leaf_atlas(kind, 48, seed=0, spray=spray))[..., 3] > 127).mean())


def _sprayed(kind: str, count: int, size: int, rng: np.random.Generator) -> Image.Image:
    """A twig bearing ``count`` leaves of ``kind``, in pairs along it, filling a ``size`` square."""
    paint = _PAINTERS[kind]
    tile = Image.new('RGBA', (size, size), _rgb(NEUTRAL) + (0,))
    draw = ImageDraw.Draw(tile)
    stem = _rgb((0.45, 0.45, 0.45))
    bend = rng.uniform(-0.04, 0.04) * size
    _line(draw, [(size / 2, size * 0.98), (size / 2 + bend, size * 0.5), (size / 2 + 2 * bend, size * 0.06)],
          size * 0.016, stem)
    steps = max(1, (count + 1) // 2)
    share = spray_leaf_share(count) / 0.5
    placed = 0
    for step in reversed(range(steps)):
        t = (step + 0.5) / steps
        for side in (-1, 1):
            if placed >= count:
                break
            placed += 1
            leaf_size = int(size * (0.50 - 0.18 * t) * share * rng.uniform(0.9, 1.1))
            leaf = Image.new('RGBA', (leaf_size, leaf_size), _rgb(NEUTRAL) + (0,))
            veins = paint(ImageDraw.Draw(leaf), leaf_size, rng, NEUTRAL)
            if veins is not None:
                leaf = _with_veins(leaf, veins)
            # the leaf's base sits at the centre of a canvas twice its size, and is turned about it
            canvas = Image.new('RGBA', (2 * leaf_size, 2 * leaf_size), _rgb(NEUTRAL) + (0,))
            canvas.paste(leaf, (leaf_size // 2, int(leaf_size * 0.04)))
            angle = side * rng.uniform(32.0, 70.0) * (1.0 - 0.35 * t)
            canvas = canvas.rotate(-angle, resample=Image.Resampling.BICUBIC)
            x = size / 2 + bend * 2 * (1.0 - t) + side * size * 0.015
            y = size * (0.92 - 0.82 * t)
            tile.alpha_composite(canvas, dest=(int(x - leaf_size), int(y - leaf_size)),
                                 source=(0, 0))
    return tile


def leaf_atlas(kind: str, size: int = 256, seed: int = 0, spray: int = 1) -> Image.Image:
    """``VARIANTS`` pictures of ``kind`` side by side, each ``size`` pixels square, RGBA, in grey.

    The base of a leaf is at the bottom of its picture and the tip at the top.
    With ``spray`` above 1 a broad leaf is drawn as a twig bearing that many, which
    stands for a clump of foliage; needles and fronds are a spray already.
    """
    paint = _PAINTERS[kind]
    colour = NEUTRAL
    rng = np.random.default_rng(seed)
    big = size * SUPERSAMPLE
    # Transparent pixels hold the leaf colour, so reducing the picture does not
    # darken its edge with the colour of nothing.
    canvas = Image.new('RGBA', (big * VARIANTS, big), _rgb(colour) + (0,))
    for variant in range(VARIANTS):
        if spray > 1 and kind in SPRAYED:
            tile = _sprayed(kind, spray, big, rng)
        else:
            tile = Image.new('RGBA', (big, big), _rgb(colour) + (0,))
            veins = paint(ImageDraw.Draw(tile), big, rng, colour)
            if veins is not None:
                tile = _with_veins(tile, veins)
        canvas.paste(tile, (variant * big, 0))
    return canvas.resize((size * VARIANTS, size), Image.Resampling.LANCZOS)


def _unit(vectors: np.ndarray) -> np.ndarray:
    return np.asarray(vectors / np.maximum(np.linalg.norm(vectors, axis=-1, keepdims=True), 1e-9))


#: How far, metres, a twig looks through the leaves round it for the sky.
SKY_REACH = 6.0
#: The side of the cubes the leaf area is gathered in, metres.
SKY_CELL = 0.6


def _lit(ends: np.ndarray, parameters: TreeParameters) -> np.ndarray:
    """The share of its leaves each twig at ``ends`` keeps, 0 to 1: none where the sky is hidden, all where
    it shows through at least 1.5 times ``foliage_light``."""
    area = parameters.leaves_per_node * parameters.leaf_size ** 2 * card_fill(parameters.leaf_type, parameters.leaf_spray)
    exposure = sky_exposure(ends, area, reach=SKY_REACH, cell=SKY_CELL)
    low = 0.5 * parameters.foliage_light
    fraction = np.clip((exposure - low) / (parameters.foliage_light), 0.0, 1.0)
    return np.asarray(fraction * fraction * (3.0 - 2.0 * fraction))


#: The number of twigs carrying leaves at which ``branch_support`` is the number of twigs a branch must lead to.
SUPPORT_CROWN = 3000
#: A branch at or beyond this share of the way out to the crown's edge (ellipsoid, from its middle) needs one twig
#: carrying leaves; one at or inside :data:`SUPPORT_CORE` needs the full count, and between the count rises smoothly.
SUPPORT_EDGE = 0.95
SUPPORT_CORE = 0.55
#: The power of the crown's size the number of twigs a branch must lead to grows by: a crown twice as large asks twice as many.
SUPPORT_GROWTH = 1.0
#: A twig carries leaves where the share of them it keeps is above this, and none below it, so that every leaf
#: has a branch drawn to it.
LEAF_SHARE_MIN = 0.6


def twig_shares(skeleton: Skeleton, radii: np.ndarray, parameters: TreeParameters,
                seed: int = 0) -> tuple[np.ndarray, np.ndarray | None]:
    """The twigs, live metamers no thicker than ``foliage_reach`` tip radii, and the share of its leaves each keeps.

    The share is ``None`` where every twig keeps them all (no ``foliage_light`` and no ``clump_size``).
    """
    twigs = np.flatnonzero(skeleton['alive'] & (radii <= parameters.foliage_reach * parameters.tip_radius))
    if not twigs.size:
        return twigs, None
    shown = _shown(skeleton['end'][twigs].astype(float), parameters, seed)
    return twigs, None if shown is None else np.where(shown > LEAF_SHARE_MIN, shown, 0.0)


def leaf_bearing(skeleton: Skeleton, shares: tuple[np.ndarray, np.ndarray | None], support: int = 1) -> np.ndarray:
    """The live metamers with a twig that carries leaves somewhere on or beyond them, as a mask.

    A branch none of whose twigs carries leaves leads nowhere: it is the wood a crown sheds. The
    answer is the same in every season, from the leaves at their fullest. A branch is one only where
    at least ``support`` twigs, for a crown of :data:`SUPPORT_CROWN` twigs carrying leaves and more or fewer in
    proportion to the count (to :data:`SUPPORT_GROWTH`) for a larger or smaller one, that carry leaves are on or
    beyond it; in the outer shell of the crown (:data:`SUPPORT_EDGE`) one is enough, so the branches in the middle
    drop out first and those at the edge stay dense. A tree on which no
    twig carries leaves keeps all its wood.
    """
    twigs, shown = shares
    carrying = np.zeros(skeleton.n)
    carrying[twigs] = 1.0 if shown is None else (shown > LEAF_SHARE_MIN)
    if not carrying.any():
        return np.asarray(skeleton['alive']).copy()
    core = max(1.0, round(support * (float(carrying.sum()) / SUPPORT_CROWN) ** SUPPORT_GROWTH))
    needed = np.ones(skeleton.n)
    if core > 1.0:
        at = skeleton['end'][twigs[carrying[twigs] > 0.0]].astype(float)
        middle = (at.max(axis=0) + at.min(axis=0)) / 2.0
        half = np.maximum((at.max(axis=0) - at.min(axis=0)) / 2.0, 1e-6)
        inward = np.clip((SUPPORT_EDGE - np.linalg.norm((skeleton['end'].astype(float) - middle) / half, axis=1))
                         / (SUPPORT_EDGE - SUPPORT_CORE), 0.0, 1.0)
        needed = 1.0 + (core - 1.0) * inward * inward * (3.0 - 2.0 * inward)
    passing = (subtree_sums(skeleton['parent'], carrying) >= needed) & skeleton['alive']
    # a branch is drawn with the whole path from the trunk to it, so every drawn metamer has a drawn parent
    return np.asarray((subtree_sums(skeleton['parent'], passing.astype(float)) > 0.0) & skeleton['alive'])


def _shown(ends: np.ndarray, parameters: TreeParameters, seed: int) -> np.ndarray | None:
    """The share of its leaves each twig at ``ends`` carries, from the light and the pads; ``None`` for all of them.

    With pads, the light says where a pad may stand (twigs open to the sky) and the pads say which twigs
    carry leaves; without, the light alone sets the share. A pad is ``clump_size`` across on a crown as
    wide as the crown limit allows and smaller in proportion on a younger, narrower one.
    """
    lit = _lit(ends, parameters) if parameters.foliage_light > 0.0 else None
    if parameters.clump_size <= 0.0:
        return lit
    eligible = None if lit is None else lit >= 0.5
    width = float(max(np.ptp(ends[:, 0]), np.ptp(ends[:, 2])))
    size = parameters.clump_size * min(max(width / (2.0 * parameters.crown_limit), 0.3), 1.0)
    return clump_pattern(ends, size, parameters.clump_gaps, seed, eligible)


def leaf_cards(skeleton: Skeleton, radii: np.ndarray, parameters: TreeParameters, seed: int = 0,
               state: FoliageState = FULL_LEAF,
               shares: tuple[np.ndarray, np.ndarray | None] | None = None) -> MeshArrays:
    """Cards on the thin live twigs: ``leaves_per_node`` on each, fanned round it.

    A twig is a live metamer no thicker than ``foliage_reach`` tip radii. A card
    leans :data:`CARD_TILT` degrees from the twig, grows to ``leaf_size`` from
    its end, and is as wide as the picture of the leaf asks. ``state`` is what
    the time of year has done to the leaves: a card is kept if its own draw is
    below the cover, is as large as ``state.size``, and is coloured by its tone,
    how far it has turned and how newly it has opened.

    Every card is placed and drawn for from the same random numbers whatever the
    state, so the leaves that are left as the cover falls are always the same ones.
    ``shares`` is the result of :func:`twig_shares` where the caller has it already.
    """
    twigs, shown = shares if shares is not None else twig_shares(skeleton, radii, parameters, seed)
    per_node = parameters.leaves_per_node
    if not twigs.size or per_node == 0 or state.cover <= 0.0:
        return MeshArrays()
    rng = np.random.default_rng(seed)
    node = np.repeat(twigs, per_node)
    slot = np.tile(np.arange(per_node), len(twigs))
    count = len(node)
    heading = skeleton['direction'][node].astype(float)
    across = skeleton['frame'][node].astype(float)
    around = np.cross(heading, across)
    roll = 2.0 * math.pi * slot / per_node + rng.uniform(-0.5, 0.5, count)
    radial = np.cos(roll)[:, None] * across + np.sin(roll)[:, None] * around
    tilt = np.radians(CARD_TILT) * rng.uniform(0.7, 1.3, count)
    axis = np.cos(tilt)[:, None] * heading + np.sin(tilt)[:, None] * radial
    sideways = _unit(np.cross(heading, radial))
    face = _unit(np.cross(axis, sideways))
    root = skeleton['end'][node].astype(float)
    height = parameters.leaf_size * rng.uniform(0.8, 1.2, count)
    variant = rng.integers(0, VARIANTS, count)
    kept, staggered, shade = rng.random(count), rng.random(count), rng.uniform(-1.0, 1.0, count)
    if shown is not None:
        kept = kept / np.maximum(np.repeat(shown, per_node), 1e-6)

    height = height * state.size
    half = 0.5 * height * card_aspect(parameters.leaf_type, parameters.leaf_spray)
    corners = np.stack([
        root - sideways * half[:, None],
        root + sideways * half[:, None],
        root + axis * height[:, None] + sideways * half[:, None],
        root + axis * height[:, None] - sideways * half[:, None]], axis=1)

    ends = skeleton['end'][twigs].astype(float)
    centre = (ends.max(axis=0) + ends.min(axis=0)) / 2
    radii_of_crown = np.maximum((ends.max(axis=0) - ends.min(axis=0)) / 2, 0.25)
    middle = corners.mean(axis=1)
    face = np.where((np.einsum('ij,ij->i', face, middle - centre) < 0)[:, None], -face, face)
    rounded = _unit(_unit((corners - centre) / radii_of_crown ** 2) + NORMAL_LIFT * np.array([0.0, 1.0, 0.0]))
    blend = parameters.normal_blend
    normals = _unit((1.0 - blend) * face[:, None, :] + blend * rounded)

    left = variant / VARIANTS
    right = (variant + 1) / VARIANTS
    u = np.stack([left, right, right, left], axis=1)
    v = np.broadcast_to(np.array([1.0, 1.0, 0.0, 0.0]), (count, 4))

    turned = np.clip(state.autumn * (1.0 + STAGGER) - staggered * STAGGER, 0.0, 1.0)
    tone = parameters.leaf_tone + (parameters.fall_tone - parameters.leaf_tone) * turned
    tone = tone * (1.0 - state.spring) + SPRING_TONE * state.spring + 0.03 * shade
    tone = tone * (1.0 - 0.8 * state.chlorosis) + CHLOROTIC_TONE * 0.8 * state.chlorosis
    brightness = np.clip(1.15 + 0.15 * shade + 0.25 * state.spring, 0.0, 1.5)
    rgb = bluish(np.clip(tone_colours(tone) * brightness[:, None], 0.0, 1.0), parameters.leaf_blue)
    colours = np.concatenate([rgb, np.ones((count, 1))], axis=1)

    present = np.flatnonzero(kept < state.cover)
    if not present.size:
        return MeshArrays()
    first = np.arange(len(present))[:, None] * 4
    front = first + np.array([0, 1, 2, 0, 2, 3])
    back = first + np.array([0, 2, 1, 0, 3, 2])
    return MeshArrays(
        positions=corners[present].reshape(-1, 3).astype(np.float32),
        normals=normals[present].reshape(-1, 3).astype(np.float32),
        texcoords=np.stack([u[present], v[present]], axis=-1).reshape(-1, 2).astype(np.float32),
        colors=np.repeat(colours[present], 4, axis=0).astype(np.float32),
        indices=np.concatenate([front, back], axis=1).reshape(-1).astype(np.uint32))
