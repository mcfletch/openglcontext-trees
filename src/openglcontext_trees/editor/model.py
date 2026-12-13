"""The state of the editor, with no window: the document and the growing of it.

Every control in the window ends in a call here. A call changes the document
and marks the tree stale; :meth:`EditorModel.tick`, called once a frame, grows
it a few seasons within a time budget and rebuilds the meshes, so a slider
dragged across a big tree costs a frame of work at a time and never a pause.
Raising the seasons carries on with the grove already grown; any other change
grows a new one from the seed.
"""
from __future__ import annotations

import dataclasses
import time
from collections.abc import Callable
from typing import Any

from openglcontext_trees.build import GrownTree, build_meshes, new_grove
from openglcontext_trees.document import TreeDocument
from openglcontext_trees.growth import Grove
from openglcontext_trees.lod import LodLevel, lod_levels
from openglcontext_trees.presets import preset

__all__ = ['EditorModel']

#: Seconds between rebuilds of the meshes while a tree is part way grown, so a
#: tree growing across many frames is seen to grow without every frame meshing it.
MESH_INTERVAL = 0.12


class EditorModel:
    """A :class:`~openglcontext_trees.document.TreeDocument` being edited, and the tree grown from it.

    ``clock`` gives seconds; ``season_interval`` is the time between seasons
    while growth is animated.
    """

    def __init__(self, document: TreeDocument, clock: Callable[[], float] = time.perf_counter,
                 season_interval: float = 0.4) -> None:
        self._document = document
        self._clock = clock
        self.season_interval = season_interval
        self.animate = False
        #: The tree as last meshed, or None before the first tick.
        self.tree: GrownTree | None = None
        self._grove: Grove | None = None
        self._grown_for: dict[str, Any] | None = None
        self._stale = True
        self._meshed_season = -1
        self._meshed_year = float('nan')
        self._meshed_health = float('nan')
        self._meshed_at = 0.0
        self._last_season_at = 0.0
        self._listeners: list[Callable[[str], None]] = []
        #: Which level of detail of the tree is shown, 0 being the tree as grown.
        self.lod_level = 0
        self._levels: tuple[GrownTree, list[LodLevel]] | None = None

    # -- the document -----------------------------------------------------
    @property
    def document(self) -> TreeDocument:
        """What is being edited."""
        return self._document

    @property
    def growing(self) -> bool:
        """Whether the tree on screen is behind the document."""
        return self._stale or self._grove is None or (
            self._grove.season < self._document.parameters.seasons)

    def listen(self, listener: Callable[[str], None]) -> None:
        """Call ``listener(what)`` when the document changes (``what`` names the part), or a new tree is meshed (``'tree'``)."""
        self._listeners.append(listener)

    def _changed(self, what: str, **replacements: Any) -> None:
        self._document = dataclasses.replace(self._document, **replacements)
        self._stale = True
        self._notify(what)

    def _notify(self, what: str) -> None:
        for listener in list(self._listeners):
            listener(what)

    def set_parameter(self, name: str, value: float | int | str) -> None:
        """Set one tree parameter; a value outside its range raises ``ParameterError``.

        A whole-number parameter takes a number from a slider as the nearest integer.
        """
        parameters = self._document.parameters
        if isinstance(getattr(parameters, name, None), int) and not isinstance(value, str):
            value = int(round(value))
        self._changed('parameters', parameters=parameters.changed(**{name: value}))

    def set_species(self, name: str) -> None:
        """Replace the parameters with a species' own; the site, seed and count stay."""
        self._changed('species', parameters=preset(name), species=name)

    def set_environment(self, **fields: Any) -> None:
        """Change fields of the site (``region``, ``biome``, ``nutrients``, ``wind``)."""
        self._changed('environment', environment=dataclasses.replace(self._document.environment, **fields))

    def set_seed(self, seed: int) -> None:
        """Grow from another seed."""
        self._changed('seed', seed=int(seed))

    def set_trees(self, trees: int) -> None:
        """Grow this many trees together."""
        self._changed('trees', trees=int(trees))

    def set_spacing(self, spacing: float) -> None:
        """Plant the trees this far apart, metres."""
        self._changed('spacing', spacing=float(spacing))

    def set_time_of_year(self, time_of_year: float) -> None:
        """See the tree at another time of year (0 to 1): its leaves change and it does not regrow."""
        self._changed('time_of_year', time_of_year=float(time_of_year))

    def set_health(self, health: float) -> None:
        """Change how well the tree is (0 to 1): its leaves change and it does not regrow."""
        self._changed('health', health=float(health))

    def levels(self) -> list[LodLevel]:
        """The levels of detail of the tree on screen, made once for each tree meshed."""
        tree = self.tree
        if tree is None:
            return []
        if self._levels is None or self._levels[0] is not tree:
            self._levels = (tree, lod_levels(tree))
        return self._levels[1]

    def set_lod_level(self, level: int) -> None:
        """Show the tree at another level of detail; one past the coarsest is the coarsest."""
        self.lod_level = max(0, min(int(level), max(len(self.levels()) - 1, 0)))
        self._notify('lod')

    def shown(self) -> GrownTree | None:
        """The tree as the window draws it: at the level of detail chosen."""
        tree = self.tree
        if tree is None or self.lod_level == 0:
            return tree
        levels = self.levels()
        level = levels[min(self.lod_level, len(levels) - 1)]
        return dataclasses.replace(tree, bark=level.bark, foliage=level.foliage)

    def lod_summary(self) -> str:
        """The levels of detail, each with its triangles and the share of the window's height it is drawn from."""
        return '; '.join('level %d: %d triangles from %g' % (index, level.triangles, level.coverage)
                         for index, level in enumerate(self.levels()))

    def set_animate(self, animate: bool) -> None:
        """Whether growth is shown one season at a time."""
        self.animate = bool(animate)
        self._last_season_at = self._clock()

    def load(self, document: TreeDocument) -> None:
        """Edit another document."""
        self._document = document
        self._stale = True
        self._notify('document')

    # -- growing ----------------------------------------------------------
    def _key(self) -> dict[str, Any]:
        data = self._document.to_dict()
        data['parameters'] = {k: v for k, v in data['parameters'].items() if k != 'seasons'}
        del data['time_of_year']
        del data['health']
        return data

    def _restart_needed(self) -> bool:
        grove = self._grove
        return (grove is None or self._grown_for != self._key()
                or grove.season > self._document.parameters.seasons)

    def tick(self, budget: float) -> bool:
        """Grow for up to ``budget`` seconds; whether the tree's meshes changed.

        Does nothing once the tree is as grown as the document says. Growth
        animated by :meth:`set_animate` takes at most one season each
        ``season_interval``.
        """
        if not self.growing:
            return False
        target = self._document.parameters.seasons
        if self._restart_needed():
            self._grove = new_grove(self._document)
            self._grown_for = self._key()
            self._meshed_season = -1
        self._stale = False
        grove = self._grove
        assert grove is not None
        started = self._clock()
        while grove.season < target:
            if self.animate and self._clock() - self._last_season_at < self.season_interval \
                    and grove.season > 0:
                break
            grove.step()
            self._last_season_at = self._clock()
            if self.animate or self._clock() - started >= budget:
                break
        return self._mesh(grove, target)

    def _mesh(self, grove: Grove, target: int) -> bool:
        year = self._document.time_of_year
        health = self._document.health
        if grove.season == self._meshed_season and year == self._meshed_year \
                and health == self._meshed_health:
            return False
        now = self._clock()
        if grove.season < target and now - self._meshed_at < MESH_INTERVAL and self.tree is not None:
            return False
        self.tree = build_meshes(self._document, grove)
        self._meshed_season = grove.season
        self._meshed_year = year
        self._meshed_health = health
        self._meshed_at = now
        self._notify('tree')
        return True
