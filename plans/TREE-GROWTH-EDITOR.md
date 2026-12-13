# Tree growth editor

An editor that grows trees in a light-limited simulation, shows them in four views with scale references, and saves them as glTF with the generating parameters inside. It produces assets for games. It is not a live component, so none of it moves into the OpenGLContext engine.

## Status

Spike complete (2026-11-29). 379 tests pass. ruff, mypy and oglc-check are clean.

The spike follows Chema Guerra, "Growing trees" (brashandplucky.com, 2026-10-15), which describes the self-organizing model of Palubicki et al. (SIGGRAPH 2009). The article gives the algorithm and almost no numbers. Every default here was tuned by eye against the habit of each species.

## What the spike does

- Grows one tree or a stand of up to 64 sharing one light grid, season by season.
- Meshes bark as tubes and foliage as textured cards.
- Edits every parameter through sliders in a panel docked down the right of the window. The panel is built from the parameter definitions, so a new parameter gets its slider with no interface work.
- Shows four views (plan, front, left, perspective) with the perspective view in examine mode, a ruler marked in metres and a 1.8 m person. The grid and the scale figures each switch off.
- Offers 14 species: pine, spruce, redwood, oak, linden, acacia, birch, a generic maple and six maples (sugar, red, silver, bigleaf, Norway, Japanese).
- Offers 12 foliage kinds, each as a single leaf or as a spray card (a twig of up to 9 leaves standing for a clump): broadleaf, heart, three further maple leaves, oak, compound, three needle kinds and scale.
- Applies a site: 12 regions, 6 biomes, nutrients from bare rock (0) to alluvial soil (1) and a wind exposure.
- Shows the tree at a time of year (see Seasons).
- Saves a `.glb` carrying the document in `extras.openglcontext_trees`. Opening that file grows the same tree again from its seed.

## Model

Each season (`growth.py`):

1. Every bud reads light from a voxel grid. Each metamer shades the cells below it in a pyramid that widens one cell per level and weakens by `shadow_decay` per level.
2. Light sums from the tips to the base of each tree. The base total gives a resource `v = alpha * Q_base`.
3. The Borchert-Honda rule splits the resource at each branch point. `apical_control` (lambda) weights the main axis against the laterals.
4. A bud given at least 1 unit grows `floor(v)` metamers, capped by `max_shoot`. Direction is a weighted sum of the previous direction, the best-lit direction in the bud's perception cone, tropism, a horizontal pull and noise.
5. Side branches whose light per metamer falls below `shed_threshold` are shed after a grace period. Buds older than `bud_lifetime` seasons die.

Girth follows the pipe model (`girth.py`): `r_parent^n` is the sum of `r_child^n` over the children, with every tip at `tip_radius`.

## Where the spike departs from the article

- Age thickening. A branch is at least `tip_radius + girth_rate * age^0.7` thick. A model twig stands for many real ones, so the pipe sum alone gave a 10 m tree a 9 cm trunk. The floor applies to each branch alone and is not carried up the tree, because carrying it made trunks several times too thick. `limb_girth` scales it by that share to the power of the branch's order, so conifer limbs and twigs stay slim beside a full trunk.
- Branch vigor. `lateral_vigor` caps the shoot length of side branches. Without it a conifer in the open spreads as wide as it is tall.
- Random roll. Each side branch starts at a random angle about its axis, and each bud is off its regular azimuth by up to 20 degrees. A divergence of 180 degrees otherwise put every branch in one plane.
- Compaction. Shed metamers leave the arrays once there are 4096 and they outnumber the live ones. The `r^n` they carried stays on the limb they grew from, so live radii do not change. A 200-season oak went from 30 s to 11 s.
- Grid cap. The light grid never exceeds 8 million cells. A smaller `internode_length` or a larger height limit gives larger voxels instead.
- Canopy shadow. See ENGINE-FINDINGS.md. Leaf cards cast no engine shadow, and the editor draws a density-based shadow on the ground.
- Seasons, root flare and vertex-coloured leaves are additions the article does not describe.
- Spray cards. The article draws twig sprays on its cards. A single-leaf card covers about 20 percent of its square, which gave a sugar maple an effective leaf area index near 1.7 against a real 4 to 6 and a see-through crown. The maples use 6-leaf sprays at 0.5 m.
- Foliage lighting. Card normals blend toward a crown ellipsoid lifted toward up by 0.8, because leaves are translucent and a crown's underside is lit through it. Vertex colours use a power of 1.7 and not the display's 2.2 so leaves glow.

