"""The tree editor: grow a tree in the light, shape it with sliders, and save it as glTF.

    oglc-trees                          # an oak, grown from the default seed
    oglc-trees --species pine --seed 4  # another species
    oglc-trees mytree.glb               # carry on with a tree saved by this editor

The window is the four views an editor opens on: the plan, the front and the
left, orthographic and ruled in metres, around a perspective view that turns
with the pointer. A ruler marked in metres and a person 1.8 m tall stand beside
the tree to say how big it is. The panel down the right holds every parameter
and stays up.

Keys and pointer::

    right drag    turn the perspective view (pan an elevation)
    middle drag   pan
    wheel         zoom the view under the pointer
    v             step through the arrangements of the views
    x             give the view last clicked the whole window, and back
    f2            save a screenshot

The tree is grown a few seasons a frame within a time budget, so a slider drag
on a large tree never stalls the window. Save glTF writes a ``.glb`` that any
glTF reader draws and that carries the parameters, site and seed it was grown
from; Open reads one back and grows it again.

Everything in this file is the window. What a tree is, how it grows and what is
saved are the modules beside it, none of which needs a window.
"""
from __future__ import annotations

import argparse
import logging
import math
import os
import sys
from types import SimpleNamespace
from typing import Any

os.environ.setdefault('OPENGLCONTEXT_RENDERER', 'pbr')

from OpenGLContext.context import MultiViewContext
from OpenGLContext.contextdefinition import ContextDefinition
from OpenGLContext.move.navigationdefinition import Navigation
from OpenGLContext.multiview.mixin import quadViews
from OpenGLContext.viewer import framing

from openglcontext_trees.build import grow
from openglcontext_trees.document import DocumentError, TreeDocument
from openglcontext_trees.editor.dock import docked_rects
from openglcontext_trees.editor.model import EditorModel
from openglcontext_trees.editor.panel import ControlPanel
from openglcontext_trees.editor.scene import TreeStage
from openglcontext_trees.environment import NUTRIENT_LEVELS, REGIONS, Environment
from openglcontext_trees.export import read_document, write_tree, write_tree_lod
from openglcontext_trees.impostor import ImpostorError
from openglcontext_trees.parameters import parse_assignments
from openglcontext_trees.presets import names as species_names
from openglcontext_trees.presets import preset
from openglcontext_trees.seasons import SEASON_TIMES

log = logging.getLogger(__name__)

#: Seconds of each frame the growing of a tree may take.
GROW_BUDGET = 0.03
#: The perspective camera's field of view, radians. Narrow and standing back with the eye near the
#: height of the tree's middle, so vertical lines stay vertical: a wide lens looking down makes a tall
#: ruler lean toward the ground.
CAMERA_FOV = math.radians(30.0)
#: The species the editor opens on.
DEFAULT_SPECIES = 'oak'


