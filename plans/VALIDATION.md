# Validating presets against real trees

A preset is a guess until it is compared with the species it stands for. This plan says how that comparison works, what is checked now, and what is not.

Status: in progress (2026-11-29). 13 of 14 presets have bands. The oak and the sugar maple have photographs supplied for the project as evidence. The generic `maple` preset stands for no one species and is marked unvalidated.

## Method

1. Each species has a reference entry in `src/openglcontext_trees/data/references.json`: bands, the page and quotation behind each band, the measures no source gave a number for, and photographs.
2. `oglc-trees-validate` grows a preset to the entry's reference height, measures the tree and prints each measure against its band. Exit status 1 if any measure is outside.
3. `tests/test_validation.py` runs the same check for every validated preset, so a preset change that leaves a band fails the suite.
4. Photographs are for the eye. A person compares the render (`oglc-trees --species NAME --season autumn`) with the listed photographs. The numbers do not replace that.

Bands come only from published numbers or from a photograph supplied for the project. Where a source gives a landscape spread and a forest height, no ratio is made from them; the measure goes under `unchecked` with the reason.

## Measures

| Measure | What it is | Checked by |
|---|---|---|
| `width_over_height` | Crown width over tree height | paired spread and height from one source |
| `crown_base_fraction` | Height of the lowest twentieth of the leaves over tree height | a photograph, so far |
| `branch_angle` | Mean angle of primary branches to the trunk, degrees | source text turned into degrees (stated in `evidence`) |
| `leaf_length` | One leaf, metres | the leaf length a source gives |
| `trunk_diameter_per_height` | Diameter at 1.3 m over height | no species yet: no source pairs a diameter with a height |
| `leaf_area_index` | Leaf area over ground area under the crown | measured, not banded: no sourced value yet |

## Evidence

The research files are in `src/openglcontext_trees/data/research/`. Each value has a page and a short quotation. The quotations were extracted by a fetch tool and not compared with the page bytes, so check one against its page before citing it.

Missing values (2026-11-29):

- Branch angle in degrees: no fetched page gives one for a maple.
- Diameter paired with height: none for any species.
- Live crown ratio and leaf area index per species: not collected. The agent for them was stopped when the fetches began to prompt for permission.
- Photographs were read as Commons file pages and were not viewed. "Whole tree" and "open-grown" are unverified for each.

## What validation found

- Leaf sizes were 3 to 5 times a published length for oak, linden and birch, and 3 times for pine needles (30 cm against 6 to 13 cm). Each is now inside its band.
- Redwood branches left at 71 degrees against "horizontal to slightly drooping". Now 86.
- Pine and birch crowns were wider than their landscape spread over height allowed.
- A maple with a clean trunk and dense crown needed a new parameter, `crown_base`, and a lighter light-model self-shading (`shadow_depth` 2, `shadow_strength` 0.1, `shadow_decay` 2.5).

## Photographs supplied for the project

- Sugar maple, open-grown, in autumn: crown width over height 0.94, foliage down to a tenth of the height.
- Oak, three states of a 20 year old tree: a healthy pin oak in summer (one straight trunk bare to 16 percent of the height, a dense egg-shaped crown), a sick oak (a slender trunk bare to a third, a sparse yellowed crown) and an oak in winter (a short trunk, a fan of ascending limbs, a very dense tracery of fine twigs).

The sick state is the `health` setting and the winter state is the time of year. The photographs are not kept in the repository: their licence is unknown. Each is described in the reference file.

## Comparison against photographs, 2026-11-29

Each species was rendered in summer beside two photographs of the species (the Commons files named in `references.json`, fetched at 640 pixels wide for viewing and not kept) and, for oak, birch and sugar maple, beside the photographs supplied for the project. Numbers inside a band had passed while the picture was wrong, so a species is not done until its render has been put beside a photograph and looked at.

What the comparison found and changed:

