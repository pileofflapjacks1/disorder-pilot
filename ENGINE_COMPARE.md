# Second engine: SHELXL vs our smtbx pipeline (exploratory)

*2026-12-01. This is outside the frozen round-2 analysis: it changes no system, scorer, task or decision rule, so it is reported as exploratory and needs no amendment. It addresses the limitation "one engine" in `BENCHMARK.md`. Script: `tools/engine_compare.py`, with its agreement criteria fixed before the first run. Diagnostic: `tools/engine_compare_diag.py`. Outputs: `engine_compare/`.*

**Engine:** SHELXL 2025/1, the official Intel macOS build from shelx.uni-goettingen.de. Joe confirmed the licence covers his use. The binaries are not in this repository.

## Method

- **Inputs:** both engines refine the deposited model from `work/<id>/model.res` against the same reflections.
  - SHELXL gets the model with `L.S. 30` and `ACTA`.
  - smtbx gets it through `xtal_lib.refine(..., cycles=40)`, exactly as the benchmark uses it.
- **Data:** SHELXL needs strict fixed-format `.hkl`. Its copy is written from what cctbx's reader takes from the same file, so the input reflections are identical.
- **Tolerance:** SHELXL's own standard uncertainties, from its ACTA CIF. Only non-H atoms are compared.
- **Agreement criteria (fixed in advance):**

  | Quantity | Criterion |
  |---|---|
  | R1 | difference ≤ 0.002 |
  | wR2 | difference ≤ 0.005 |
  | GooF | difference ≤ 0.02 |
  | Coordinates | ≥ 95% of atoms within 3 s.u. |
  | Displacement parameters | ≥ 95% of atoms within 3 s.u. |
  | Refined occupancies | all within 3 s.u. |

## Structures

Two ordered structures were compared first, then two disordered ones. Four others in `work/` could not be compared:

| Structure | Reason it was skipped |
|---|---|
| 2312379 | `ABIN` solvent mask; the `.fab` file isn't available, and our pipeline rejects `ABIN` |
| 2312998 | Same: `ABIN` |
| 2312380 | cctbx can't read its reflection file, so it was never usable in the benchmark |
| 2312460 | SHELXL rejects the deposited file itself: atom names longer than 4 characters, probably written by Olex2 |

No other ordered structure in `work/` is free of instructions our pipeline rejects.

## Results

| Structure | Kind | Non-H atoms | R1, SHELXL / smtbx | wR2 | GooF | Coordinates within 3 s.u. (worst) | Displacement parameters within 3 s.u. (worst) | Refined occupancies | Criteria |
|---|---|---|---|---|---|---|---|---|---|
| 2312872 | ordered | 6 | 0.0139 / 0.0147 | 0.0421 / 0.0440 | 1.150 / 1.159 | 100% (0.3) | 100% (1.0) | – | **agree** |
| 2312394 | ordered, one partial water | 26 | 0.0291 / 0.0294 | 0.0682 / 0.0680 | 1.094 / 1.071 | 100% (0.4) | 100% (1.4) | O25 0.159 / 0.159 (0.0 s.u.) | GooF 0.023 over |
| 2312383 | disordered, fixed occupancies | 23 | 0.0362 / 0.0361 | 0.1010 / 0.1007 | 1.065 / 1.054 | 100% (2.5) | 100% (2.0) | – | **agree** |
| 2312424 | disordered, free variable | 29 | 0.0542 / 0.0562 | 0.1571 / 0.1647 | 0.977 / 1.064 | 100% (2.3) | 100% (2.8) | 0.463 / 0.481 (1.2 s.u.) | R1, wR2 and GooF over |

**The refined models agree.** On all four structures, every coordinate, every displacement parameter and every refined occupancy matches SHELXL within 3 of SHELXL's standard uncertainties, including the disordered parts and the free-variable occupancy.

**The fit statistics differ on 2 of the 4,** under the criteria fixed in advance. Both differences trace to *which reflections* our pipeline uses, not to the refinement:

1. **Our pipeline keeps systematically absent reflections; SHELXL rejects them.** It kept 57, 19, 0 and 180 on the four structures. With them removed (the diagnostic only, no frozen file changed), the reflection counts match SHELXL exactly on the first three, and R1 and wR2 agree within the criteria on all four:

   | Structure | R1, SHELXL / ours without absences | wR2 |
   |---|---|---|
   | 2312872 | 0.0139 / 0.0134 | 0.0421 / 0.0403 |
   | 2312394 | 0.0291 / 0.0294 | 0.0682 / 0.0680 |
   | 2312383 | 0.0362 / 0.0361 | 0.1010 / 0.1007 |
   | 2312424 | 0.0542 / 0.0546 | 0.1571 / 0.1579 |

2. **With `OMIT 0 50.1`, our pipeline drops reflections with I < 0; SHELXL 2025/1 kept them.** On 2312424 the 280 missing reflections are exactly the negative intensities: 2,885 merged, non-absent reflections fall within 50.1° 2θ, which is SHELXL's count, and 280 of them have I < 0. Our `load_obs` reads `OMIT`'s first number as an intensity cutoff. Here SHELXL did not apply it.

3. **GooF still differs by 0.01–0.08 even when the reflection counts match.** For example, 2312872 gives 1.094 against 1.150. wR2 doesn't depend on the overall size of the weights but GooF does, so this points to a difference in how the weights are put together. *Not explained yet.*

4. **The parameter count is always one lower in smtbx.** SHELXL counts one more parameter in every case, probably the overall scale factor. This has a negligible effect on GooF.

## What this means for the benchmark

- **Comparisons within the benchmark are unaffected.** Every system (A, B, B2 and C) and the reference refinement use the same engine and the same choice of reflections. ΔR1 is measured against the reference re-refined in that same engine, so these differences cancel.
- **Absolute R1 values from our pipeline aren't SHELXL's.** They differ by up to 0.002 here, or more where `OMIT` has a positive cutoff. Eligibility already allows |R1(ref) − R1(deposited)| ≤ 0.010, which absorbs this.
- **For a round 3:**
  - drop systematic absences in `load_obs`;
  - match SHELXL's handling of `OMIT`;
  - find the source of the GooF difference;
  - consider running the reference refinement in SHELXL for any claim about absolute R1.
- **Limits:** this is only four structures, three of them small (6–29 non-H atoms), and none of the round-2 tasks; `work/` holds pilot-era deposited files. A larger check would use the round-2 controls (ordered, already eligible) and could be run the same way.
