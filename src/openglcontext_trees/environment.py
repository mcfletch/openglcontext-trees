"""Where a tree grows: region, biome and nutrients.

The site changes how vigorously a species grows and how its habit bends, and
the changes are made to a copy of its parameters (:func:`resolve`) so the species
itself stays as authored. A pine on bare rock is the same species as one in a
river valley; the rock gives it a smaller resource per light, shorter internodes
and shoots, and a crookeder line, which is the stunted, wind-twisted tree of the
Canadian Shield.

The factors are first-order: each one multiplies or offsets a handful of
parameters by an amount tuned by eye. A region is a climate (its growing
season and exposure to wind) and a biome is the vegetation the climate
supports, with its own shedding and form. ``nutrients`` runs from 0, bare rock,
to 1, deep alluvial soil.
"""
from __future__ import annotations

import dataclasses
from dataclasses import dataclass
from typing import Any, NamedTuple

from openglcontext_trees.parameters import TreeParameters, controls

__all__ = ['REGIONS', 'BIOMES', 'NUTRIENT_LEVELS', 'MINIMUM_ALPHA', 'Region', 'Biome', 'Environment', 'resolve']


class Region(NamedTuple):
    """A climate: its growing season and how exposed it is to wind.

    ``season`` multiplies growth, 1 being a temperate summer. ``wind`` is the
    exposure of an ordinary site there, from 0 to 1.
    """

    season: float
    wind: float
    biome: str
    note: str


class Biome(NamedTuple):
    """What the climate supports: how readily shaded branches go, how crooked
    the growth is, and a pull up or down on the growth direction."""

    shed: float
    wander: float
    tropism: float
    height: float
    note: str


REGIONS: dict[str, Region] = {
    'Temperate default': Region(1.00, 0.2, 'temperate forest', 'The species as authored.'),
    'Canadian Shield': Region(0.80, 0.7, 'boreal forest', 'Thin soil over granite, cold, exposed lakeshores.'),
    'Pacific Northwest': Region(1.25, 0.4, 'temperate rainforest', 'Mild, wet, long seasons.'),
    'Great Lakes': Region(1.00, 0.4, 'temperate forest', 'Mixed hardwoods and pine.'),
    'Appalachia': Region(1.10, 0.3, 'temperate forest', 'Rich hollows, ridgetop wind.'),
    'Western Europe': Region(1.00, 0.4, 'temperate forest', 'Maritime, long managed woodland.'),
    'Scandinavia': Region(0.85, 0.5, 'boreal forest', 'Taiga, short summers.'),
    'Mediterranean': Region(0.85, 0.5, 'scrub', 'Dry summers, thin soil.'),
    'East African savanna': Region(0.95, 0.4, 'savanna', 'Open ground, seasonal rain, browsing.'),
    'Japan': Region(1.10, 0.4, 'temperate forest', 'Humid, steep, long seasons.'),
    'Australian bush': Region(0.90, 0.5, 'scrub', 'Poor soil, drought and fire.'),
    'Alpine': Region(0.65, 0.9, 'subalpine', 'Short seasons, snow and wind near the tree line.'),
}

BIOMES: dict[str, Biome] = {
    'temperate forest': Biome(1.00, 1.00, 0.00, 1.00, 'Closed canopy, shaded limbs shed.'),
    'temperate rainforest': Biome(0.85, 0.90, 0.02, 1.25, 'Closed canopy, very tall, little shedding.'),
    'boreal forest': Biome(1.10, 1.10, 0.02, 0.85, 'Narrow crowns, short growth.'),
    'savanna': Biome(0.70, 1.20, -0.02, 0.75, 'Open grown: wide crowns, few shaded limbs.'),
    'scrub': Biome(0.80, 1.40, -0.03, 0.55, 'Low, dense and twisted.'),
    'subalpine': Biome(1.00, 1.50, -0.05, 0.45, 'Krummholz: low, bent and dense.'),
}

#: Named soils and the value of ``nutrients`` each stands for.
NUTRIENT_LEVELS: dict[str, float] = {
    'barren rock': 0.05,
    'poor': 0.25,
    'moderate': 0.6,
    'rich': 0.85,
    'alluvial': 1.0,
}