## Calibration notes

- Sugar maple reference: a 10 to 11 m open-grown tree has a trunk of 35 to 45 cm, a round crown about as wide as it is tall, and dense foliage from about a quarter of the height up. The preset gives 11 m tall, 11 m wide, trunk 42 cm.
- Known gap: foliage starts at about 45 percent of the height, against 25 percent in a photographed tree. The light grid casts shadow straight down only, so branches under the crown are shaded as if the tree stood in a closed stand, and side light on an open-grown tree is missing. Candidate fix: an open-grown flag that spreads shadow less with depth.
- Parameters that moved crown shape most (sugar maple, 10.5 m): `apical_control` (0.47 gives w/h 1.17, 0.50 gives 0.98, 0.53 gives 0.5), `shadow_depth` (3 against 5 moved the leaf base from 0.57 to 0.24 of the height) and `tropism`. `lateral_vigor` had no effect while resource limited growth.

## Seasons

`time_of_year` runs 0 to 1 and wraps. The tree is bare at 0, leaves open from 0.06 to 0.22, it is in full leaf to 0.60, leaves turn from 0.60 to 0.84 and fall from 0.74 to 0.92.

- Each card has its own random draws, so leaves turn and drop a few at a time and the same leaves drop each time.
- Colour is a vertex colour. The leaf pictures are grey, so a colour or season change redraws no texture.
- Conifers have `leaf_habit = evergreen` and ignore the year.
- `fall_tone` is the autumn colour of each species (sugar maple orange, red maple scarlet, silver maple pale yellow).
- The time of year changes the meshes only. The editor does not regrow the tree.
- `health` (0 to 1) scales the cover to between 35 and 100 percent, the size to between 70 and 100 percent, and yellows the colour toward tone 0.52.

## Layout

- `parameters.py`, `presets.py`, `environment.py`, `seasons.py`, `document.py`: data, no GL, no engine import.
- `voxels.py`, `allocation.py`, `girth.py`, `skeleton.py`, `growth.py`: the simulation. NumPy only.
- `mesh.py`, `foliage.py`, `canopy.py`, `figures.py`, `textures.py`, `build.py`: geometry and pictures.
- `export.py`: glTF through the engine's `GLTFWriter`, and the reader for the embedded document.
- `editor/model.py`, `editor/dock.py`: editor logic with no window, tested directly.
- `editor/panel.py`, `editor/scene.py`, `editor/app.py`: the engine-facing window.

## Dependencies

- Required: numpy, pillow, OpenGLContext with the glTF extra.
- OpenGLContext-editor is not a dependency yet. It becomes one for LOD chains and impostor cards (phase 4).

## Testing

- Unit tests for each module. The editor is also run in a real offscreen context on llvmpipe and its frame inspected.
- Extreme cases: every species at 1 and 2 seasons, a 200-season oak, every parameter at both ends of its range and all at once, stands of 2 to 30 trees at 1 m and 12 m spacing.
- Crown roundness is measured for every species and for divergences of 90, 120 and 180 degrees.

## Roadmap

### Phase 2: stands and the maple forest

- Mixed species in one grove. Parameters become per-tree arrays looked up by tree id.
- Crown shyness: a bud stops growing when another crown is within a set distance.
- Stand layout: placement by density and age, so a forest is not a spiral.
- First test: a maple-heavy forest of the six maples with an understory.

### Phase 3: wind, death and decay

- Wind: prevailing direction bends growth and prunes the windward side (flagged crowns). Exposure already feeds the site.
- Tree death by shading, drought or age, then collapse and rot.
- Fallen limbs and trees as logs: see FALLEN-WOOD.md.

### Phase 4: output for games

- LOD chains and impostor cards through OpenGLContext-editor.
- Instancing-ready export: one tree glb with several LODs, or many variants in one file.
- Sag: branch droop under its own weight, computed after growth and not fed back, as the article does.
- Bark and leaf atlases baked into the file, with tuned mip chains so thin needles do not vanish with distance.

### Phase 5: understory

- Shrubs and saplings grown in the same light grid, with smaller parameter sets.
- Ground cover scattered by light.
