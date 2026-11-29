# Validating presets against real trees

A preset is a guess until it is compared with the species it stands for. This plan says how that comparison works, what is checked now, and what is not.

Status: in progress (2026-11-29). 13 of 14 presets have bands. The generic `maple` preset stands for no one species and is marked unvalidated.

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

## Known visual defects

- Silver maple and Japanese maple render as grey or dark twig masses at 10 m or more from the camera. Their leaves are thin-lobed, and at true size they fall under a pixel, where the alpha-tested mips remove them. Candidate fixes: alpha coverage preserving mips in the leaf atlas, or alpha to coverage in the engine.
- Foliage in the lower third is thinner than in photographs of open-grown maples.
- A maple has 20 000 to 70 000 cards. That is too many for a game asset without the LOD chain in phase 4 of TREE-GROWTH-EDITOR.md.

## Next

- Obtain leaf area index and live crown ratio from government sources (now allowed in the settings), then add bands.
- Pair a diameter with a height for at least the maples.
- View the Commons photographs and write down what each shows.
- Photograph-fit the oak and the pine with the same method as the sugar maple.