#: ``nutrients`` at which a species grows as authored.
_AUTHORED_NUTRIENTS = 0.6


@dataclass(frozen=True)
class Environment:
    """The site: ``region``, ``biome`` (empty for the region's own), ``nutrients``
    from 0 to 1, and ``wind`` from 0 to 1 (negative for the region's own)."""

    region: str = 'Temperate default'
    biome: str = ''
    nutrients: float = _AUTHORED_NUTRIENTS
    wind: float = -1.0

    def __post_init__(self) -> None:
        if self.region not in REGIONS:
            raise ValueError('region %r is not one of %s' % (self.region, ', '.join(REGIONS)))
        if self.biome and self.biome not in BIOMES:
            raise ValueError('biome %r is not one of %s' % (self.biome, ', '.join(BIOMES)))
        if not 0.0 <= self.nutrients <= 1.0:
            raise ValueError('nutrients is %r, outside 0 to 1' % (self.nutrients,))
        if self.wind > 1.0:
            raise ValueError('wind is %r, above 1' % (self.wind,))

    @property
    def biome_name(self) -> str:
        """The biome in force: the one named, or the region's own."""
        return self.biome or REGIONS[self.region].biome

    @property
    def wind_exposure(self) -> float:
        """The wind in force, 0 to 1: the one set, or the region's own."""
        return self.wind if self.wind >= 0.0 else REGIONS[self.region].wind

    def to_dict(self) -> dict[str, Any]:
        """The site as JSON-ready values."""
        return dataclasses.asdict(self)

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> Environment:
        """The site a dictionary describes; unknown keys are ignored."""
        names = {f.name for f in dataclasses.fields(cls)}
        return cls(**{k: v for k, v in data.items() if k in names})


def _clamp(**wanted: float) -> dict[str, float]:
    """``wanted`` held inside each parameter's range."""
    limits = controls()
    return {name: min(max(value, limits[name].minimum), limits[name].maximum)
            for name, value in wanted.items()}


#: The least resource per light a site leaves a species: a seedling given less never grows its first shoot, so
#: bare rock stunts a tree and does not stop it.
MINIMUM_ALPHA = 1.1


def resolve(parameters: TreeParameters, site: Environment) -> TreeParameters:
    """``parameters`` as they grow on ``site``; ``parameters`` itself is not changed.

    A site at the authored values (temperate, moderate nutrients) returns the
    species unchanged.
    """
    region = REGIONS[site.region]
    biome = BIOMES[site.biome_name]
    default_biome = BIOMES[REGIONS['Temperate default'].biome]
    # Poor ground costs more than rich ground gains: vigour falls off quickly
    # below the authored level and rises slowly above it.
    deficit = (site.nutrients - _AUTHORED_NUTRIENTS) / _AUTHORED_NUTRIENTS
    vigour = 1.0 + (0.45 * deficit if deficit > 0 else 0.935 * deficit)
    vigour = max(vigour, 0.12) * region.season
    wind = site.wind_exposure - REGIONS['Temperate default'].wind
    stunt = max(0.0, _AUTHORED_NUTRIENTS - site.nutrients) / _AUTHORED_NUTRIENTS
    crooked = biome.wander / default_biome.wander * (1.0 + 1.4 * stunt) * (1.0 + 0.8 * max(wind, 0.0))
    changes = _clamp(
        alpha=max(parameters.alpha * vigour, min(parameters.alpha, MINIMUM_ALPHA)),
        internode_length=parameters.internode_length * biome.height * (1.0 - 0.45 * stunt),
        height_limit=parameters.height_limit * biome.height * (1.0 - 0.5 * stunt),
        max_shoot=round(parameters.max_shoot * min(1.0, (1.0 - 0.5 * stunt) * biome.height ** 0.5)),
        shed_threshold=parameters.shed_threshold * biome.shed,
        noise=parameters.noise * crooked,
        tropism=parameters.tropism + biome.tropism - default_biome.tropism - 0.08 * stunt,
    )
    changes['max_shoot'] = max(1, int(changes['max_shoot']))
    return parameters.changed(**changes)