- Oak, sugar maple, red, silver, bigleaf and Norway maple: the twig mesh was a dense hair-ball against bare trees with a few ascending limbs and open sky. Internodes are 0.5 to 0.7 m, `shadow_strength` 0.2 to 0.25, `shed_threshold` 0.4 to 0.6 and `tip_radius` 0.006 to 0.01. The sparse twigs left summer crowns see-through, so `leaves_per_node` rose to 8 to 24 and, for silver maple, `leaf_spray` to 25 with `leaf_size` 0.5.
- The oak `branch_cover` band is 0.20 to 0.45. The earlier 0.30 to 0.65 admitted an oak measuring 0.63 to 0.68 that read as far denser than the winter photographs.
- Acacia drew compound leaflets 7 percent of the card long and 1.8 percent wide, which a pixel filter removed: the crown was bare in summer. Leaflets are 13 and 5 percent, and `leaves_per_node` is 5.
- Birch carried few tiny leaves on pure white twigs. Bark vertex colours from `twig_darkening` shade branches under 1 cm of radius dark brown while the trunk keeps its white texture; the leaves are 12 cards of a 20-leaf spray.
- Linden is a dense egg-shaped dome on a short clear trunk. Its `width_over_height` band reaches 1.15 and `crown_base_fraction` has a band of 0.05 to 0.35, both from the supplied photograph.
- The sugar maple `crown_base_fraction` band reaches 0.40 from a supplied winter photograph.

## Conifers, 2026-11-29

Pine, spruce and redwood were a bare leader with a crown near the foot. Four causes, found by tracing the buds and the branches of one tree season by season:

- Shedding was all or nothing. A branch goes when its light per metamer falls below `shed_threshold`, and the branches of a whole run of seasons crossed that line together: of 120 first-order branches of a spruce, 30 survived, in groups by year of birth. `shed_threshold` is 0.0 for the spruce and 0.05 for the pine, with `crown_base` keeping the lower trunk clear.
- A whorl of five buds at the end of every shoot, limbs included, branched fivefold at every twig. `limb_whorl` is 2 for the pine and spruce, as conifer limbs branch in two ranks.
- Age thickening gave every old metamer the trunk's girth, so twigs had a median radius of 4 cm. `limb_girth` is 0.3, which takes a branch of order k to 0.3 to the power k of the trunk's thickening; `girth_rate` is 0.03 (pine, spruce) and 0.07 (redwood) for trunks of 0.2 to 0.6 m.
- The needle pictures were hairlines that a pixel filter removed at a distance. Spruce and pine needles are 5 to 9 percent of the card wide and the flat redwood fronds 6 percent, with fills of 0.3 to 0.5.

The trunk of a conifer also leaned to 0.7 of its height off plumb, from a persistent random bend that now applies to limbs only.

Open: the spruce crown is 0.65 times as wide as it is tall, which is a young open-grown tree and not the 0.4 of an old one in a stand. The pine crown is thinner and more open than the photographs of white pine. Spruce has 40 000 to 60 000 cards. The redwood's `branch_angle` is its only band.

## Known visual defects

- Silver maple and Japanese maple render as grey or dark twig masses at 10 m or more from the camera. Their leaves are thin-lobed, and at true size they fall under a pixel, where the alpha-tested mips remove them. Candidate fixes: alpha coverage preserving mips in the leaf atlas, or alpha to coverage in the engine.
- Foliage in the lower third is thinner than in photographs of open-grown maples.
- A maple has 20 000 to 70 000 cards. That is too many for a game asset without the LOD chain in phase 4 of TREE-GROWTH-EDITOR.md.

## Collapse by the clear-trunk rule, 2026-11-29

A silver maple at 21 seasons and a bigleaf maple lost nearly all their wood in one season: a trunk with a few tufts, or a crown on a thin pole. The clear-trunk rule shed every side branch starting below `crown_base` of the tree's height, with its whole subtree, and a limb that carries the crown is such a branch. The highest metamer of a silver maple grows from a limb, so the chain that protects the trunk ran along the limb and the limb itself was not protected. One season shed 10 209 of 10 215 metamers.

A side branch that holds a quarter of its tree's live wood (`growth.STEM_SHARE`), or that the highest metamer grows from, is now a stem: the rule does not shed it. `tests/test_growth.py` grows the silver and sugar maple at wind 0.37 for three seeds and holds each season's shed to 70 percent of the wood. The Japanese maple, whose crown is its side branches, and the oak were retuned for the stems that now stay: the Japanese maple has 7 seasons, 2 metamers a shoot, internodes of 0.5 m and `shadow_strength` 0.25, an open layered crown where it had a thicket of 54 000 twigs.

## Silver maple, bigleaf maple, old oak and the Japanese maple, 2026-11-29

