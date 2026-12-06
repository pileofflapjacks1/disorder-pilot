# Second engine: SHELXL vs our smtbx pipeline (exploratory)

*2026-12-01 (4 structures from `work/`), extended 2026-12-06 (21 round-2 controls). This is outside the frozen round-2 analysis: it changes no system, scorer, task or decision rule, so it is reported as exploratory and needs no amendment. It addresses the limitation "one engine" in `BENCHMARK.md`.*

**Scripts** (the agreement criteria were fixed before the first run):

| Script | What it does |
|---|---|
| `tools/engine_compare.py` | The comparison |
| `tools/engine_compare_diag.py` | Refines without systematic absences |
| `tools/engine_compare_inputs.py` | Refines with SHELXL's merged data and dispersion values |
| `tools/engine_compare_heavy.py` | Heavy-atom ADPs |

All outputs are in `engine_compare/`.

**Engine:** SHELXL 2025/1, the official Intel macOS build from shelx.uni-goettingen.de. Joe confirmed the licence covers his use. The binaries are not in this repository.

## Summary

- **The refined models agree on all 25 structures:**
  - coordinates on 100% of non-H atoms;
  - displacement parameters on ≥ 96% of atoms;
  - every refined occupancy, including a disordered part's free variable.

  "Agree" means within 3 of SHELXL's standard uncertainties.
- **The fit statistics differ beyond the criteria on 10 of the 25.**
- **Every one of those differences comes from the inputs our pipeline gives the refinement, not from the refinement itself.** There are three causes:
  1. **Systematic absences:** the pipeline keeps them.
  2. **Merging:** the pipeline merges symmetry-equivalent reflections with a different σ.
  3. **Dispersion values:** the pipeline uses Sasaki's f′ and f″, while SHELXL uses International Tables. This also explains the only ADP outliers, on Pt and Pb.

  **Test:** given SHELXL's merged data and dispersion values, smtbx reproduces SHELXL's R1, wR2 and GooF within the criteria on all 25 structures. The largest GooF difference is 0.010, down from 0.087.
- **Within-benchmark comparisons are unaffected.** Every system and the reference refinement share the same engine and inputs.

## Method

- **Inputs:** both engines refine the deposited model against the same reflections.
  - **Sources:** `work/<id>/model.res` for the first 4; `tasks/<id>/truth.res` and `tasks/<id>/input/data.hkl` for the 21 round-2 controls (20 sample and 1 dev).
  - **SHELXL** gets the model with `L.S. 30` and `ACTA`.
  - **smtbx** gets it through `xtal_lib.refine(..., cycles=40)`, exactly as the benchmark uses it.
- **Format-only adjustments, for SHELXL's input only:**
  - **Reflections:** SHELXL needs strict fixed-format `.hkl`, so its copy is written from what cctbx's reader takes from the same file. The input reflections are identical.
  - **Long lines:** the generator writes `truth.res` with atom lines over 80 characters, which SHELXL rejects. SHELXL's copy is wrapped with standard ` =` continuations, and the content is unchanged.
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

## Part 1: four structures from `work/` (2026-12-01)

Two ordered structures were compared first, then two disordered ones. Four other files could not be compared:

| Structure | Reason it was skipped |
|---|---|
| 2312379 | `ABIN` solvent mask; the `.fab` file isn't available, and our pipeline rejects `ABIN` |
| 2312998 | Same: `ABIN` |
| 2312380 | cctbx can't read its reflection file, so it was never usable in the benchmark |
| 2312460 | SHELXL rejects the deposited file itself: atom names longer than 4 characters, probably written by Olex2 |

| Structure | Kind | Non-H atoms | R1, SHELXL / smtbx | wR2 | GooF | Coordinates within 3 s.u. (worst) | ADPs within 3 s.u. (worst) | Refined occupancies | Criteria |
|---|---|---|---|---|---|---|---|---|---|
| 2312872 | ordered | 6 | 0.0139 / 0.0147 | 0.0421 / 0.0440 | 1.150 / 1.159 | 100% (0.3) | 100% (1.0) | – | **agree** |
| 2312394 | ordered, one partial water | 26 | 0.0291 / 0.0294 | 0.0682 / 0.0680 | 1.094 / 1.071 | 100% (0.4) | 100% (1.4) | O25 0.159 / 0.159 (0.0 s.u.) | GooF 0.023 over |
| 2312383 | disordered, fixed occupancies | 23 | 0.0362 / 0.0361 | 0.1010 / 0.1007 | 1.065 / 1.054 | 100% (2.5) | 100% (2.0) | – | **agree** |
| 2312424 | disordered, free variable | 29 | 0.0542 / 0.0562 | 0.1571 / 0.1647 | 0.977 / 1.064 | 100% (2.3) | 100% (2.8) | 0.463 / 0.481 (1.2 s.u.) | R1, wR2 and GooF over |

