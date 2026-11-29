# Fallen wood

Shed limbs and dead trees are removed from the tree today and then forgotten. This plan keeps them, drops them with a short physics run and leaves them on the ground as logs that rot.

Status: planned. Nothing here is built.

## Why

A forest floor of dead wood is part of how a forest looks, and it is the cheapest realism a game can add to a scene of identical-looking trees. Shed limbs also say how old and how crowded a stand is.

## Data to keep

The growth loop already finds every shed branch. `Grove._shed` marks the nodes dead and `Grove.compact` drops them. Before either happens the grove must record, for each shed subtree:

- the season it was shed,
- its parent node and attachment point (world position and direction),
- its metamer positions, radii and lengths (a copy of the rows),
- its tree id.

A `Grove.fallen` list holds these records. Without a limb count cap it would grow without bound, so records past a limit (default 2000 per grove) are dropped oldest first.

## Physics run

Library: pyjoltphysics is the native engine of the workspace, with `omi_physics` as the NumPy reference. Both take rigid bodies, so the run lives outside the growth loop.

1. Convert each fallen record to a rigid body: a chain of capsules along the metamers, or one convex hull of the subtree for large pieces. Mass comes from the volume at wood density 600 kg/m^3 (hardwood) or 450 kg/m^3 (conifer).
2. Build a static ground from the terrain the tree stands on. The editor uses a flat plane.
3. Spawn each body at its attachment point with the velocity of a break (small, away from the trunk) and run 4 to 6 simulated seconds at 60 steps per second.
4. Stop a body once its speed stays under 0.02 m/s for 0.5 s. Leave it at rest.
5. Read back the final transforms.

Open questions:

- Whether branch tips with twigs and leaves need their own convex pieces. Leaves are dropped, so leaf cards are not part of a fallen limb, but twigs add mass and snag on the ground.
- Whether limbs that land on other limbs need the whole fallen set in one world. They do, so the run is one world per grove.

## Logs

A fallen limb becomes a log mesh: the bark tube of its subtree with the foliage removed, plus a cut face at the break.

- Decay stage from 0 (fresh) to 1 (rotten), set by years on the ground and the biome. A log rots faster in a wet biome.
- Decay changes the bark colour (darker, then grey), adds moss on the upper face, thins the radius by up to 15 percent and adds breaks along the length.
- Decay is a vertex colour and a texture blend, so one mesh serves every stage.

## Output

- In the editor: fallen wood as a separate node in the scene, with a switch to hide it.
- In the glTF file: a second node named `fallen_wood` beside `tree`, with the rest transforms. Each log carries OMI_physics_body extras so a game can make them static colliders or loose bodies.
- The document records the fall (seed, seasons on the ground) so the file regrows the same layout.

## Tests

- A dropped limb comes to rest above the ground, not through it.
- The same seed gives the same resting transforms.
- A run with no fallen records returns at once.
- Records past the cap are dropped oldest first.
