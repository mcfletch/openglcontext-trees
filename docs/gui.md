# The editor

`oglc-trees` opens the tree editor: a window of four views of one tree, and a panel of controls down the right. Everything the window does is also available without it, from the [command line](command-line.md), and every slider in the panel is a [tree parameter](parameters.md).

```bash
oglc-trees                                   # an oak
oglc-trees --species "sugar maple" --season autumn
oglc-trees --species pine --seed 4 --trees 5 --region "Canadian Shield" --soil "barren rock"
oglc-trees --species oak --set trunk_height=9 --immediate
oglc-trees mytree.glb                        # carry on with a tree the editor saved
```

The options are those of [`oglc-trees-grow`](command-line.md), with `--immediate` (grow the whole tree before the first frame instead of over several) and `--size WIDTH HEIGHT` (the window's size in pixels).

![The editor](images/editor.jpg)

The editor on a 70 season oak: top, front, left and perspective views, and the panel.

## The views

Four views fill the left of the window: top (the plan, from above), front and left, all orthographic and ruled in metres, and a perspective view that turns about the tree. A ruler marked in metres and a person 1.8 m tall stand beside the tree to say how big it is. The tree is lit by a sun and stands on soil; the ground under the crown is shaded by a picture worked out from where the leaves are.

| Input | Effect |
|---|---|
| right drag | turns the perspective view; pans an orthographic one |
| middle drag | pans the view under the pointer |
| wheel | zooms the view under the pointer |
| `v` | steps through the arrangements of the views |
| `x` | gives the view last clicked the whole window, and back |
| `f2` | saves a screenshot |

Each view has a small menu at its corner to change what it shows and a button to give it the whole window.

## The panel

The panel holds every control and stays up. It has a block of controls about the tree as a whole, two rows of buttons and the file name, and then one section for each group of parameters. Hold the pointer over a slider for what it does.

The tree is grown a few seasons a frame inside a 30 ms budget, so dragging a slider on a large tree does not stall the window; the status line under the file name says what is happening. A change that regrows the tree (nearly all of them) starts the growth again from the first season; the views show it growing back.

### The tree as a whole

| Control | What it does | Regrows |
|---|---|---|
| Species | Replaces every parameter with a species preset's. The site, seed and count stay. | yes |
| Season | Shows the tree at winter, spring, summer, early autumn, autumn or late autumn, by setting Time of year. | no |
| Time of year | 0 to 1 through the year: the leaves open, fill, turn and fall. Winter is 0, spring 0.14, summer 0.42, early autumn 0.66, autumn 0.76, late autumn 0.86. | no |
| Health | 0 (dying) to 1 (well). A tree in poor health keeps fewer, smaller, yellower leaves. | no |
| Level of detail | Shows the tree as the full mesh or as one of the coarser levels a [game asset](game-assets.md) is made of, and the status line lists each level's triangles. | no |
| Region | A climate: its growing season and its exposure to wind. | yes |
| Biome | The vegetation the climate supports, which sets how readily shaded limbs go and how crooked the growth is. `region default` takes the region's own. | yes |
| Soil | How rich the ground is: barren rock, poor, moderate, rich or alluvial. It reads `custom` when Nutrients is between them. | yes |
| Nutrients | 0 (bare rock) to 1 (deep alluvial soil). Poor ground lowers the resource per light, shortens the internodes and shoots and makes growth crookeder. | yes |
| Wind exposure | 0 to 1. Exposure makes growth crookeder. | yes |
| Trees | How many trees to grow together, 1 to 9. Trees planted together share the light and shade each other. | yes |
| Spacing | How far apart they are planted, metres. | yes |
| Seed | The random seed. The same seed and parameters always grow the same tree. | yes |
| Animate growth | Adds one season every 0.4 seconds, so the tree can be watched growing. | |
| Grid | Switches the grid on the views. | |
| Scale figures | Switches the ruler and the person beside the tree. Both off shows the tree alone. | |

The site (region, biome, nutrients and wind) is applied to a copy of the species' parameters when the tree is grown, so the species itself stays as authored: a pine on bare rock is the same species as a pine in a river valley.

### The buttons and the file

| Control | What it does |
|---|---|
| + Season | Grows one more season (raises Seasons by one). |
| Open | Reads the `.glb` named in the File field, a tree the editor saved, and grows it again from its parameters. |
| Save LOD | Writes the tree as a chain of levels of detail ending in an octahedral impostor, to the file named with `_lod` before its extension. See [Trees as game assets](game-assets.md). |
| Save glTF | Writes the tree and the parameters, site and seed it was grown from to the file named in the File field. See [The saved file](format.md). |
| File | The name the buttons read and write. It starts as `<species>.glb`, or the file the program was started on. |

### The parameter sections

Below these are the parameters themselves, in sections: Growth, Light, Direction, Branching, Shedding, Girth, Foliage and Mesh. Each is a slider showing its value and unit, except the choices (Phyllotaxis, Leaf type and Leaf habit), which are lists at the top of their section. [parameters.md](parameters.md) lists every one with its name, default, range and meaning, and the values of each species preset.

| Section | What is in it |
|---|---|
| Growth | The simulation: how many seasons, how much resource the light gives, how the leader, the trunk and the side branches share it, how long a shoot is, how fast the tree grows and how much trees and limbs differ, the height and crown it grows toward. |
| Light | The voxel grid that buds measure light in: its cell size, how far a bud's shadow reaches and how dark it is, how far a bud looks for the best-lit space. |
| Direction | What turns a shoot: its own heading, the light, the pull up or down, how flat a limb runs, the random bend. |
| Branching | How buds are arranged (spiral, opposite or whorl), how far a side branch leaves its parent and how many buds a long metamer carries. |
| Shedding | When a branch is shed: for want of light, for standing in the clear trunk, for crowding another limb; and how long a bud waits. |
| Girth | How thick wood is: the pipe model, the thickening with age and how much of it a limb takes. |
| Foliage | The leaf: its kind, size, colour, how many to a twig and where on the tree they grow, and the pads they form. |
| Mesh | The meshes: the sides of a branch tube, the bark texture, the flare of the trunk, which branches are drawn. |

## Saving

Save glTF writes one `.glb`: the tree as meshes any glTF reader draws, with the parameters, site, seed and time of year it was grown from stored inside it, so that Open (or `oglc-trees mytree.glb`) grows the same tree again and every parameter can still be changed. The [file format](format.md) page has the layout.

## What the window is not

The window draws the tree; what a tree is, how it grows and what is saved are the modules beside it (`openglcontext_trees.growth`, `.build`, `.export`), none of which needs a window. Growing, saving and drawing a tree from a script or the shell is described in [Generating trees from the command line](command-line.md).