## Part 2: the 21 round-2 controls (2026-12-06)

All 21 are ordered and eligible, with 8–101 non-H atoms. None needed skipping.

- **Coordinates:** 100% within 3 s.u. on every control. The worst single coordinate is 1.6 s.u.
- **ADPs:** 100% within 3 s.u. on 19 controls. The two exceptions are heavy atoms:
  - 2243425: Pt1 at 3.8 s.u. (26 of 27 atoms within, 96%);
  - 2312967: Pb1 at 7.9 s.u. (100 of 101 atoms within, 99%).
- **Fit statistics:** within the criteria on 13 controls. On 8 they fall outside, mostly on GooF (by 0.022–0.087). Three of those 8 also exceed on wR2: 2312869 (0.0056), 2313070 (0.0036 wR2, 0.049 GooF) and 2241286 (0.0082 wR2, 0.083 GooF).

Per-control numbers are in `engine_compare/controls_r2*.txt` and `engine_compare/<id>/compare.json`.

## Where the differences come from

1. **Systematic absences.** Our pipeline keeps systematically absent reflections; SHELXL rejects them.
   - They were kept on 2 of the 4 `work/` structures and 9 of the 21 controls, up to 400 reflections on one structure.
   - With them removed, the reflection counts match SHELXL exactly or within 4 on 21 of the 25 structures. The exceptions are the OMIT cases in point 2, plus one 13-reflection gap on 2313070.
2. **`OMIT s 2θ` with s = 0.** Our `load_obs` reads `OMIT`'s first number as an intensity cutoff, so it drops reflections with I < 0. SHELXL 2025/1 kept them.
   - **2312424:** the 280 missing reflections are exactly the negative intensities. SHELXL used 2,885 reflections, which is the count of merged, non-absent reflections within 50.1° 2θ.
   - **Same effect on two round-2 tasks** (out of 84, including dev): 2242885 is missing 691 reflections and 2240584 is missing 85.
3. **Merged σ and dispersion values.** These explain the remaining GooF differences and the heavy-atom ADPs.
   - **Merging:** SHELXL and cctbx merge symmetry-equivalent reflections with different σ estimates. That changes the weights, and therefore GooF, while R1 and wR2 barely move.
   - **Dispersion:** the pipeline sets f′ and f″ from Sasaki's tables, while SHELXL uses International Tables Vol. C. For Rb at Mo Kα, f′ is −1.062 (Sasaki) against −0.939 (SHELXL).
   - **Test (`engine_compare_inputs.py`):** smtbx refined on SHELXL's merged reflections from its `.fcf` and with SHELXL's f′ and f″ reproduces SHELXL's R1, wR2 and GooF within the criteria on all 25 structures:

     | | Largest difference |
     |---|---|
     | R1 | 0.0004 |
     | wR2 | 0.0017 |
     | GooF | 0.010 (was 0.087) |

   - **Heavy atoms (`engine_compare_heavy.py`):**

     | Atom | Pipeline | SHELXL merged data | Merged data + SHELXL dispersion |
     |---|---|---|---|
     | Pt1 | 3.8 s.u. | 4.8 s.u. | 0.5 s.u. |
     | Pb1 | 7.9 s.u. | 9.3 s.u. | 1.0 s.u. |

     The dispersion values, not the merging, account for the heavy-atom ADPs.
4. **The parameter count is always one lower in smtbx.** SHELXL counts one more parameter, probably the overall scale factor. Its effect on GooF is negligible.

No difference was traced to the least-squares minimisation itself.

## What this means for the benchmark

- **Comparisons within the benchmark are unaffected.** Every system (A, B, B2 and C) and the reference refinement use the same engine, the same reflections and the same scattering factors. ΔR1 is measured against the reference re-refined in that same engine, so these differences cancel.
- **Absolute numbers from our pipeline aren't SHELXL's.**
  - R1 differs by up to 0.003 and GooF by up to 0.09.
  - Heavy-atom ADPs can be off by several s.u.
  - Eligibility already allows |R1(ref) − R1(deposited)| ≤ 0.010, which absorbs the R1 part.
- **The two round-2 tasks with `OMIT 0`** (2242885 and 2240584, both controls) are refined on fewer reflections than SHELXL would use. They're still consistent across systems.
- **For a round 3:**
  - drop systematic absences in `load_obs`;
  - follow SHELXL in not applying `OMIT`'s intensity cutoff;
  - use International Tables dispersion values;
  - match SHELXL's merged σ, or merge with SHELXL;
  - consider running the reference refinement in SHELXL for any claim about absolute R1 or heavy-atom ADPs.
- **Limits:**
  - 25 structures, all small-molecule. Only 2 are disordered with refined occupancies (2312424 has a free variable, 2312394 a partial water); none of the round-2 disordered tasks were compared.
  - SHELXL was run once per structure. Its multi-threaded runs differ by about 0.001 in GooF between repeats.
