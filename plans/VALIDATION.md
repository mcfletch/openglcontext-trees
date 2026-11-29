# Validating presets against real trees

A preset is a guess until it is compared with the species it stands for. This plan says how that comparison works, what is checked now, and what is not.

Status: in progress (2026-11-29). 13 of 14 presets have bands. The oak and the sugar maple have photographs supplied for the project as evidence. The generic `maple` preset stands for no one species and is marked unvalidated.

## Method

1. Each species has a reference entry in `src/opengl_trees/data/references.json`: bands, the page and quotation behind each band, the measures no source gave a number for, and photographs.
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

The research files are in `src/opengl_trees/data/research/`. Each value has a page and a short quotation. The quotations were extracted by a fetch tool and not compared with the page bytes, so check one against its page before citing it.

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
- A persistent random bend carried along the trunk leaned the pine and spruce leaders to 0.7 of their height off plumb. The trunk now takes a fresh bend at every metamer and limbs keep the long curves.

## Open: conifers

Pine, spruce and redwood do not match their photographs. Whorled branching leaves a bare leader with a crown only near the foot: for spruce at seed 2 the number of side branches in each fifth of the height runs 5558, 7088, 15084, 60 and 1385, for any `bud_lifetime`, `shed_threshold` or `height_limit`, so it is buds that never grow and not shed wood. The result is not monotonic in `alpha` (3 gives a crown, 5 gives 430 side branches in all). The resource split for a whorl of five buds in `Grove._resource` is the place to read next. Redwood needs a far taller clear trunk and a dense dark crown; its band set holds only `branch_angle`.

## Known visual defects

- Silver maple and Japanese maple render as grey or dark twig masses at 10 m or more from the camera. Their leaves are thin-lobed, and at true size they fall under a pixel, where the alpha-tested mips remove them. Candidate fixes: alpha coverage preserving mips in the leaf atlas, or alpha to coverage in the engine.
- Foliage in the lower third is thinner than in photographs of open-grown maples.
- A maple has 20 000 to 70 000 cards. That is too many for a game asset without the LOD chain in phase 4 of TREE-GROWTH-EDITOR.md.

## Next

- Obtain leaf area index and live crown ratio from government sources (now allowed in the settings), then add bands.
- Pair a diameter with a height for at least the maples.
- Write down what each Commons photograph shows in the reference file; the comparison above looked at them and did not record them.
- Photograph-fit the pine and the other species with the same method as the sugar maple and the oak.
- Health: dieback (dead twigs and bare top branches), which the sick oak photograph also shows.
