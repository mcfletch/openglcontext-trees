# The saved file

The editor writes a binary glTF 2.0 file (`.glb`). Any glTF reader draws it. The editor reads the extras to grow the tree again.

## Nodes and meshes

- One node, `tree`.
- One mesh with two primitives: bark, then foliage. A tree with no leaves (a deciduous tree in winter) has bark only.
- Several trees in a stand share the one node and the one mesh.

## Materials

- Bark: metallic-roughness PBR with a base colour map, a metallic-roughness map and a normal map, 256 by 256 and repeating. Texture coordinates run in metres of branch over `bark_tile`. With `twig_darkening` above zero the bark primitive also carries vertex colours that shade branches thinner than 1 cm toward dark brown and leave wood thicker than 5 cm as it is.
- Foliage: a grey leaf atlas of 4 variants side by side (1024 by 256), each a single leaf or a twig of leaves (`leaf_spray`), alpha mode MASK with cutoff 0.5. The colour of each card is its `COLOR_0` vertex colour. Both faces of a card are in the index buffer with the same normals, so the mesh draws with back-face culling on.

## The document

`extras.openglcontext_trees` holds the dictionary that grows the tree.

| Key | Meaning |
|---|---|
| `format` | `openglcontext_trees`. |
| `version` | Layout of this dictionary. The editor refuses a newer one. |
| `generator` | The version of openglcontext-trees that wrote the file. |
| `species` | Name of the preset the parameters began as. A label only. |
| `seed` | The random seed. |
| `trees` | Number of trees in the stand. |
| `spacing` | Mean distance between trees, metres. |
| `time_of_year` | 0 to 1, wrapping. Changes the leaves and not the growth. |
| `health` | 0 (dying) to 1 (well). A sick tree keeps fewer, smaller, yellower leaves. Changes the leaves and not the growth. |
| `environment` | `region`, `biome` (empty for the region's own), `nutrients` (0 to 1) and `wind` (negative for the region's own). |
| `parameters` | Every tree parameter by name. Lengths are metres and angles are degrees. |

A key the reader does not know is dropped and reported. A parameter the file does not mention takes its default.

## Growing it again

The same document grows the same tree, because every random draw comes from the seed. `read_document(path)` returns the `TreeDocument` and `grow(document)` makes the meshes.

The grown tree can differ between versions of openglcontext-trees if the growth model changes. `generator` says which version wrote the file.

## Levels of detail

`oglc-trees-export` writes the tree as a chain: `MSFT_lod` on node 0 (level 0, the tree as above) naming the
coarser levels and an impostor, with `MSFT_screencoverage` in its `extras`. The document is on the file as it
is above. [game-assets.md](game-assets.md) describes the levels.
