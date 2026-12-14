# Trees as game assets

A tree saved with Save glTF is one mesh at full detail, which is 50 000 to 400 000 triangles for a grown
tree. A game draws that near the tree and something cheaper everywhere else. `oglc-trees-export` writes the
cheaper versions into the same file.

```bash
oglc-trees-export --species oak --out oak_lod.glb
oglc-trees-export mytree.glb --views 4 --tile 32          # a smaller atlas, from a saved tree
oglc-trees-export --species pine --no-impostor            # meshes only
oglc-trees-export --species oak --vegetation forest/      # also the species files for a vegetation field
oglc-trees-lod --species oak                              # walk a field of one tree at every distance
```

The Save LOD button in the editor writes the same file beside the one named in the File field, with `_lod`
before the extension. The Level of detail list shows each level on the stage, with its triangle count in the
status line.

## The levels

| Level | Branches | Leaf cards | Triangles | Drawn when the tree covers |
|---|---|---|---|---|
| 0 | as grown | as grown | all | 0.60 of the window's height or more |
| 1 | the thickest 30% of the triangles, 5-sided | merged into 30% as many | 30% | 0.25 up to 0.60 |
| 2 | the thickest 10%, 4-sided | merged into 10% as many | 10% | 0.10 up to 0.25 |
| impostor | none | a picture | 2 | below 0.10 |

For a 13 m oak in a 60 degree view, level 0 is drawn within about 19 m, level 1 to 45 m, level 2 to 113 m and
the impostor beyond. `--shares` and `--coverage` change the table; `oglc-trees-lod` prints the distances it
gives for the tree it grows.

A coarser level is made from the tree's skeleton and not by decimating the meshes. The thinnest branches are
dropped, keeping the highest metamer and the widest in each of twelve compass sectors so the outline is the
tree's. Leaf cards are merged by the cell of a grid they fall in: the cards of a cell become one at their mean
position and lean, in their mean colour, as large as their combined area less the overlap among them. The crown
keeps its leaf area and its outline, and `Skeleton.masked` is the only change to the data structures.

## The impostor

An octahedral impostor is one picture of the tree for each of a grid of directions over the hemisphere above
it, in one square texture. A card faces the viewer and shows the picture for the direction it is seen from. The
engine reads it from the material's `extras`:

```json
"extras": {"octahedralViews": 8, "octahedralHemi": true}
```

The views are drawn by an offscreen OpenGLContext context, nearly orthographic (a 3 degree lens far away), at
8 times the size of a tile and averaged down. At a tile's own size a leaf is a pixel, and the texture filter
that shrinks a leaf card removes its alpha. A tile's alpha is the share of its samples the tree covers, read
from the depth buffer, and its colour is the average over the covered ones, carried into the empty texels so a
texture filter never mixes the background in. Each view is lit from above and from the viewer.

The shader moves a card up the picture and not up the world, so in a view from above the same rise moves it
sideways. The card is placed `rise` metres up the picture from the tree's origin and is as wide as the farthest
the tree reaches from that point in any of the views; the exporter tries 24 rises and keeps the one that gives
the smallest card.

`--views` is the number along each side of the atlas (default 8) and `--tile` the pixels along each side of a
view (default 64, so a 512 pixel atlas). The bake of the default atlas takes a few seconds on a software
rasteriser.

The atlas shows the lighting it was baked with and the card is unlit. It holds the hemisphere only, for a tree
that stands on the ground. A stand of several trees is one chain, and the impostor shows the stand.

## The file

A `.glb` whose first node carries `MSFT_lod`:

- Node 0 is level 0, a mesh of bark and foliage primitives with the tree's document in the file's
  `extras.openglcontext_trees`, so `read_document` and the editor open a level of detail file as they open any other.
- Its `extensions.MSFT_lod.ids` name the other levels, finest first, ending in the impostor node. The
  coverage list is `extras.MSFT_screencoverage`, and ends in 0 so the last level is never culled.
- Each node's `extras.openglcontext_trees_lod` holds the level's triangle count and share (or the impostor's views
  and radius).

A reader that does not know `MSFT_lod` draws level 0. `--sidecars` writes the levels except the two coarsest
into `<name>.lodN.bin` beside the file, which the engine's `LODAsset` reads when it needs them.

OpenGLContext loads the chain as a `ScreenCoverageLOD`. A chain chooses its level for where it stands, so each
copy of a tree in a scene is a separate scene from `load_gltf(document=...)`, which shares one decode among
them, and not one node under several parents.

## Species files for a vegetation field

`--vegetation DIRECTORY` writes the tree as a `TreeSpecies` of the engine's `VegetationField`, which draws a
forest by instancing, trees near as meshes and far as cards:

