# Generating trees from the command line

Nothing about growing a tree needs the [editor](gui.md). `oglc-trees-grow` grows a tree from a species and any parameters, writes the `.glb` the editor saves and, if asked, a picture of the tree, all without opening a window.

```bash
oglc-trees-grow --species oak --seasons 70 --out oak.glb
oglc-trees-grow --species "sugar maple" --season autumn --picture maple.png
oglc-trees-grow --species pine --seed 4 --soil "barren rock" --set apical_control=0.6 --out pine.glb --picture pine.png
oglc-trees-grow oak.glb --seasons 100 --out oak100.glb      # grow a saved tree on
oglc-trees-grow --species oak --parameters                  # every parameter, with the oak's values
```

It prints what was grown and what was written:

```text
70 seasons: 24.2 m tall, crown 24.6 m across, trunk 1.27 m across at the base
8442 live branches (1483 drawn), 20762 bark and 185400 leaf triangles
wrote oak.glb
```

With neither `--out` nor `--picture` the tree is written to `<species>.glb`; with only `--picture` nothing but the picture is.

## The tree

The tree starts from a species preset (or from a `.glb` the editor or this command saved) and the options change it, in the order they are listed here.

| Option | Effect |
|---|---|
| `FILE.glb` | Start from a tree that was saved: its parameters, site, seed and time of year. The other options change what it carries. |
| `--species NAME` | The preset to start from (default oak): pine, spruce, redwood, oak, linden, acacia, birch, sugar maple, red maple, silver maple, bigleaf maple, Norway maple, Japanese maple. Quote a name with a space. |
| `--seasons N` | How many growing seasons to simulate, 1 to 300. A season is about a year. |
| `--set NAME=VALUE` | Set a [tree parameter](parameters.md) by name. Repeat it for more. A number is read as a number, a whole number as a whole number and a choice as its word (`--set leaf_type=oak`). A name that is not a parameter is refused with the nearest names. |
| `--seed N` | The random seed. The same seed and parameters grow the same tree. |
| `--trees N` | Grow this many trees together, which share the light. |
| `--region NAME`, `--soil NAME` | The site: a climate (Temperate default, Canadian Shield, Pacific Northwest, Great Lakes, Appalachia, Western Europe, Scandinavia, Mediterranean, East African savanna, Japan, Australian bush, Alpine) and how rich the ground is (barren rock, poor, moderate, rich, alluvial). |
| `--season NAME` | The time of year the tree is shown and saved at: winter, spring, summer, early autumn, autumn, late autumn. It changes the leaves and not the tree. |
| `--health X` | 0 (dying) to 1 (well, the default). |

The same options start the editor, `oglc-trees-export` and the other commands, so a tree that looks right in the editor is grown again by the command line that names the same options.

## What is written

| Option | Effect |
|---|---|
| `--out FILE.glb` | The `.glb`: the tree as meshes any glTF reader draws, with the parameters, site and seed stored inside so it can be opened again in the editor or grown on with this command. See [The saved file](format.md). |
| `--picture FILE` | A picture of the tree from the side, standing on grass under a sky, with a scale bar. A `.png` or `.jpg` by its name. |
| `--picture-size PIXELS` | The height of the picture (default 640). |
| `--elevation DEGREES` | How far above the horizon the picture looks from (default 8). |
| `--no-scale` | Leave the scale bar out. |

The picture is drawn by an offscreen engine context, the one that bakes [impostors](game-assets.md): it needs no window or display, but it does need a GL context the engine can make offscreen. On a machine with no GPU, Mesa's software rasteriser makes one: set `LIBGL_ALWAYS_SOFTWARE=1`. A tree with no `--picture` needs no GL at all.

## Listing the parameters

```bash
oglc-trees-grow --parameters                  # the oak's, as aligned text
oglc-trees-grow --species pine --parameters   # the pine's
oglc-trees-grow --parameters --markdown       # the text of parameters.md
```

`--parameters` writes the starting tree's value of every parameter, its range and its meaning, grouped as the editor panel groups them, and stops. [parameters.md](parameters.md) is that list for the defaults, with what each species preset changes.

## Game assets and checks

| Command | What it does |
|---|---|
| `oglc-trees-export` | Writes a tree as a chain of levels of detail ending in an impostor, one `.glb`; `--vegetation` also writes the species files of the engine's vegetation field. It takes the options above. See [Trees as game assets](game-assets.md). `--no-impostor` skips the part that needs GL. |
| `oglc-trees-lod` | Stands one tree at every distance down a field to walk, to see each level of detail switch. |
| `oglc-trees-forest` | Bakes hundreds of thousands of grown trees as a tiled world, mounts it and times a walk through it. |
| `oglc-trees-validate` | Grows each species preset to a reference height and checks it against the bands taken from published sources and photographs. |
| `oglc-trees-gallery` | Draws the pictures of [the gallery](gallery.md) from the command lines in `gallery.json`. |

## Many trees

A shell loop makes a set:

```bash
for species in oak "sugar maple" birch; do
    oglc-trees-grow --species "$species" --seasons 40 --out "$species.glb" --picture "$species.png"
done

for seed in 1 2 3 4 5 6; do
    oglc-trees-grow --species oak --seed $seed --set limb_variation=0.6 --picture "oak-$seed.png"
done
```

Each run exits with 0 when it wrote what it was asked to and 1 with a line on standard error when it did not: an unknown parameter, a value outside its range, a file that is no tree, or no offscreen context for a picture.

## From Python

The command is a thin wrapper over a few calls:

```python
from openglcontext_trees.build import grow
from openglcontext_trees.document import TreeDocument
from openglcontext_trees.export import write_tree
from openglcontext_trees.parameters import parse_assignments
from openglcontext_trees.picture import tree_picture
from openglcontext_trees.presets import preset

parameters = parse_assignments(preset("oak"), ["seasons=70", "apical_control=0.6"])
tree = grow(TreeDocument(parameters, seed=7, species="oak"))
write_tree(tree, "oak.glb")
tree_picture(tree, 640).save("oak.png")
```

`parameters.changed(apical_control=0.6)` makes the same change with Python values, and `TreeDocument` also takes a site (`Environment`), a number of trees, a time of year and a health.
