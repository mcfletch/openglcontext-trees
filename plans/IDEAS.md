# Ideas

Enhancement ideas with no plan of their own yet. Each line names the idea and the reason.

## Growth

- Shoot length from resource: a bud given `v` metamers grows them at length `v / n` (1 to 2 internodes). The spike clamps this at 2.
- Seasonal growth rate: a short growing season gives smaller `alpha` and shorter shoots, so Alpine and boreal regions grow slower per season and not only smaller in total.
- Epicormic sprouts: a stressed or thinned trunk puts out new shoots from dormant buds. The bud lifetime already keeps old buds alive for 1 to 30 seasons.
- Browsing: a savanna biome removes buds below 2 m.
- Coppice and pollard: cut a tree back at a set height and grow it again. A cut is a shed at a chosen node.
- Fruit and flowers as extra cards on the twig nodes, shown by season.

## Looks

- Leaf pictures with a mid-rib normal map, so cards shade as folded leaves.
- Spray atlases for oak, linden and acacia presets (the maples use them).
- Translucency: a leaf lit from behind should glow. Lifted normals approximate it. A transmission term in the PBR material would do it properly.
- Bark texture per species (plates, ridges, peeling).
- Moss and lichen on the north side.
- Autumn colour that varies by tree within a stand (the same species turning a week apart).
- Snow on winter branches.

## Editor

- Undo and redo for parameter changes.
- Saved variations (a set of seeds for one species) and a contact sheet of them.
- A file dialog. Save and Open take a typed path today.
- A random-species stand button.
- Camera bookmarks for before and after shots.
- Orthographic views with a scale bar in metres drawn as text.

## Output

- A batch command that writes N variants of a species to one glTF for instancing.
- A forest baker that writes a 3D Tiles tileset through OpenGLContext-editor.
- Billboard and octahedral impostors per species.
- KHR_materials_variants for the four seasons, so a game switches the look without swapping meshes.