class TreeEditorContext(MultiViewContext):  # pragma: no cover - needs a window
    """The editor's window: four views of the stage, and the panel docked beside them."""

    windowSystemName = 'glfw'
    # Examine is the one movement mode: the perspective view orbits what it looks at.
    # Order-independent transparency is off: blended geometry (the canopy's shadow on the ground)
    # does not reach the frame through it in a window of several views.
    contextDefinition = ContextDefinition(orderIndependentTransparency=False, navigation=Navigation(
        modes=['examine'], modeSwitching=[],
        views=quadViews(arrangement='quad', switching=['keys', 'controls'])))
    multiViewArrangement = 'quad'

    config: Any = None

    def OnInit(self) -> None:
        self.model = EditorModel(self.config.document)
        self.stage = TreeStage()
        self.sg = self.stage.root
        self.controls = ControlPanel(self.model, self.config.path, self.save, self.open, self.set_view,
                                     self.save_lod)
        self.overlays.push(self.controls.panel)
        self.model.listen(self._heard)
        self._docked_at = -1
        #: Whether the next finished tree re-fits the views to it.
        self._reframe = True
        if self.config.immediate:
            self.model.tick(float('inf'))
            self._show()
        print(__doc__)

    # -- the views, beside the panel ---------------------------------------
    def buildViews(self, declaration: Any, bounds: Any = None) -> Any:
        """Build the declared views, then arrange each of them to leave the panel clear."""
        views = super().buildViews(declaration, bounds)
        for layout in views.arrangements.values():
            layout.arrangement = self._docked(layout)
        views.arrange(*self.getViewPort())
        if self.viewChrome is not None:
            # Built for the named arrangements, splitters included; the docked
            # ones are a function, which the chrome draws no splitters for.
            self.viewChrome.rebuild()
        return views

    def _docked(self, layout: Any) -> Any:
        def place(width: int, height: int) -> list[Any]:
            return docked_rects(len(layout.views), width, height, self.controls.panel.dock_width,
                                layout.split_at)
        return place

    def sceneBox(self) -> Any:
        """The box the views frame: the tree and its scale figures."""
        return self.stage.box()

    def set_view(self, name: str, shown: bool) -> None:
        """Show or hide the grid or the scale figures, for looking at the tree alone."""
        if name == 'grid':
            self.stage.set_grid(shown)
        elif name == 'figures':
            self.stage.set_figures(shown)
        self.triggerRedraw(1)

    # -- growing ------------------------------------------------------------
    def OnIdle(self, *arguments: Any) -> int:  # noqa: ARG002 the Context.OnIdle signature
        dock = self.controls.panel.dock_width
        if dock != self._docked_at and self.views is not None:
            # The panel's width is known once it has been laid out, and changes with the
            # window and the interface scale: the views go where it leaves room, and
            # are fitted to what they are given.
            self._docked_at = dock
            self.views.arrange(*self.getViewPort())
            self.frameViews()
            self.overlays.invalidate()
            self.triggerRedraw(1)
        grown = self.model.growing and self.model.tick(GROW_BUDGET)
        if grown or (self._reframe and self.views is not None and not self.model.growing):
            self._show()
        if self.model.growing:
            self.triggerRedraw(1)
        return 1

    def _show(self) -> None:
        self.stage.show(self.model.shown())
        if self.views is not None and self._reframe and not self.model.growing:
            self._reframe = False
            self.frameViews()
            self.frameCamera()
        self.triggerRedraw(1)

    def frameCamera(self) -> None:
        """Stand the perspective view's camera back from the tree, a little above and to one side."""
        low, high = self.stage.box()
        centre = [(a + b) / 2.0 for a, b in zip(low, high, strict=True)]
        radius = 0.5 * math.dist(low, high)
        distance = radius / math.sin(CAMERA_FOV / 2.0) * 1.05
        eye = (centre[0] + distance * 0.45, centre[1] + distance * 0.10, centre[2] + distance * 0.89)
        pose = framing.look_from(eye, centre, radius, fov=CAMERA_FOV)
        if pose is not None:
            platform = self.getViewPlatform()
            platform.setFrustum(pose.fov, None, pose.near, pose.far)
            platform.setPosition(pose.position)
            platform.quaternion = pose.quaternion

    def _heard(self, what: str) -> None:
        if what in ('species', 'document'):
            self._reframe = True
        if what == 'lod':
            self._show()
        elif what != 'tree':
            self.triggerRedraw(1)

    # -- the file -----------------------------------------------------------
    def save(self, path: str) -> None:
        """Write the tree as grown from the document, with the document inside."""
        path = path or 'tree.glb'
        try:
            tree = self.model.tree if not self.model.growing and self.model.tree else None
            data = write_tree(tree or grow(self.model.document), path)
        except (OSError, ValueError) as error:
            log.exception('saving %s failed', path)
            self.controls.say('Not saved: %s' % error)
            return
        self.controls.say('Saved %s (%d KB)' % (path, len(data) // 1024))

    def save_lod(self, path: str) -> None:
        """Write the tree as a chain of levels of detail ending in an octahedral impostor."""
        path = (path or 'tree.glb').replace('.glb', '') + '_lod.glb'
        tree = self.model.tree if not self.model.growing else None
        if tree is None:
            self.controls.say('Wait for the tree to finish growing')
            return
        self.controls.say('Baking the levels and the impostor of %s ...' % path)
        try:
            written = write_tree_lod(tree, path, self.model.levels())
        except (ImpostorError, OSError, ValueError) as error:
            log.exception('saving %s failed', path)
            self.controls.say('Not saved: %s' % error)
            return
        self.controls.say('Saved %s' % ', '.join(written))

    def open(self, path: str) -> None:
        """Replace the document with the one a saved tree carries."""
        try:
            dropped: list[str] = []
            document = read_document(path, dropped=dropped)
        except (OSError, DocumentError) as error:
            log.exception('opening %s failed', path)
            self.controls.say('Not opened: %s' % error)
            return
        self.model.load(document)
        note = ' (ignored: %s)' % ', '.join(dropped) if dropped else ''
        self.controls.say('Opened %s%s' % (path, note))


def add_document_arguments(parser: argparse.ArgumentParser) -> None:
    """The options that say which tree a program starts from; :func:`starting_document` reads them."""
    parser.add_argument('file', nargs='?', default=None,
                        help='a .glb saved by this editor to open')
    parser.add_argument('--species', choices=species_names(), default=None,
                        help='the species to start from (default %s)' % DEFAULT_SPECIES)
    parser.add_argument('--seed', type=int, default=None, help='the random seed')
    parser.add_argument('--seasons', type=int, default=None, help='growing seasons to simulate')
    parser.add_argument('--trees', type=int, default=None, help='trees grown together')
    parser.add_argument('--region', choices=tuple(REGIONS), default=None, help='where it grows')
    parser.add_argument('--soil', choices=tuple(NUTRIENT_LEVELS), default=None,
                        help='how rich the ground is')
    parser.add_argument('--season', choices=tuple(SEASON_TIMES), default=None,
                        help='the time of year to see the tree at (default summer)')
    parser.add_argument('--health', type=float, default=None,
                        help='how well the tree is, 0 (dying) to 1 (well, the default)')
    parser.add_argument('--set', action='append', default=[], metavar='NAME=VALUE', dest='assignments',
                        help='set a tree parameter, as named in the editor panel and docs/parameters.md; '
                        'repeat it for more (--set apical_control=0.6 --set leaf_type=oak)')


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description='Grow trees and save them as glTF')
    add_document_arguments(parser)
    parser.add_argument('--immediate', action='store_true',
                        help='grow the whole tree before the first frame instead of over several')
    parser.add_argument('--size', nargs=2, type=int, default=None, metavar=('WIDTH', 'HEIGHT'),
                        help="the window's size in pixels")
    return parser


def starting_document(arguments: argparse.Namespace) -> tuple[TreeDocument, str]:
    """The document the editor opens on, and the file name it offers to save under.

    A file named on the command line is read and the other options change what
    it carries; without one the species named, or an oak, is the start.
    """
    if arguments.file:
        document = read_document(arguments.file)
        path = arguments.file
    else:
        species = arguments.species or DEFAULT_SPECIES
        document = TreeDocument(preset(species), species=species)
        path = '%s.glb' % species
    if arguments.species and arguments.file:
        document = TreeDocument(preset(arguments.species), document.environment, document.seed,
                                document.trees, document.spacing, arguments.species,
                                document.time_of_year, document.health)
    parameters = document.parameters
    if arguments.seasons is not None:
        parameters = parameters.changed(seasons=arguments.seasons)
    parameters = parse_assignments(parameters, arguments.assignments or [])
    site = document.environment
    if arguments.region or arguments.soil:
        site = Environment(
            region=arguments.region or site.region, biome=site.biome,
            nutrients=NUTRIENT_LEVELS[arguments.soil] if arguments.soil else site.nutrients,
            wind=site.wind)
    return (TreeDocument(
        parameters, site, document.seed if arguments.seed is None else arguments.seed,
        document.trees if arguments.trees is None else arguments.trees, document.spacing,
        document.species,
        SEASON_TIMES[arguments.season] if arguments.season else document.time_of_year,
        document.health if arguments.health is None else arguments.health), path)


def main(argv: list[str] | None = None) -> int:
    logging.basicConfig(level=logging.INFO)
    arguments = build_parser().parse_args(argv)
    try:
        document, path = starting_document(arguments)
    except (OSError, ValueError) as error:
        print('%s' % error, file=sys.stderr)
        return 1
    TreeEditorContext.config = SimpleNamespace(
        document=document, path=path, immediate=arguments.immediate)
    if arguments.size:
        TreeEditorContext.ContextMainLoop(size=tuple(arguments.size))
    else:
        TreeEditorContext.ContextMainLoop(size=(1400, 900))
    return 0


if __name__ == '__main__':
    sys.exit(main())