| File | Holds |
|---|---|
| `<name>.npz` | the bark and the leaf cards as arrays `oP oN oU oI` and `bP bN bU bI`, one unit tall |
| `<name>_bark.png`, `<name>_leaf.png` | the textures; the leaf picture is painted in the tree's leaf colour, since the field's meshes carry none |
| `<name>_card.png` | the tree from 8 degrees above the horizon, cropped to its outline |
| `<name>.json` | the species, with `cardWidth` the card's width over its height |

The leaf and card pictures have the colour of the tree in their transparent texels (`impostor.bleed_picture`), so a texture
filter blends a leaf's edge with leaf colour and a distant card does not darken.

The field scales a tree by its height, so the arrays are one unit tall and the caller gives each instance's
height in metres.

`species.write_level(tree, level, path)` writes any `LodLevel` (from `lod_levels` or `level_within`) as such an `.npz`, so a
game that draws several levels of one tree keeps one file for each, all divided by the same `tree_height(tree)`.
`level_within(tree, triangles, sides, outline_sectors)` always keeps the highest branch tip and the widest branch in each of
`outline_sectors` compass sectors (12 by default) with the wood that joins them to the trunk; a level of about a thousand
triangles takes 2 sectors, which is what lowers the wood's share to a few hundred triangles.

## A forest of hundreds of thousands

The `MSFT_lod` chain is for trees placed one by one: each copy is its own scene that chooses its own level, so
a scene of 100 000 of them is 100 000 scenes. A forest of that size is a world, as the forest demo's is: a 3D
Tiles tileset that streams its tiles on demand, with the trees in a table beside it
(`OpenGLContext_editor.bake.vegetation.VegetationLayer`) and the species' files copied in. The tiles stream; the
table does not, because what a tree is drawn as depends on its distance from the camera and not on the tile it
stands in. `TilesTerrain` mounts the table whole as a `VegetationField`, which draws the trees within the near
radius (about 50 m) as one instanced mesh each and the rest as cards chosen against the view.

`oglc-trees-forest` grows the trees, writes the species, bakes such a world with the editor's baker, mounts it as the
engine does and walks a camera across it:

```bash
oglc-trees-forest --species "sugar maple" --count 230000                    # walk it
oglc-trees-forest --species "sugar maple" --count 230000 --benchmark 120    # offscreen: what a frame and a selection cost
oglc-trees-forest --species oak --count 230000 --spacing 7 --near-triangles 24000 --world oakwood/ --bake-only
```

`--world DIRECTORY` keeps the baked world (`tileset.json`, `trees.npz` and `trees/`), 8 MB for 230 000 trees, which
a game mounts with `TilesTerrain` beside its own terrain tiles. The trees are one tree grown from `--variants` seeds
(6 by default), each written as a species whose near mesh has `--near-triangles` triangles (8 000 by default),
scattered on a jittered grid `--spacing` metres apart with heights within 20% of the grown tree's. The near mesh is
the level of the tree with that many triangles, spent 30% on wood and 70% on leaf cards. The command needs
`OpenGLContext-editor` (`pip install openglcontext-trees[forest]`).

Measured on a Radeon 8060S at 960 by 540, 230 000 trees, 120 frames of a walk at 6 m/s:

| Spacing | Near triangles | Near trees | Cards drawn | Frame median / p95 | Memory |
|---|---|---|---|---|---|
| 14 m | 8 000 | 108 | 103 073 | 5.1 / 9.3 ms | 668 MB |
| 14 m | 60 000 | 108 | 103 073 | 4.8 / 7.3 ms | 736 MB |
| 7 m | 8 000 | 415 | 229 279 | 4.6 / 6.4 ms | 648 MB |
| 7 m | 60 000 | 415 | 229 279 | 7.8 / 10.3 ms | 790 MB |

Mounting the baked world takes 0.05 s. Choosing what to draw takes 0.1 ms in the median frame and 18 to 24 ms in
the four frames of 120 where the camera has moved far enough to choose again. Baking takes about 25 seconds, most
of it growing the 6 trees and baking their cards. The tests bake, mount and choose from 300 000 trees in
`tests/test_forest.py`.

## Limits

- The impostor's lighting is the one it was baked with. A tree lit by a sun at another angle shows the
  baked shading until the level changes.
- A level draws about a third of the leaves of the one before it, larger. A leaf card that stands out from a
  crown at level 0 is merged into its neighbours at level 1.
- The bake needs an offscreen GL context (`egl` on Linux). Where none can be made it raises `ImpostorError`.
- The field chooses what to draw on the render thread, and a choice over 230 000 trees takes about 20 ms, a
  frame in which a 60 fps game misses its time. See plans/ENGINE-FINDINGS.md.
- Level 0 has every card of the tree as grown. A tree for a game is grown with fewer (Leaves per twig, Leaf
  spray) or exported with a smaller `--shares` for level 1 onward.
