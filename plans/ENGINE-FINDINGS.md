# Engine findings

Defects and gaps in OpenGLContext found while building the editor. This project does not modify the engine, and works round each one.

## Shadow maps draw a cut-out card as a full quad

Cause: `OpenGLContext/shaders/shadow_depth.frag` is an empty fragment stage, so a leaf card with alpha mode MASK writes depth over its whole quad. The instanced vegetation path has its own depth shader (`veg_depth.frag`) that discards below alpha 0.33, but the general path has none.

Effect: a crown of cut-out leaves shades the ground as solid slabs, much darker than leaves are.

Workaround here: leaf cards cast no shadow. `canopy.py` works out a soft ground shadow from the card positions and areas, and the editor draws it as a blended quad.

Fix: alpha-test the base colour texture in the depth pass for MASK materials.

## Blended geometry does not appear with order-independent transparency in a multi-view window

Cause: not found. A blended quad draws when `orderIndependentTransparency` is False and does not draw when it is True (the default), in a context with four views.

Workaround here: the editor sets `orderIndependentTransparency=False`.

Next: reproduce with one view to find whether the multi-view path or the OIT composite drops it.

## Views cannot leave room for a docked panel

Cause: `ViewLayout.arrange(width, height)` places views over the whole window. A named arrangement has no margin.

Workaround here: the editor gives each layout an arrangement function (`editor/dock.py`) that subtracts the panel width. The view chrome draws no splitters for a function arrangement, so the panes cannot be resized by dragging.

Fix: a reserved-edge setting on `ViewLayout` that the named arrangements respect, and splitters that use it.

## Examine camera needs placing by hand

`MultiViewContext` frames the orthographic views from `sceneBox()` and leaves the window camera where it was. The editor places the perspective camera with `viewer.framing.look_from`. A `frameViews` that also places the window camera would remove the call.

## A vegetation field chooses what to draw by scanning every tree

A world's forest is a table that `TilesTerrain` mounts whole (230 000 trees in 0.05 s), so every tree is resident, and `VegetationField.update` runs on the render thread and reads all of it each time the camera has moved or turned enough to choose again: `InstancedMeshLOD.compute_pending` for the near trees and `_cards_in_view` with the instance rows for each species' cards. For 230 000 trees that is 6 to 8 ms without a view matrix and 18 to 24 ms with one (`oglc-trees-forest --benchmark`, four such frames in 120 at a walking pace), a frame in which a 60 fps game misses its time. The cost is linear in the trees, so a million-tree forest would be about 80 ms.

Workaround here: none; the benchmark reports it.

Fix: a spatial grid over the trees so a choice reads the cells near the camera and the cells in the view, or the choice made on a worker thread as `BackgroundCompute` does for ground cover.
