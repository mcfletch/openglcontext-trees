"""The control panel: every parameter of the document on screen, docked down the right of the window.

The panel is built from the data the document is made of: the species, the
site's regions and biomes, and each parameter's :class:`~openglcontext_trees.parameters.Control`.
A parameter added to :class:`~openglcontext_trees.parameters.TreeParameters` has
its slider with no work here. Every widget calls the :class:`~openglcontext_trees.editor.model.EditorModel`
and the model's listener keeps the widgets in step when a species or a file
replaces the values.
"""
from __future__ import annotations

import functools
from collections.abc import Callable
from typing import Any

from OpenGLContext.hud import Rect
from OpenGLContext.ui.generate import COLUMN_FLEX, COLUMN_SPACING, ROW_PADDING, ROW_SPACING
from OpenGLContext.ui.layout import Column, Grid, Row
from OpenGLContext.ui.metrics import FontMetrics
from OpenGLContext.ui.panel import Panel
from OpenGLContext.ui.scroll import ScrollViewport
from OpenGLContext.ui.widgets import (
    Button,
    Label,
    Select,
    Separator,
    Slider,
    Spacer,
    TextField,
    Toggle,
    Widget,
)

from openglcontext_trees.editor.model import EditorModel
from openglcontext_trees.environment import BIOMES, NUTRIENT_LEVELS, REGIONS
from openglcontext_trees.parameters import GROUPS, LEAF_TYPES, PHYLLOTAXIS, controls
from openglcontext_trees.presets import names as species_names
from openglcontext_trees.seasons import HABITS, SEASON_TIMES, season_name

__all__ = ['DockedPanel', 'ControlPanel', 'REGION_BIOME', 'LOD_CHOICES']

#: What the biome list offers beside the region's own.
REGION_BIOME = 'region default'
#: The columns of text the panel is wide.
PANEL_COLUMNS = 44
#: Fraction of the window the panel may take at most.
MAXIMUM_SHARE = 0.40

#: The levels of detail the panel offers, finest first.
LOD_CHOICES = ('Full', 'Level 1', 'Level 2')
_CHOICES = {'phyllotaxis': PHYLLOTAXIS, 'leaf_type': LEAF_TYPES, 'leaf_habit': HABITS}
_CHOICE_GROUP = {'phyllotaxis': 'Branching', 'leaf_type': 'Foliage', 'leaf_habit': 'Foliage'}


def _titled(text: str) -> str:
    return text.replace('_', ' ').capitalize()


class DockedPanel(Panel):
    """A panel fixed to the right edge of the window, the full height of it.

    :attr:`dock_width` is how much of the window it takes, in pixels, which the
    views are arranged to leave clear.
    """

    PROTO = 'DockedPanel'

    def __init__(self, **named: Any) -> None:
        named.setdefault('modal', False)
        named.setdefault('closeOnEscape', False)
        named.setdefault('fill', True)
        named.setdefault('margin', 0.0)
        super().__init__(**named)

    @property
    def dock_width(self) -> int:
        """The width the panel was last laid out at; 0 before its first layout."""
        return int(self.rect.width)

    def layout(self, viewport: tuple[int, int], metrics: FontMetrics) -> None:
        self.link()
        view_width, view_height = int(viewport[0]), int(viewport[1])
        self.scaleSkin(metrics)
        self._title_height = 0
        width = min(self._maximumWidth(metrics) or view_width, int(view_width * MAXIMUM_SHARE))
        self.rect = Rect(view_width - width, 0, width, view_height)
        self.arrange_content(metrics)

    def pointer_pressed(self, x: float, y: float, button: int = 0) -> bool:
        """A press anywhere on the panel is the panel's, so it never reaches a view behind it."""
        taken = super().pointer_pressed(x, y, button)
        return taken or self.rect.contains(x, y)


