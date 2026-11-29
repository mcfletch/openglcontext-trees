# Level of detail and game-engine assets

**Status:** steps 1 to 5 landed, 2026-11-29. Aim: a tree saved from the editor is a game
asset. Its full mesh is drawn only when the viewer is next to the tree, a few
cheaper meshes take over as it recedes, and a picture of it takes over beyond
those.

## What the engine already provides

- `MSFT_lod`: a node's coarser levels, chosen by `MSFT_screencoverage` (the
  share of the window's height the object covers). `GLTFWriter.add_lod` writes
  a chain; the loader builds a `ScreenCoverageLOD`.
- Octahedral impostors: a material with `octahedralViews` and `octahedralHemi`
  in its `extras` (`UnlitMaterial` or `PhysicalMaterial` fields of the same
  names) on a card the shader turns to the viewer. `OpenGLContext.scenegraph.octahedral`
  lays the views out. The editor's Blender baker makes the atlas; nothing in
  Python does.
- `OpenGLContext_editor.meshlod.build_chain` decimates a mesh. Decimating a
  tree's leaf cards removes the leaves' alpha-cut shape and not their number, so
  the levels here are made from the skeleton instead.

## Levels

| Level | Wood | Leaf cards | Drawn from |
|---|---|---|---|
| 0 | the tree as grown | as grown | 0.60 of the window's height |
| 1 | branches thinner than a radius chosen to leave 30% of the triangles | the same number of leaves on the new twig ends, in fewer, larger cards | 0.25 |
| 2 | 10% of the triangles, 4 sides | a sixth of the cards, larger | 0.10 |
| 3 | an octahedral impostor, 8 by 8 views of the hemisphere | - | 0 |

Level 0 is the finest: a reader that does not know `MSFT_lod` draws it. The
coverage figures are arguments of the exporter.

## Steps

1. `lod.py`: levels from a grown tree, no GL. Pruning by radius keeps every
   parent, because a parent is at least as thick as its children. Foliage is
   rebuilt on the new twig tips with the card count and size that keep the
   crown's leaf area.
2. `impostor.py`: the atlas, baked by rendering the tree through an offscreen
   engine context with an orthographic camera at each octahedral direction, the
   alpha from the depth buffer and the colour bled into the empty texels.
3. `export.py`: the chain as one `.glb`, with the coarse levels inside and
   `MSFT_screencoverage`; `oglc-trees-export`.
4. Editor: a Save LOD glTF button and a level selector for looking at each
   level with its triangle count.
5. `TreeSpecies` files for the engine's `VegetationField`: the near mesh as
   `.npz`, the two textures and a front card, for forests drawn by instancing.

## Decisions

- The levels come from the skeleton and not from decimation, so the crown keeps
  its leaf area and the branching stays a tree's.
- An impostor shows the lighting it was baked with, from above and from the viewer
  in each view; the card is unlit.
- The atlas is the hemisphere only: a tree stands on the ground.

## What landed

- A forest of 230 000 trees (`forest.py`, `oglc-trees-forest`) is the scale to test at, as the forest demo's is, and through the demo's own path: `VegetationLayer` baked beside a tileset, mounted by `TilesTerrain`. The
  near mesh of a species has a triangle budget (`level_within`, 8 000 by default); the 5 to 8 ms frame and the
  20 ms choice are in docs/game-assets.md.
- `lod.py`, `impostor.py`, `export.py` (`write_tree_lod`), `export_cli.py` (`oglc-trees-export`), `species.py`
  (`--vegetation`), `lod_demo.py` (`oglc-trees-lod`), the editor's Level of detail list and Save LOD.
- A chain chooses its level for where it stands, so each copy in a scene is its own scene from one decode.
- A bake in a program run with `OPENGLCONTEXT_AUTO_EXIT_FRAMES` drew its frames and the process left at the
  limit; the bake context does not take the limit.
- The impostor card's texture coordinates are upside down in the order the engine's own test builds them: the
  picture's first row is `v = 0`.

## Open

- The impostor's baked lighting is fixed; a tree lit by a sun from another side shows the baked shading.
- Stands of several trees get one chain for the stand and one impostor.
- A level 0 of 200 000 triangles is a hero tree; a game tree needs fewer leaf cards from the parameters.
- `VegetationField.update` over 230 000 trees takes 18 to 24 ms when the camera has moved far enough to choose again.
- Coverage figures are fixed numbers. Measured thresholds from rendered pop, as
  `OpenGLContext_editor.meshlod.measure_chain` makes them, would place each switch where it is least seen.
