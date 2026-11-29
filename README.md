# opengl_trees

A tree growth editor. It grows trees in a light-limited simulation, shows them in four views beside a ruler and a 1.8 m person, and saves them as glTF with the parameters inside so a saved tree can be edited again.

The growth model is the self-organizing tree model of Palubicki et al. (SIGGRAPH 2009), as described in Chema Guerra's "Growing trees" (brashandplucky.com, 2026-10-15). Buds measure light in a voxel grid, light summed to the base becomes a growth resource, and the resource is shared at each branch by the Borchert-Honda rule. [plans/TREE-GROWTH-EDITOR.md](plans/TREE-GROWTH-EDITOR.md) lists what this project adds.

The project makes assets for games. It does not run inside a game, and it changes nothing in OpenGLContext.

## Run

```bash
oglc-trees                                   # an oak
oglc-trees --species "sugar maple" --season autumn
oglc-trees --species pine --seed 4 --trees 5 --region "Canadian Shield" --soil "barren rock"
oglc-trees mytree.glb                        # open a tree saved by the editor
```

Options: `--species`, `--seed`, `--seasons`, `--trees`, `--region`, `--soil`, `--season` (winter, spring, summer, early autumn, autumn, late autumn), `--health` (0 to 1), `--immediate` (grow fully before the first frame) and `--size WIDTH HEIGHT`.

## The window

Four views fill the left of the window: plan, front and left (orthographic, ruled in metres) and a perspective view in examine mode. The panel down the right holds every control and stays up.

- Right drag turns the perspective view. Middle drag pans. The wheel zooms the view under the pointer.
- `v` steps through the view arrangements. `x` gives the last clicked view the whole window.
- Grid and Scale figures switch the grid and the ruler and person off, for judging the tree alone.
- Time of year and Season show the tree in leaf, turning, bare or leafing out. Health makes a tree keep fewer, smaller, yellower leaves. Changing them does not regrow the tree.
- Animate growth adds one season every 0.4 s. + Season adds one.
- Save glTF writes the tree to the file named in the File field. Open reads one.

The tree grows a few seasons a frame inside a 30 ms budget, so a slider drag on a large tree does not stall the window.

## Species

pine, spruce, redwood, oak, linden, acacia, birch, maple, sugar maple, red maple, silver maple, bigleaf maple, Norway maple, Japanese maple.

The maples draw each foliage card as a twig of leaves (Leaves per card), so a crown is dense with a few thousand cards.

A species is a starting point. Every parameter stays editable after choosing it.

## Validation

`oglc-trees-validate` grows each species preset to a reference height and checks its crown width, crown base, branch angle and leaf length against bands taken from published sources, with the page and quotation printed beside each. Photographs to judge the look against are listed with their licences. Measures no source gave a number for are listed as not checked. [plans/VALIDATION.md](plans/VALIDATION.md) has the method and what it found.

## The site

Region, biome, nutrients and wind change how a species grows. Poor ground lowers the resource per light, shortens internodes and shoots, and makes growth crookeder, which gives the stunted, twisted pines of the Canadian Shield. The species itself is not changed. [plans/TREE-GROWTH-EDITOR.md](plans/TREE-GROWTH-EDITOR.md) gives the numbers.

## The saved file

A `.glb` with one node named `tree`. Its mesh has two primitives: bark with a procedural PBR material, and foliage cards with vertex colours and alpha-cut leaf pictures. The document is in the file's `extras.opengl_trees`. [docs/format.md](docs/format.md) describes it.

## From Python

```python
from opengl_trees.document import TreeDocument
from opengl_trees.presets import preset
from opengl_trees.build import grow
from opengl_trees.export import write_tree, read_document

document = TreeDocument(preset("red maple"), seed=7, time_of_year=0.76)
tree = grow(document)
write_tree(tree, "red-maple.glb")
assert read_document("red-maple.glb") == document
```

The growth, mesh and foliage modules import NumPy and Pillow only. `export` and `editor` import OpenGLContext.

## Tests

```bash
pytest
```

The suite includes extreme cases (a 1 season seedling, a 200 season oak, every parameter at both ends of its range) and one run of the editor in an offscreen GL context.