class ControlPanel:
    """Builds the docked panel for a model and keeps it in step with it.

    ``on_save`` and ``on_open`` are called with the path typed in the file
    field; ``on_step`` adds a season.
    """

    def __init__(self, model: EditorModel, path: str, on_save: Callable[[str], None],
                 on_open: Callable[[str], None],
                 on_view: Callable[[str, bool], None] | None = None,
                 on_save_lod: Callable[[str], None] | None = None) -> None:
        self.model = model
        self._on_save_lod = on_save_lod
        self._on_view = on_view
        self._on_save = on_save
        self._on_open = on_open
        self._sliders: dict[str, Slider] = {}
        self._choices: dict[str, Select] = {}
        self._syncing = False
        self.status = Label(text='', name='status')
        self.file = TextField(value=path, maximumLength=PANEL_COLUMNS - 12, name='file')
        self.species = self._select('species', species_names(), self._pick_species)
        self.region = self._select('region', tuple(REGIONS), self._pick_region)
        self.biome = self._select('biome', (REGION_BIOME, *BIOMES), self._pick_biome)
        self.soil = self._select('soil', (*NUTRIENT_LEVELS, 'custom'), self._pick_soil)
        self.season = self._select('season', tuple(SEASON_TIMES), self._pick_season)
        self.detail = self._select('detail', LOD_CHOICES, self._pick_detail)
        self.year = self._slider('time_of_year', 'Time of year', 0.0, 1.0, 0.01, self._set_year,
                                 'The time of year the tree is seen at: bare in winter (0), leafing out '
                                 'in spring, in leaf in summer, turning and dropping its leaves in '
                                 'autumn. It changes the leaves only; the tree is not grown again.')
        self.health = self._slider('health', 'Health', 0.0, 1.0, 0.01, self._set_health,
                                   'How well the tree is, from dying (0) to well (1). A sick tree keeps '
                                   'fewer, smaller, yellower leaves. The tree is not grown again.')
        self.nutrients = self._slider('nutrients', 'Nutrients', 0.0, 1.0, 0.01, self._set_nutrients,
                                      'Soil richness, from bare rock (0) to deep alluvial soil (1). '
                                      'Poor ground gives a smaller, stunted, crookeder tree.')
        self.wind = self._slider('wind', 'Wind exposure', 0.0, 1.0, 0.01, self._set_wind,
                                 'How exposed the site is. Wind makes the growth crookeder.')
        self.trees = self._slider('trees', 'Trees', 1.0, 9.0, 1.0, self._set_trees,
                                  'Trees grown together, sharing light.', integer=True)
        self.spacing = self._slider('spacing', 'Spacing', 1.0, 12.0, 0.5, self._set_spacing,
                                    'Average distance between trees, metres.', suffix=' m')
        self.seed = self._slider('seed', 'Seed', 0.0, 999.0, 1.0, self._set_seed,
                                 'The random seed. The same seed grows the same tree.', integer=True)
        self.animate = Toggle(name='animate')
        self.animate.on_change = lambda widget: model.set_animate(bool(widget.value))
        self.grid = self._toggle('grid', True)
        self.figures = self._toggle('figures', True)
        self.panel = self._build()
        model.listen(self._heard)
        self.refresh()

    # -- widgets ----------------------------------------------------------
    def _select(self, name: str, options: tuple[str, ...], handler: Callable[[str], None]) -> Select:
        widget = Select(options=list(options), value=options[0], name=name)
        widget.on_change = lambda changed: None if self._syncing else handler(str(changed.value))
        return widget

    def _slider(self, name: str, label: str, minimum: float, maximum: float, step: float,
                handler: Callable[[float], None], help: str = '', integer: bool = False,
                suffix: str = '') -> Slider:
        widget = Slider(minimum=minimum, maximum=maximum, step=step, integer=integer,
                        suffix=suffix, name=name)
        widget.tooltip = help or label
        widget.on_change = lambda changed: None if self._syncing else handler(float(changed.value))
        return widget

    def _toggle(self, name: str, shown: bool) -> Toggle:
        widget = Toggle(name=name, value=shown)
        widget.on_change = functools.partial(self._view_changed, name)
        return widget

    def _view_changed(self, name: str, widget: Any) -> None:
        if self._on_view is not None:
            self._on_view(name, bool(widget.value))

    def _row(self, label: str, widget: Widget) -> list[Widget]:
        if isinstance(widget, (Select, Toggle)):
            widget.alignSelf = 'end'
        return [Label(text=label), widget]

    def _grid(self, cells: list[Widget]) -> Grid:
        return Grid(children=cells, columns=2, columnFlex=list(COLUMN_FLEX),
                    columnSpacing=COLUMN_SPACING, spacing=ROW_SPACING, rowPadding=ROW_PADDING // 2)

    def _build(self) -> DockedPanel:
        site = self._grid(
            self._row('Species', self.species) + self._row('Season', self.season)
            + self._row('Time of year', self.year) + self._row('Health', self.health)
            + self._row('Level of detail', self.detail)
            + self._row('Region', self.region)
            + self._row('Biome', self.biome) + self._row('Soil', self.soil)
            + self._row('Nutrients', self.nutrients) + self._row('Wind exposure', self.wind)
            + self._row('Trees', self.trees) + self._row('Spacing', self.spacing)
            + self._row('Seed', self.seed) + self._row('Animate growth', self.animate)
            + self._row('Grid', self.grid) + self._row('Scale figures', self.figures))
        step = Button(text='+ Season', name='step')
        step.tooltip = 'Grow one more season'
        step.on_activate = self._click_step
        save = Button(text='Save glTF', role='primary', name='save')
        save.tooltip = 'Write the tree and its parameters to the file named below'
        save.on_activate = self._click_save
        load = Button(text='Open', name='open')
        load.tooltip = 'Read a tree saved by this editor from the file named below'
        load.on_activate = self._click_open
        save_lod = Button(text='Save LOD', name='save-lod')
        save_lod.tooltip = ('Write the tree as a chain of levels of detail ending in an impostor, to the '
                            'file named below with _lod before the extension')
        save_lod.on_activate = self._click_save_lod
        actions = Row(spacing=8, top=6, children=[step, Spacer(), load, save_lod, save])

        sections: list[Widget] = []
        grouped: dict[str, list[list[Widget]]] = {group: [] for group in GROUPS}
        for name, control in controls().items():
            slider = self._slider(name, control.label, control.minimum, control.maximum, control.step,
                                  functools.partial(self.model.set_parameter, name),
                                  control.help or control.label,
                                  integer=isinstance(getattr(self.model.document.parameters, name), int),
                                  suffix=(' ' + control.unit) if control.unit else '')
            self._sliders[name] = slider
            grouped[control.group].append(self._row(control.label, slider))
        for name, options in _CHOICES.items():
            choice = self._select(name, options, functools.partial(self.model.set_parameter, name))
            self._choices[name] = choice
            grouped[_CHOICE_GROUP[name]].insert(0, self._row(_titled(name), choice))
        for group in GROUPS:
            sections.append(Separator(top=6))
            sections.append(Label(text=group.upper()))
            sections.append(self._grid([cell for row in grouped[group] for cell in row]))
        body = Column(spacing=2, children=sections)
        return DockedPanel(
            preferredColumns=PANEL_COLUMNS, name='controls',
            children=[Column(spacing=4, children=[
                site, actions,
                Row(spacing=6, top=4, children=[Label(text='File'), self.file]),
                self.status, Separator(top=4),
                ScrollViewport(name='body', flex=1, children=[body])])])

    # -- handlers ---------------------------------------------------------
    def _pick_species(self, name: str) -> None:
        self.model.set_species(name)

    def _pick_region(self, name: str) -> None:
        self.model.set_environment(region=name)

    def _pick_biome(self, name: str) -> None:
        self.model.set_environment(biome='' if name == REGION_BIOME else name)

    def _pick_soil(self, name: str) -> None:
        if name in NUTRIENT_LEVELS:
            self.model.set_environment(nutrients=NUTRIENT_LEVELS[name])

    def _pick_detail(self, name: str) -> None:
        self.model.set_lod_level(LOD_CHOICES.index(name))
        self.say(self.model.lod_summary())

    def _click_save_lod(self, _widget: Any) -> None:
        if self._on_save_lod is not None:
            self._on_save_lod(str(self.file.value))

    def _pick_season(self, name: str) -> None:
        self.model.set_time_of_year(SEASON_TIMES[name])

    def _set_year(self, value: float) -> None:
        self.model.set_time_of_year(round(value, 3))

    def _set_health(self, value: float) -> None:
        self.model.set_health(round(value, 3))

    def _set_nutrients(self, value: float) -> None:
        self.model.set_environment(nutrients=round(value, 3))

    def _set_wind(self, value: float) -> None:
        self.model.set_environment(wind=round(value, 3))

    def _set_trees(self, value: float) -> None:
        self.model.set_trees(int(round(value)))

    def _set_spacing(self, value: float) -> None:
        self.model.set_spacing(value)

    def _set_seed(self, value: float) -> None:
        self.model.set_seed(int(round(value)))

    def _click_step(self, _widget: Any) -> None:
        self._step()

    def _click_save(self, _widget: Any) -> None:
        self._on_save(str(self.file.value))

    def _click_open(self, _widget: Any) -> None:
        self._on_open(str(self.file.value))

    def _step(self) -> None:
        parameters = self.model.document.parameters
        controls_ = controls()['seasons']
        if parameters.seasons < controls_.maximum:
            self.model.set_parameter('seasons', parameters.seasons + 1)

    def say(self, text: str) -> None:
        """Show a line of status under the file name."""
        self.status.text = text

    # -- keeping in step --------------------------------------------------
    def _heard(self, what: str) -> None:
        if what != 'tree':
            self.refresh()

    def refresh(self) -> None:
        """Set every widget to what the document says, without calling the model back."""
        document = self.model.document
        self._syncing = True
        try:
            parameters = document.parameters
            for name, slider in self._sliders.items():
                slider.value = float(getattr(parameters, name))
            for name, choice in self._choices.items():
                choice.value = str(getattr(parameters, name))
            self.species.value = document.species if document.species in species_names() \
                else species_names()[0]
            site = document.environment
            self.region.value = site.region
            self.biome.value = site.biome or REGION_BIOME
            level = next((n for n, v in NUTRIENT_LEVELS.items() if abs(v - site.nutrients) < 1e-6),
                         'custom')
            self.soil.value = level
            self.nutrients.value = site.nutrients
            self.wind.value = site.wind_exposure
            self.trees.value = float(document.trees)
            self.spacing.value = document.spacing
            self.seed.value = float(document.seed)
            self.year.value = document.time_of_year
            self.health.value = document.health
            self.season.value = season_name(document.time_of_year)
            self.detail.value = LOD_CHOICES[min(self.model.lod_level, len(LOD_CHOICES) - 1)]
        finally:
            self._syncing = False
