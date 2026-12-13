"""Growing trees in the light: the self-organizing model of Palubicki et al. (2009).

A :class:`Grove` is one or more trees sharing a light grid. Each growing season
(:meth:`Grove.step`):

1. every live bud reads the light reaching it from the grid, which is shaded by
   every metamer there is;
2. light is summed from the tips to the base of each tree, and the base's total
   becomes a growth resource, ``v = alpha * Q_base``;
3. the resource is shared back up the tree. At each branch point the
   Borchert-Honda rule gives the main axis a share weighted by ``apical_control``
   and its light, and the laterals the rest;
4. a bud that receives at least one unit grows a shoot of ``floor(v)`` metamers
   (at most ``max_shoot``), steered by its previous direction, the best-lit
   direction in its perception cone, tropism and noise;
5. side branches whose light per metamer has fallen below ``shed_threshold`` are
   shed, and buds that have waited more than ``bud_lifetime`` seasons die.

Trees in one grove shade one another, so a stand grown together competes for
light and the trees lean away from their neighbours.
"""
from __future__ import annotations

import math
from collections.abc import Sequence
from dataclasses import dataclass

import numpy as np

from openglcontext_trees import girth
from openglcontext_trees.allocation import borchert_honda, inherit, resource_down, subtree_sums
from openglcontext_trees.parameters import TreeParameters
from openglcontext_trees.skeleton import AXILLARY, TERMINAL, Buds, Skeleton
from openglcontext_trees.voxels import LightGrid

__all__ = ['Grove', 'SeasonReport']

_UP = np.array([0.0, 1.0, 0.0])
#: A shoot's metamers are stretched to at most this many internode lengths.
LONGEST_STRETCH = 2.0
#: Each bud's azimuth round the stem is off its regular place by up to this much, radians, as
#: buds are in life, so a regular arrangement does not hold every branch to one plane.
AZIMUTH_JITTER = math.radians(20.0)
#: How much of a metamer's random bend carries on into the next along a side branch: limbs bend in long
#: curves, not kinks. The trunk's bends do not carry.
WANDER_PERSISTENCE = 0.9
#: The share of a tree's live wood a side branch may carry and still be shed for standing in the clear trunk
#: zone: one carrying more is a stem of the tree.
STEM_SHARE = 0.25
#: The share of the height limit at which a round crown is widest.
CROWN_MIDDLE = 0.45
#: The most of a young tree's height that its clear trunk is held to while it grows toward ``trunk_height``.
TRUNK_SHARE = 0.5
#: How far, as a share of the clear trunk's height, the height at which one limb is shed differs from another's, so the underside of a crown is not a flat line.
LINE_RAGGEDNESS = 0.3
#: A leader the trunk has overtaken is shed when it forks off below this share of the clear trunk's height; a fork
#: nearer the crown divides the trunk into stems.
RIVAL_SHARE = 0.6
#: Two primary limbs whose horizontal directions have a cosine below this are on opposite sides of the trunk and do not crowd each other.
OPPOSITE_SIDE = -0.3
#: The share of the height or crown limit from which a bud's resource falls away, reaching none at the limit.
TAPER_START = 0.8
#: The light grid is never larger than this many cells; a grid that would be is made of
#: larger voxels instead.
MAXIMUM_CELLS = 8_000_000
#: Shed metamers are removed from the arrays once there are this many and they outnumber the live ones.
COMPACT_ABOVE = 4096


@dataclass(frozen=True)
class SeasonReport:
    """What a season did: its number, the metamers before it, grown in it and shed in it."""

    season: int
    before: int
    grown: int
    shed: int
    shoots: int


def _unit(vectors: np.ndarray, fallback: np.ndarray) -> np.ndarray:
    length = np.linalg.norm(vectors, axis=1, keepdims=True)
    return np.asarray(np.where(length > 1e-9, vectors / np.maximum(length, 1e-9), fallback))


def _scatter(points: np.ndarray) -> np.ndarray:
    """A repeatable value from -1 to 1 for each of ``points``, the same wherever the point sits in the arrays."""
    mixed = np.sin(points @ np.array([12.9898, 78.233, 37.719])) * 43758.5453
    return np.asarray(2.0 * (mixed - np.floor(mixed)) - 1.0)


