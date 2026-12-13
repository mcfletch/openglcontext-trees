# openglcontext-trees

A tree growth editor. It grows trees in a light-limited simulation, shows them in four views beside a ruler and a 1.8 m person, and saves them as glTF with the parameters inside so a saved tree can be edited again.

The growth model is the self-organizing tree model of Palubicki et al. (SIGGRAPH 2009), as described in Chema Guerra's "Growing trees" (brashandplucky.com, 2026-10-15). Buds measure light in a voxel grid, light summed to the base becomes a growth resource, and the resource is shared at each branch by the Borchert-Honda rule. [plans/TREE-GROWTH-EDITOR.md](plans/TREE-GROWTH-EDITOR.md) lists what this project adds.

The project makes assets for games. It does not run inside a game, and it changes nothing in OpenGLContext.

## Documentation

- [docs/gui.md](docs/gui.md) - the editor: the views, every control in the panel and what each does.
- [docs/command-line.md](docs/command-line.md) - growing, saving and drawing trees without a window, and the other commands.
- [docs/parameters.md](docs/parameters.md) - every tree parameter: name, default, range, meaning, and the values of each species.
- [docs/gallery.md](docs/gallery.md) - every species, an oak at four ages, the seasons, the effect of single parameters and of the site, each with the command line that grew it.
- [docs/format.md](docs/format.md) - the saved file; [docs/game-assets.md](docs/game-assets.md) - levels of detail, impostors, species files and forests.

## Run

```bash
oglc-trees                                   # an oak
oglc-trees --species "sugar maple" --season autumn
oglc-trees --species pine --seed 4 --trees 5 --region "Canadian Shield" --soil "barren rock"
oglc-trees mytree.glb                        # open a tree saved by the editor
oglc-trees-grow --species oak --seasons 70 --set apical_control=0.6 --out oak.glb --picture oak.png   # no window
oglc-trees-export --species oak --out oak_lod.glb   # a game asset: levels of detail and an impostor
oglc-trees-lod --species oak                 # walk a field of one tree at every distance
oglc-trees-forest --species "sugar maple" --count 230000 --benchmark 120   # a forest of 230 000 trees, timed
```

Options: `--species`, `--seed`, `--seasons`, `--trees`, `--region`, `--soil`, `--season` (winter, spring, summer, early autumn, autumn, late autumn), `--health` (0 to 1) and `--set NAME=VALUE` for any tree parameter, on every command; the editor adds `--immediate` (grow fully before the first frame) and `--size WIDTH HEIGHT`. [docs/command-line.md](docs/command-line.md) has them with the others.

## The window

Four views (top, front, left and a perspective view) fill the left of the window beside a ruler and a 1.8 m person; the panel down the right holds every control. Right drag turns the perspective view, the wheel zooms, `v` steps through the arrangements of the views and `x` gives one the whole window. Changing a parameter, the site or the seed regrows the tree in front of you; Time of year and Health change only its leaves. [docs/gui.md](docs/gui.md) describes every control.

## Species

pine, spruce, redwood, oak, linden, acacia, birch, sugar maple, red maple, silver maple, bigleaf maple, Norway maple, Japanese maple.

The maples draw each foliage card as a twig of leaves (Leaves per card), so a crown is dense with a few thousand cards.

A species is a starting point. Every parameter stays editable after choosing it.

## Validation

`oglc-trees-validate` grows each species preset to a reference height and checks its crown width, crown base, branch angle and leaf length against bands taken from published sources, with the page and quotation printed beside each. Photographs to judge the look against are listed with their licences. Measures no source gave a number for are listed as not checked. [plans/VALIDATION.md](plans/VALIDATION.md) has the method and what it found.

## The site

Region, biome, nutrients and wind change how a species grows. Poor ground lowers the resource per light, shortens internodes and shoots, and makes growth crookeder, which gives the stunted, twisted pines of the Canadian Shield. The species itself is not changed. [plans/TREE-GROWTH-EDITOR.md](plans/TREE-GROWTH-EDITOR.md) gives the numbers.

## Game assets

`oglc-trees-export` writes a tree as a chain of levels of detail ending in an octahedral impostor, a picture of the tree from each of 64 directions, as one `MSFT_lod` `.glb`. The finest level is drawn only when the tree covers 0.6 of the window's height. `--vegetation DIRECTORY` also writes the files of a species for the engine's `VegetationField`. `oglc-trees-lod` stands the chain at every distance down a field to walk, and `oglc-trees-forest` bakes hundreds of thousands of grown trees as a world, as the forest demo's is, mounts it and times a walk through it (`pip install openglcontext-trees[forest]`). [docs/game-assets.md](docs/game-assets.md) has the levels, the file and the limits.

## The saved file

A `.glb` with one node named `tree`. Its mesh has two primitives: bark with a procedural PBR material, and foliage cards with vertex colours and alpha-cut leaf pictures. The document is in the file's `extras.openglcontext_trees`. [docs/format.md](docs/format.md) describes it.

## From Python

```python
from openglcontext_trees.document import TreeDocument
from openglcontext_trees.presets import preset
from openglcontext_trees.build import grow
from openglcontext_trees.export import write_tree, read_document

document = TreeDocument(preset("red maple"), seed=7, time_of_year=0.76)
tree = grow(document)
write_tree(tree, "red-maple.glb")
assert read_document("red-maple.glb") == document
```

The growth, mesh, foliage and level of detail (`lod`) modules import NumPy and Pillow only. `export`, `drawables`, `impostor`, `species`, `lod_demo` and `editor` import OpenGLContext; the impostor needs an offscreen GL context.

## Tests

```bash
pytest
```

The suite includes extreme cases (a 1 season seedling, a 200 season oak, every parameter at both ends of its range), one run of the editor and one of the field of trees in an offscreen GL context, and the bake of an impostor atlas.
