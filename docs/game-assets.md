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
  `extras.opengl_trees`, so `read_document` and the editor open a level of detail file as they open any other.
- Its `extensions.MSFT_lod.ids` name the other levels, finest first, ending in the impostor node. The
  coverage list is `extras.MSFT_screencoverage`, and ends in 0 so the last level is never culled.
- Each node's `extras.opengl_trees_lod` holds the level's triangle count and share (or the impostor's views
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

The field scales a tree by its height, so the arrays are one unit tall and the caller gives each instance's
height in metres.

## Limits

- The impostor's lighting is the one it was baked with. A tree lit by a sun at another angle shows the
  baked shading until the level changes.
- A level draws about a third of the leaves of the one before it, larger. A leaf card that stands out from a
  crown at level 0 is merged into its neighbours at level 1.
- The bake needs an offscreen GL context (`egl` on Linux). Where none can be made it raises `ImpostorError`.
- Level 0 has every card of the tree as grown. A tree for a game is grown with fewer (Leaves per twig, Leaf
  spray) or exported with a smaller `--shares` for level 1 onward.