class Grove:
    """Trees planted at ``positions`` (x, z in metres) and grown together from ``seed``."""

    def __init__(self, parameters: TreeParameters,
                 positions: Sequence[tuple[float, float]] = ((0.0, 0.0),), seed: int = 0) -> None:
        self.parameters = parameters
        self.seed = seed
        self.rng = np.random.default_rng(seed)
        self.positions = np.asarray(positions, float).reshape(-1, 2)
        self.skeleton = Skeleton()
        self.buds = Buds()
        #: Seasons completed.
        self.season = 0
        reach = parameters.crown_limit
        low = self.positions.min(axis=0) - reach
        high = self.positions.max(axis=0) + reach
        top = parameters.height_limit + parameters.internode_length
        voxel = parameters.internode_length * parameters.voxel_scale
        volume = float((high[0] - low[0]) * top * (high[1] - low[1]))
        voxel = max(voxel, (volume / MAXIMUM_CELLS) ** (1.0 / 3.0) * 1.05)
        self.grid = LightGrid(
            (low[0], 0.0, low[1]), (high[0], top, high[1]), voxel,
            depth=parameters.shadow_depth, decay=parameters.shadow_decay,
            strength=parameters.shadow_strength)
        #: Each tree's factor on every shoot length: 1 where trees of a kind do not differ in size.
        self.scale = np.ones(len(self.positions))
        if parameters.growth_variation > 0.0:
            self.scale = np.exp(parameters.growth_variation * self.rng.normal(size=len(self.positions)))
        self._plant()

    # -- planting ---------------------------------------------------------
    def _plant(self) -> None:
        p = self.parameters
        count = len(self.positions)
        base = np.zeros((count, 3))
        base[:, [0, 2]] = self.positions
        # Each tree starts facing its own way, so the planes the branching is laid out in
        # are not those of the world's axes.
        facing = self.rng.uniform(0.0, 2.0 * math.pi, count)
        frame = np.stack([np.cos(facing), np.zeros(count), np.sin(facing)], axis=1)
        roots = self.skeleton.append(
            count, parent=-1, tree=np.arange(count), base=base,
            end=base + _UP * p.internode_length, direction=_UP, frame=frame,
            length=p.internode_length, born=0, order=0, lateral=False, phyllo=0)
        self.roots = np.arange(roots, roots + count)
        self._add_buds(self.roots, np.ones(count, bool))

    def _add_buds(self, nodes: np.ndarray, tips: np.ndarray) -> None:
        """Give new metamers their axillary buds, and the ``tips`` among them a terminal one."""
        p = self.parameters
        sk = self.skeleton
        heading = sk['direction'][nodes].astype(float)
        across = sk['frame'][nodes].astype(float)
        around = np.cross(heading, across)
        turn = np.radians(p.divergence) * sk['phyllo'][nodes]
        if p.phyllotaxis == 'spiral' and p.buds_by_length:
            count = np.maximum(1, np.round(sk['length'][nodes] / p.internode_length).astype(int))
            chosen = np.repeat(np.arange(len(nodes)), count)
            place = np.arange(len(chosen)) - np.repeat(np.cumsum(count) - count, count)
            azimuth = turn[chosen] + place * (2.0 * math.pi / count[chosen])
        elif p.phyllotaxis == 'spiral':
            chosen, azimuth = np.arange(len(nodes)), turn
        elif p.phyllotaxis == 'opposite':
            chosen = np.tile(np.arange(len(nodes)), 2)
            azimuth = np.concatenate([turn, turn + math.pi])
        else:
            tipped = np.flatnonzero(tips)
            limb_ring = p.limb_whorl or p.whorl_count
            ring = np.where(sk['order'][nodes[tipped]] >= 1, limb_ring, p.whorl_count)
            chosen = np.repeat(tipped, ring)
            spacing = np.repeat(2.0 * math.pi / ring, ring)
            place = np.arange(len(chosen)) - np.repeat(np.cumsum(ring) - ring, ring)
            azimuth = place * spacing + np.repeat(self.rng.uniform(0.0, 1.0, len(tipped)), ring) * spacing
        azimuth = azimuth + self.rng.uniform(-AZIMUTH_JITTER, AZIMUTH_JITTER, len(azimuth))
        angle = math.radians(p.branching_angle)
        radial = (np.cos(azimuth)[:, None] * across[chosen] + np.sin(azimuth)[:, None] * around[chosen])
        aimed = math.cos(angle) * heading[chosen] + math.sin(angle) * radial
        self.buds.append(len(chosen), node=nodes[chosen], kind=AXILLARY, direction=aimed, age=0)
        if tips.any():
            self.buds.append(int(tips.sum()), node=nodes[tips], kind=TERMINAL,
                             direction=heading[tips], age=0)

    # -- a season ---------------------------------------------------------
    def step(self) -> SeasonReport:
        """Grow one season, or let the grove rest through it when ``flush`` says so."""
        p = self.parameters
        sk, bd = self.skeleton, self.buds
        before = sk.n
        if self.season > 0 and math.floor((self.season + 1) * p.flush) == math.floor(self.season * p.flush):
            self.season += 1
            return SeasonReport(self.season, before, 0, 0, 0)
        live = np.flatnonzero(bd['alive'])
        shoots = grown = shed = 0
        if live.size:
            alive = sk['alive']
            parent = sk['parent']
            self.grid.update(sk['end'][alive])
            node = bd['node'][live]
            light = self.grid.light(sk['end'][node]).astype(float)
            terminal = bd['kind'][live] == TERMINAL
            q_sub, metamers, resource_of = self._resource(parent, alive, node, light, terminal)
            if p.vigor_halflife > 0.0:
                resource_of = resource_of / (1.0 + self.season / p.vigor_halflife)
            resource_of = resource_of * sk['limb'][node] * self._vigor_near_limits(sk['end'][node].astype(float), sk['tree'][node])
            grows = resource_of >= 1.0
            ready = live[grows]
            if ready.size:
                aimed = self.grid.best_direction(
                    sk['end'][node[grows]], bd['direction'][ready], p.perception_angle,
                    p.perception_radius)
                shoots = self._grow_shoots(ready, resource_of[grows], aimed)
            grown = sk.n - before
            self._age_buds(live)
            shed = self._shed(before, q_sub, metamers)
            dead = int((~sk['alive']).sum())
            if dead >= COMPACT_ABOVE and dead > sk.n - dead:
                self.compact()
        self.season += 1
        return SeasonReport(self.season, before, grown, shed, shoots)

    def grow(self, seasons: int) -> list[SeasonReport]:
        """Grow ``seasons`` seasons; each season's report."""
        return [self.step() for _ in range(seasons)]

    def _resource(self, parent: np.ndarray, alive: np.ndarray, node: np.ndarray,
                  light: np.ndarray, terminal: np.ndarray
                  ) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
        """Light summed up the trees, and the resource each live bud is given.

        Returns the light and the count of metamers under each metamer, and the
        resource of each bud in ``node`` order.
        """
        p = self.parameters
        sk = self.skeleton
        n = sk.n
        own = np.bincount(node, weights=light, minlength=n)
        q_sub = subtree_sums(parent, own)
        metamers = subtree_sums(parent, alive.astype(float))
        lateral = sk['lateral']
        attached = parent >= 0
        main = np.flatnonzero(attached & ~lateral & alive)
        side = np.flatnonzero(attached & lateral & alive)
        main_child = np.full(n, -1)
        main_child[parent[main]] = main
        side_light = np.bincount(parent[side], weights=q_sub[side], minlength=n)
        tip_light = np.bincount(node[terminal], weights=light[terminal], minlength=n)
        bud_light = np.bincount(node[~terminal], weights=light[~terminal], minlength=n)
        q_main = np.where(main_child >= 0, q_sub[np.maximum(main_child, 0)], tip_light)
        q_side = bud_light + side_light
        control = np.full(n, p.apical_control)
        if p.trunk_control > 0.0 or p.crown_control > 0.0:
            reach = np.maximum(self._clear_line(), p.trunk_height)[sk['tree']]
            clear = (sk['order'] == 0) & (sk['end'][:, 1] < reach)
            if p.trunk_control > 0.0:
                control[clear] = p.trunk_control
            if p.crown_control > 0.0:
                control[(sk['order'] == 0) & ~clear] = p.crown_control
        to_main, to_side = borchert_honda(np.ones(n), q_main, q_side, control)
        factor = np.zeros(n)
        factor[main] = to_main[parent[main]]
        side_total = q_side[parent[side]]
        factor[side] = np.divide(to_side[parent[side]] * q_sub[side], side_total,
                                 out=np.zeros(len(side)), where=side_total > 0.0)
        received = resource_down(
            parent, factor, {int(root): p.alpha * q_sub[root] for root in self.roots})
        main_flow = received * to_main
        side_flow = received * to_side
        share = np.divide(light, q_side[node], out=np.zeros(len(node)), where=q_side[node] > 0.0)
        resource = np.where(terminal, main_flow[node], side_flow[node] * share)
        return q_sub, metamers, resource

    # -- shoots -----------------------------------------------------------
    def _steer(self, heading: np.ndarray, toward: np.ndarray, order: np.ndarray,
               wander: np.ndarray) -> np.ndarray:
        """The direction of the next metamer: a weighted sum of the influences on it."""
        p = self.parameters
        flat = heading * np.array([1.0, 0.0, 1.0])
        horizontal = _unit(flat, np.zeros(3)) * np.where(order >= 1, p.plagiotropism, 0.0)[:, None]
        wanted = (p.inertia * heading + p.light_seeking * toward + p.tropism * _UP
                  + horizontal + p.noise * wander)
        return _unit(wanted, heading)

    def _crown_radius(self, height: np.ndarray) -> np.ndarray:
        """How far from its tree's axis a metamer at each ``height`` may grow: the crown limit, narrowing toward the
        ground and the top as far as the crown's roundness says."""
        p = self.parameters
        if p.crown_roundness <= 0.0:
            return np.full(len(height), p.crown_limit)
        high = height / p.height_limit
        narrowing = np.sqrt(np.clip(1.0 - ((high - CROWN_MIDDLE) / max(CROWN_MIDDLE, 1.0 - CROWN_MIDDLE)) ** 2,
                                    0.04, 1.0))
        return np.asarray(p.crown_limit * (1.0 - p.crown_roundness + p.crown_roundness * narrowing))

    def _vigor_near_limits(self, position: np.ndarray, tree: np.ndarray) -> np.ndarray:
        """The share of its resource a bud at ``position`` keeps, 1 to 0, as its tree nears its height and crown limits.

        1 up to :data:`TAPER_START` of a limit, falling smoothly to 0 at it: shoots there are shorter and
        fewer buds reach one metamer, so a crown thins toward its limit and no wall of growth stands at it.
        """
        p = self.parameters
        beside = position[:, [0, 2]] - self.positions[tree]
        reach = np.hypot(beside[:, 0], beside[:, 1]) / self._crown_radius(position[:, 1])
        nearest = np.maximum(reach, position[:, 1] / p.height_limit)
        fall = np.clip((nearest - TAPER_START) / (1.0 - TAPER_START), 0.0, 1.0)
        return np.asarray(1.0 - fall * fall * (3.0 - 2.0 * fall))

    @staticmethod
    def _carry(frame: np.ndarray, direction: np.ndarray) -> np.ndarray:
        """``frame`` made perpendicular to ``direction``, turned as little as can be."""
        across = frame - np.einsum('ij,ij->i', frame, direction)[:, None] * direction
        spare = np.where(np.abs(direction[:, :1]) < 0.9, np.array([1.0, 0.0, 0.0]),
                         np.array([0.0, 0.0, 1.0]))
        return _unit(across, _unit(np.cross(direction, spare), np.array([1.0, 0.0, 0.0])))

    def _fits(self, end: np.ndarray, tree: np.ndarray) -> np.ndarray:
        """Which metamer ends lie inside the height and crown limits."""
        p = self.parameters
        beside = end[:, [0, 2]] - self.positions[tree]
        return np.asarray((end[:, 1] >= 0.0) & (end[:, 1] <= p.height_limit) & (
            np.hypot(beside[:, 0], beside[:, 1]) <= self._crown_radius(end[:, 1])))

    def _grow_shoots(self, bud_ids: np.ndarray, resource: np.ndarray, aimed: np.ndarray) -> int:
        """Grow a shoot from each of ``bud_ids``; how many grew at least one metamer."""
        p = self.parameters
        sk, bd = self.skeleton, self.buds
        node = bd['node'][bud_ids]
        terminal = bd['kind'][bud_ids] == TERMINAL
        order = sk['order'][node] + (~terminal)
        longest = np.where(order >= 1, np.maximum(1, np.round(p.max_shoot * p.lateral_vigor)),
                           p.max_shoot)
        count = np.minimum(np.floor(resource + 1e-9).astype(int), longest)
        length = p.internode_length * self.scale[sk['tree'][node]] * np.minimum(resource / count, LONGEST_STRETCH)
        heading = bd['direction'][bud_ids].astype(float)
        frame = sk['frame'][node].astype(float)
        # A side branch turns by a random amount about its own axis. Buds laid out in a regular
        # spiral (a divergence of 180 degrees puts them all in one plane) then do not put every
        # branch of the tree in the same plane.
        roll = np.where(terminal, 0.0, self.rng.uniform(0.0, 2.0 * math.pi, len(node)))
        frame = (frame * np.cos(roll)[:, None]
                 + np.cross(heading, frame) * np.sin(roll)[:, None])
        phyllo = np.where(terminal, sk['phyllo'][node], -1)
        wander = np.where(terminal[:, None], sk['wander'][node].astype(float),
                          _unit(self.rng.normal(size=(len(node), 3)), np.zeros(3)))
        tree = sk['tree'][node]
        limb = sk['limb'][node].astype(float)
        if p.limb_variation > 0.0:
            starts = ~terminal & (sk['order'][node] == 0)
            limb[starts] = np.exp(p.limb_variation * self.rng.normal(size=int(starts.sum())))
        previous = node.copy()
        position = sk['end'][node].astype(float)
        last = np.full(len(node), -1)
        active = np.ones(len(node), bool)
        first = sk.n
        for step in range(int(count.max())):
            active &= count > step
            picked = np.flatnonzero(active)
            if not picked.size:
                break
            fresh = _unit(self.rng.normal(size=(len(picked), 3)), np.zeros(3))
            # The trunk takes a fresh bend each metamer, so it keeps to the plumb line; limbs curve.
            carry = np.where(order[picked] >= 1, WANDER_PERSISTENCE, 0.0)[:, None]
            bend = carry * wander[picked] + np.sqrt(1.0 - carry ** 2) * fresh
            wander[picked] = _unit(bend, fresh)
            direction = self._steer(heading[picked], aimed[picked], order[picked], wander[picked])
            end = position[picked] + direction * length[picked, None]
            fits = self._fits(end, tree[picked])
            active[picked[~fits]] = False
            picked, direction, end = picked[fits], direction[fits], end[fits]
            if not picked.size:
                break
            across = self._carry(frame[picked], direction)
            phyllo[picked] += 1
            start = sk.append(
                len(picked), parent=previous[picked], tree=tree[picked], base=position[picked],
                end=end, direction=direction, frame=across, length=length[picked],
                born=self.season + 1, order=order[picked],
                lateral=(step == 0) & ~terminal[picked], phyllo=phyllo[picked], wander=wander[picked],
                limb=limb[picked])
            made = np.arange(start, start + len(picked))
            previous[picked] = made
            last[picked] = made
            position[picked] = end
            heading[picked] = direction
            frame[picked] = across
        grew = last >= 0
        bd['alive'][bud_ids[grew]] = False
        if sk.n > first:
            tips = np.zeros(sk.n - first, bool)
            tips[last[grew] - first] = True
            self._add_buds(np.arange(first, sk.n), tips)
        return int(grew.sum())

    # -- the end of the season --------------------------------------------
    def _age_buds(self, live: np.ndarray) -> None:
        """Buds that did not grow wait another season, and die when they have waited too long."""
        bd = self.buds
        waiting = live[bd['alive'][live]]
        bd['age'][waiting] += 1
        bd['alive'][waiting[bd['age'][waiting] > self.parameters.bud_lifetime]] = False

    def _shed(self, old: int, q_sub: np.ndarray, metamers: np.ndarray) -> int:
        """Shed side branches that are not earning their keep; how many metamers went."""
        p = self.parameters
        sk, bd = self.skeleton, self.buds
        alive = sk['alive']
        eligible = np.zeros(sk.n, bool)
        eligible[:old] = (
            sk['lateral'][:old] & alive[:old]
            & (self.season + 1 - sk['born'][:old] > p.grace_seasons)
            & (metamers[:old] <= p.shed_limit)
            & (q_sub[:old] < p.shed_threshold * np.maximum(metamers[:old], 1.0)))
        if p.crown_base > 0.0 or p.trunk_height > 0.0:
            eligible |= self._below_the_crown(old, metamers)
        if p.limb_spacing > 0.0:
            eligible |= self._crowded_limbs(old, metamers)
        if not eligible.any():
            return 0
        dead = inherit(sk['parent'], eligible) & alive
        alive[dead] = False
        bd['alive'][~alive[bd['node']]] = False
        return int(dead.sum())

    def _crowded_limbs(self, old: int, metamers: np.ndarray) -> np.ndarray:
        """The primary limbs that stand within ``limb_spacing`` metres, along the trunk, of a stronger one on its side.

        Primary limbs of a tree, past their grace period, are taken in order of the metamers they carry; one is kept
        unless a kept limb is closer along the trunk than the spacing and leaves the trunk on the same side (within
        :data:`OPPOSITE_SIDE` of the direction cosine), and then it is shed.
        """
        p = self.parameters
        sk = self.skeleton
        mask = np.zeros(sk.n, bool)
        limbs = np.flatnonzero(sk['alive'][:old] & sk['lateral'][:old] & (sk['order'][:old] == 1)
                               & (self.season + 1 - sk['born'][:old] > p.grace_seasons))
        if not limbs.size:
            return mask
        flat = sk['direction'][limbs][:, [0, 2]].astype(float)
        flat /= np.maximum(np.linalg.norm(flat, axis=1, keepdims=True), 1e-9)
        height = sk['base'][limbs, 1].astype(float)
        for tree in range(len(self.positions)):
            mine = np.flatnonzero(sk['tree'][limbs] == tree)
            kept: list[int] = []
            for index in mine[np.argsort(-metamers[limbs[mine]], kind='stable')]:
                crowded = any(abs(height[index] - height[k]) < p.limb_spacing and float(flat[index] @ flat[k]) > OPPOSITE_SIDE
                              for k in kept)
                if crowded:
                    mask[limbs[index]] = True
                else:
                    kept.append(int(index))
        return mask

    def _clear_line(self) -> np.ndarray:
        """The height, for each tree, below which the trunk is kept clear of limbs: ``crown_base`` of its height, or
        ``trunk_height`` metres where that is higher, though never more than :data:`TRUNK_SHARE` of the height."""
        p = self.parameters
        sk = self.skeleton
        alive = sk['alive']
        top = np.zeros(len(self.positions))
        np.maximum.at(top, sk['tree'][alive], sk['end'][alive][:, 1])
        return np.asarray(np.maximum(p.crown_base * top, np.minimum(p.trunk_height, TRUNK_SHARE * top)))

    def _below_the_crown(self, old: int, metamers: np.ndarray) -> np.ndarray:
        """The branches that stand in the clear trunk zone: ``crown_base`` of their tree's height up from the ground, or ``trunk_height`` metres
        where that is higher, though never more than :data:`TRUNK_SHARE` of the height.

        That is the side branches, past their grace period, that start below the
        line, and any live metamer of a branch that has come down below it (a
        branch that droops, or grew down) bar the trunk itself. Where a branch
        dips in, it is cut at the metamer that crosses the line and what lies
        above stays.

        A side branch that carries at least :data:`STEM_SHARE` of its tree's wood (every one is
        shed when ``trunk_height`` is set: the leader is kept and a limb does not rival it), or
        that the tree's highest metamer grows from, is a stem and part of the trunk, and
        stays, and so does the trunk's own wood, a leader a limb has overtaken among it: a crown that rises from low limbs is not shed whole when the line passes them.
        """
        p = self.parameters
        sk = self.skeleton
        alive = sk['alive']
        line = self._clear_line()[sk['tree']]
        below = np.zeros(sk.n, bool)
        low = sk['base'][:old, 1] < line[:old] * (1.0 + LINE_RAGGEDNESS * _scatter(sk['base'][:old]))
        wood = np.bincount(sk['tree'][alive], minlength=len(self.positions)).astype(float)
        small = metamers[:old] < STEM_SHARE * np.maximum(wood[sk['tree'][:old]], 1.0)
        if p.trunk_height > 0.0:
            small = np.ones(old, bool)
        below[:old] = (sk['lateral'][:old] & alive[:old] & low & small
                       & (self.season + 1 - sk['born'][:old] > p.grace_seasons))
        branch = np.ones(sk.n, bool)
        branch[:old] = small
        hanging = (alive & (sk['end'][:, 1] < line * (1.0 + LINE_RAGGEDNESS * np.minimum(_scatter(sk['end']), 0.0))) & (sk['order'] >= 1)
                   & branch)
        trunk = np.zeros(sk.n, bool)
        for tree in range(len(self.positions)):
            mine = np.flatnonzero(alive & (sk['tree'] == tree))
            if not mine.size:
                continue
            node = int(mine[np.argmax(sk['end'][mine][:, 1])])
            while node >= 0:
                trunk[node] = True
                node = int(sk['parent'][node])
        if p.trunk_height > 0.0:
            # A leader the trunk has overtaken, forking well below the crown, is a rival and goes with the limbs.
            rival = np.zeros(sk.n, bool)
            parent = sk['parent'][:old]
            rival[:old] = (alive[:old] & ~trunk[:old] & (parent >= 0) & trunk[np.maximum(parent, 0)]
                           & (sk['base'][:old, 1] < RIVAL_SHARE * line[:old])
                           & (self.season + 1 - sk['born'][:old] > p.grace_seasons))
            below |= rival
        return np.asarray((below & ~trunk) | (hanging & ~trunk))

    def compact(self) -> None:
        """Remove shed metamers and dead buds from the arrays.

        Every season walks every row, so an old tree that has shed most of what
        it grew would spend its time on wood that is gone. What a removed branch
        added to the girth of the limb it grew from is kept in that limb's
        ``carried``, so no live radius changes.
        """
        sk, bd = self.skeleton, self.buds
        alive = sk['alive']
        if alive.all():
            return
        parent = sk['parent']
        p = self.parameters
        power = girth.power_sums(parent, p.tip_radius, p.pipe_exponent, sk['carried'])
        gone = ~alive & (parent >= 0)
        gone[gone] = alive[parent[gone]]
        np.add.at(sk['carried'], parent[gone], power[gone])
        keep = np.flatnonzero(alive)
        renumber = np.full(sk.n, -1)
        renumber[keep] = np.arange(len(keep))
        sk.select(keep)
        sk['parent'][:] = np.where(sk['parent'] >= 0, renumber[np.maximum(sk['parent'], 0)], -1)
        live = np.flatnonzero(bd['alive'])
        bd.select(live)
        bd['node'][:] = renumber[bd['node']]
        self.roots = renumber[self.roots]

    # -- results ----------------------------------------------------------
    def radii(self) -> np.ndarray:
        """The radius at the end of every metamer: the pipe model, and each branch thickening with its age."""
        sk = self.skeleton
        return girth.radii(sk['parent'], self.parameters.tip_radius, self.parameters.pipe_exponent,
                           sk['carried'], age=self.season - sk['born'], rate=self.parameters.girth_rate,
                           order=np.where(self._leader_path(), 0, sk['order']), limb_girth=self.parameters.limb_girth,
                           age_exponent=self.parameters.girth_age)

    def _leader_path(self) -> np.ndarray:
        """The metamers from each tree's base to its highest live metamer, as a mask: the stem that carries the crown, however it branched."""
        sk = self.skeleton
        on = np.zeros(sk.n, bool)
        alive = sk['alive']
        if not alive.any():
            return on
        for tree in range(len(self.positions)):
            mine = np.flatnonzero(alive & (sk['tree'] == tree))
            if not mine.size:
                continue
            node = int(mine[np.argmax(sk['end'][mine][:, 1])])
            while node >= 0:
                on[node] = True
                node = int(sk['parent'][node])
        return on

    def pipe_radii(self) -> np.ndarray:
        """The radii the pipe model alone gives, which say how many twigs a branch carries."""
        sk = self.skeleton
        return girth.radii(sk['parent'], self.parameters.tip_radius, self.parameters.pipe_exponent,
                           sk['carried'])