- The trunk of a silver maple was torn into ribbons with gaps. Its trunk radius came from a pipe model of tips of 6 mm each, 55 000 of them counting those shed: 1.65 m, with tubes that turned 45 degrees between rings. The maples have a `pipe_exponent` of 2.3 to 2.5, which gives trunks of 0.4 to 1.1 m.
- A stalled leader that a limb overtook was shed with the clear trunk, as it ended below the line. The rule now leaves the trunk's own wood alone.
- Branches stopped at the crown limit in a straight edge: 5 percent of a silver maple's metamers lay within 3 percent of it. A bud's resource now falls to nothing between 0.8 of the height or crown limit and the limit (`TAPER_START`), so shoots shorten toward it; nothing steers a branch back from it. The limits are the size at which vigor is gone and the edge of the light grid. A tree's height is set by them: an oak reaches the limit at 30 seasons as at 100, so a limit that is the real height of the species (oak 30 m, redwood 100 m) is the way to a tall tree.
- `crown_roundness` limits the growth to an ellipsoid and not a cylinder, for the deciduous presets. An old oak filled the whole cylinder of its limits with branches that the age floor drew 10 cm thick: `limb_girth` 0.7 keeps old twigs thin, and the oak at 59 seasons is a round crown of limbs and not a solid mass. It still fills the ellipsoid; `vigor_halflife` slows a tree's growth with age, and a half-life short enough to stop the crown filling collapses it, so no preset sets one.
- Conifer needles read as leaves: the pictures were broad strokes in a mid green. They are fine strokes (8 to 12 pixels of 256 at most) and the conifers are dark, with `leaf_blue` shifting the spruce, pine and redwood toward a blue-green.
- The Japanese maple has red leaves from leafing out, a bare trunk of a fifth of its height and a rounded crown 6 to 7 m tall.
- The generic maple is removed: it looked like no maple.

## Next

- Obtain leaf area index and live crown ratio from government sources (now allowed in the settings), then add bands.
- Pair a diameter with a height for at least the maples.
- Write down what each Commons photograph shows in the reference file; the comparison above looked at them and did not record them.
- Photograph-fit the pine and the other species with the same method as the sugar maple and the oak.
- Health: dieback (dead twigs and bare top branches), which the sick oak photograph also shows.
- An oak's foliage is lobes with open sky between, on the outside of a crown with bare limbs inside. `foliage_light` keeps leaves where the sky shows through the leaves round a twig (`exposure.sky_exposure`: Beer-Lambert along 24 rays, 6 m); `clump_size` and `clump_gaps` set pads on the lit outer twigs. The pads show as lighter and darker masses; the silhouette stays the smooth ellipsoid of the crown limit, since the limbs end at it, and the lobes of the photographs (limbs of unequal length) are not grown.
- An old oak's trunk and limbs. The oak at 70 seasons was 3 to 6 m across at the base, forked at under 1 m and filled its crown with a nest of small branches. Seasons now run nearer to years: `flush` 0.4 is the share of seasons a grove grows in, spread evenly through the run (the others it stands still, and the first always grows), with one metamer a shoot and an internode of 0.4 m. A first version let each bud flush on its own chance; a side bud then sometimes flushed before the terminal bud and took the lead of a seedling, so the trunk crooked at 60 to 70 degrees in nine seeds of ten. Height is 17 m at 50 seasons, 24 at 70 and 30 at 100, the same for every seed. The trunk is the age floor of `girth_rate` 0.009 with `girth_age` 1 (a stem thickens by the same amount each season; the pipe model with exponent 2.5 stays below it): 0.9 m across at 50, 1.3 at 70 and 1.8 at 100. A shadow reaching `shadow_depth` 8 voxels and `shed_limit` 5000 let whole limbs be shed, so a few large limbs stand at each level. `trunk_height` 10 m keeps the clear trunk ahead of the tree's growth (limbs below it, with a 30 percent scatter in the height so the underside of the crown is ragged, are shed while small, and a leader a limb has overtaken goes with them), and `trunk_control` 0.75 gives the trunk below that height a stronger leader than the limbs (`apical_control` 0.6). Over ten seeds the trunk leans at most 0.6 m and first forks at 40 to 56 percent of the height at 50, 70 and 100 seasons. The oak is validated at 20 m, the upper part of the sources' 12 to 21 m and what the preset reaches at about 60 seasons: width over height 0.89 and branch cover 0.34 lie inside the bands the sources and photographs gave (0.7 to 1.4 and 0.2 to 0.45). Only `crown_base_fraction` has a band moved: its 0.1 to 0.4 was measured on 20 year old oaks, and the oak's long clear trunk puts it at 0.52, so the band is 0.1 to 0.6 on the maintainer's description of an old oak.
- Lobes. `limb_variation` 0.45 gives each primary limb a factor on its resource that every bud on it keeps, so limbs differ in length and the crown breaks into pads with sky between. `crown_solidity` is the area of the outline of the leaves over the area of its convex hull (rows from the top to where the crown narrows to a quarter of its width): two photographs of open-grown oaks measure 0.92 and 0.94, the oak at 20 m 0.93, a ball 0.98; its band is 0.88 to 0.97. Sky seen between the left and right edges of the crown, row by row, is 5 to 10 percent in the photographs and 15 to 20 percent in the 70 season oak, and is not a band.
- `growth_variation` 0.08 draws a factor on every shoot length for each tree from the seed, so oaks of one age differ in height (15 to 20 m at 50 seasons, 21 to 28 at 70) and meet the limit by 100. With it and `plagiotropism` 0.4 all six seeds from 1 to 6 hold the width, branch cover and solidity bands at 20 m. The crown limit is 20 m.
- The oak's twigs are 5 mm in radius (`tip_radius` 0.005, from 10 mm): the interior of the 70 and 100 season crowns reads as a fine tracery under green pads and the limbs show through. A pass that shed twigs the leaves had left in the shade, and the buds there, removed about 15 percent of the live metamers of the 100 season oak: the light it let in was taken by new shoots, so the pass was not kept.
- `trunk_flare` 0.5 swells the trunk's mesh toward the ground (radius times 1 plus the flare times e to the minus height over two radii); the radii the pipe model and the validator use are unchanged. The oak's `limb_girth` is 0.72, which keeps branch cover at 0.28 to 0.45 over seeds 1 to 8 at 20 m with limbs thick enough to show through the crown; 0.9 put two of six seeds over 0.45.
- Limbs. Two independent reviews of the renders found the oak a pole under a dome: a flat clipped underside, a slim flared trunk and no hierarchy of thick limbs. The flat underside was the shedding of drooping branches at the exact clear-trunk line (now scattered downward by `LINE_RAGGEDNESS` like the limbs'). The oak carried 16 primary limbs of 0.3 to 0.6 m across stacked along the top 10 m of the trunk; a photograph has three to five. `limb_spacing` 2 m sheds the weaker of two primary limbs on the same side of the trunk (cosine of their horizontal directions above -0.3) that stand closer than that along it: 9 to 10 primaries at 70 seasons, 2 or 3 distinct thick limbs under pads at 50. Spacings of 2.5 m and over (8 limbs, then 5 or 6) narrow the crown below the width band in half of the seeds. `trunk_flare` is 0.9 and `limb_girth` 0.8. Over seeds 1 to 8 at 20 m the oak holds width over height, branch cover and crown solidity in all but one seed each.
- The maintainer's review of the 50 and 100 season renders (2026-11-30): the 50 season oak looked like a dead stump with a few live branches, and the 100 season oak had far too many branches, where a photograph shows a few big limbs leading to clusters of leaves. Four changes:
  - `dead_wood` 0 draws a branch only if a twig that carries leaves grows from it (`foliage.leaf_bearing`, from the leaf shares of the pads, season-independent). A tree no twig of which carries leaves keeps all its wood. The metamers stay in the skeleton for the light and the growth; the bark, the level-of-detail meshes and `branch_cover` use the drawn ones (`GrownTree.wood`).
  - `crown_control` 0.5 is the apical control on the trunk above the clear zone, below the limbs' own, so the limbs overtake the leader and the trunk ends among them as an oak's does and not in a spike. At 0.4 a leader overtaken by one limb left a flat-topped stump carrying one thin limb; `RIVAL_SHARE` keeps the shedding of an overtaken leader to forks below 0.6 of the clear trunk, and the stem that carries the crown (`Grove._leader_path`) is given the girth of a trunk whatever order the branch was. A drawn branch end thicker than four tip radii with nothing drawn beyond it is narrowed (`mesh.tapered_ends`).
  - `trunk_height` 7 m (from 10) gives a 50 season crown of 700 to 2800 live metamers and 7 m of reach where it had 120 to 1400; the clear trunk of an old tree is still `crown_base` 0.4 of its height.
  - `limb_spacing` 2 m, `shed_threshold` 0.22, `limb_girth` 0.85: with the leafless wood not drawn, limbs can be thick and branch cover stays at 0.24 to 0.39 over seeds 1 to 8 (1.0 clogged the crown with wood and put the cover at 0.28 to 0.44).
  Heights are 15 to 20 m at 50 seasons, 21 to 28 at 70 and 28 to 29 at 100; the trunk leans at most 0.7 m and first forks at 37 to 63 percent of the height. Over seeds 1 to 8 at 20 m the oak holds the width, branch cover and solidity bands in all but one seed.
- The pole above the crown of a young oak (2026-11-30): the leader's top 5 m had seven metamers, because an active season adds one metamer of up to twice the 0.4 m internode, so a bud and a limb stood 0.8 m or more apart. Finer metamers (`internode_length` 0.2, `max_shoot` 2) multiplied the live metamers five to tenfold (10 000 at 50 seasons, 65 000 at 70). `buds_by_length` 1 gives a stretched metamer one bud for each internode length it is stretched to: the same heights and about twice the live metamers at 50 seasons, and limbs all the way up the leader. A twig carries leaves only where its share of them is above `LEAF_SHARE_MIN` 0.6 and none below it, so every leaf has a drawn branch; at 100 seasons that leaves 14 000 drawn branches and not 20 000. `crown_base` 0.35 puts the crown base at 0.37 to 0.43 of the height at 20 m, inside the band it had before it was widened, which is restored to 0.1 to 0.4. The oak at 20 m holds the width, branch cover and solidity bands in all eight seeds, and `crown_base_fraction` in seven.
- `branch_support` 3 (on a crown of 5000 leaf-bearing twigs, in proportion to the square root of their number for others) draws a branch only where it leads to that many twigs carrying leaves: the finest chains to a few leaves are left off. Drawn branches at 100 seasons fall from 17 000 to 6 700 (1 500 at 50 seasons are unchanged, 2 500 at 70); branch cover at 20 m is 0.31 to 0.34, width over height 1.0 to 1.16, solidity 0.92 to 0.93 over eight seeds. The 100 season winter view shows limbs with fine twigs only at their ends. With so few branches drawn, `limb_girth` 0.9 makes the limbs thick enough to read as limbs (0.7 left them hair-thin in every independent review); branch cover at 20 m is then 0.39 to 0.43, still inside its 0.2 to 0.45 band, and 1.0 puts it at 0.44 to 0.48.
- Maintainer's review of the 100 season oak (2026-11-30): the branches in the centre of the crown need to drop out, while those at the edge can stay dense, with smaller branches; the 70 season oak is almost right. `branch_support` now sets the number of twigs carrying leaves that a branch at the centre of the crown must lead to (12 for the oak, on a crown of 3000 such twigs and in proportion to their number for another size); the requirement falls to one in the outer shell (`SUPPORT_EDGE` 0.95 of the way out to the ellipsoid of the crown, `SUPPORT_CORE` 0.55 inside), with a smooth change between. A drawn branch is drawn with the whole path from the trunk to it: without that a branch at the edge whose parent in the middle failed the count had no drawn parent, and its tube was drawn from a broken ring as a fan of lines from the foot of the trunk. The oak's branch cover at 20 m is 0.27 to 0.33, width over height 1.0 to 1.16, solidity 0.92 to 0.93 over eight seeds.
- `pyopengl` 4.0.0b2 in the working tree and the b1 accelerator built in the virtualenv are not a matching pair, and importing OpenGL under pytest raises until `PYOPENGL_USE_ACCELERATE=0` is set or both are rebuilt. The oak suites were run with it set.
- Open: the oak at 100 seasons has a rounder crown (solidity 0.95 to 0.97) than the 50 to 70 season trees; its 20 000 to 40 000 live metamers fill the crown evenly, and shedding more (`shed_threshold`, `shadow_strength`) changed the count by a third at most and the 20 m trees too.
- The gallery (docs/gallery.md) drew a pine on barren rock as a 0.1 m seedling with a 0.46 m trunk: `resolve` scaled the resource per light to 0.27, below what a seedling needs for its first shoot (about 1), so nothing grew at all, for any species. `MINIMUM_ALPHA` 1.1 is the least a site leaves a species: pine, oak, sugar maple and spruce on bare rock now grow to 4 to 7 m.
