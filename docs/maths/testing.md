# Testing the Centerland model: an executable specification

*Stage 11, Workstream E. Written for a strong A-level Maths / Further Maths / Physics student; no economics or software-engineering background assumed.*

## 1. Why test a model at all?

The Centerland engine (`src/model/ewc26_stage4.py`) turns a map of 512 regions, five war forecasts and a catalogue of defence purchases into one number per package: the **total risk-adjusted cost**

$$
\text{total cost} = \underbrace{\sum_t \text{cash}_t}_{\text{spend}} \;+\; \underbrace{\sum_t p_t\, d_t \sum_i V_i\, h_i\, q_{i,t}}_{\text{expected loss}}.
$$

Here $p_t$ is the war probability in year $t$, $d_t$ the diplomacy factor (0.85 or 1), $V_i$ the value of region $i$, $h_i$ its damage probability if war happens, and $q_{i,t}$ the residual factor left after protection.

That formula hides about a dozen rules from the case study: which systems stack, when a purchase starts working, how instalments are charged, and so on. Each rule is a few lines of code, and each could be wrong in a way that still produces a plausible-looking number. A wrong rule doesn't crash anything; it just gives a different portfolio. Tests are how we find out whether the code does what the case says.

## 2. Three kinds of test

### Unit tests: one rule, one tiny example

A **unit test** checks a single rule on an example small enough to work out by hand. For example, the tank rule (case p.24: "×0.65, but no protection on mountainous or river regions"):

- Build a fake grid with four regions under one 2×2 tank: X7 (ordinary, exposure 400), Y7 (mountain, 400), X8 (river), Y8 (ordinary, 100).
- By hand: $0.65 \times 400 + 400 + 0.65 \times 100 = 725$.
- Ask `evaluate()` and assert it gives 725.

If someone later changed the code so that tanks protected mountains, this test would fail and name the rule that was broken. All the case-rule tests are in `tests/test_case_rules.py`. Each test's docstring quotes the rule and its page number.

### Regression tests: "has anything changed?"

A **regression test** pins a result that has already been audited: the pooled baseline of \$79,367.5M, the portfolio total of \$54,988.55M, the annual spend vector, and the exact 13-step greedy sequence (`tests/test_regression.py`). It does *not* prove those numbers are right. It proves they haven't *moved*. If they do move, the change must be deliberate, explained and re-audited. ("Regression" means sliding back: a change that silently breaks something that used to work.)

### Property-based tests: laws that must hold for *every* input

Instead of one hand-picked example, a **property-based test** states a law and lets a library (`hypothesis`) generate hundreds of random inputs to try to break it. Our inputs are random *feasible* packages, built from the engine's own `candidates(G)` with random years and financing, and random probability vectors $p \in [0,1]^5$. The laws (`tests/test_properties.py`):

| Property | Why it must hold |
|---|---|
| Adding protection never increases expected loss | Every factor in $q_{i,t}$ is ≤ 1, and "strongest only" uses a max, so adding a system can only lower or keep $q$. |
| $\text{EL}(a p_1 + b p_2) = a\,\text{EL}(p_1) + b\,\text{EL}(p_2)$ | $p_t$ appears only as a multiplier, so EL is a **linear** function of $p$ (a dot product $\sum_t p_t\, d_t\, X_t$). |
| $\text{EL}(k p) = k\,\text{EL}(p)$ | A special case of linearity, listed separately because it is the easiest to explain. |
| $0 \le \text{EL} \le \text{EL(do nothing)}$ | Expected loss can't be negative, and protection can't make things worse than doing nothing. |
| Spend = sum of the itemised cash lines | The total must equal its parts, including any payments after 2031. |
| Spend does not depend on $p$ | What you pay depends on what you buy, not on how likely war is. |

When hypothesis finds a counter-example it **shrinks** it to the smallest failing package it can, which makes debugging much easier. This is the software version of looking for the simplest counter-example to a conjecture.

A common misconception is that property tests are "random testing", so a pass means nothing. Hypothesis is not uniform-random. It deliberately tries edge cases (zeros, ones, empty packages, repeated items), and in CI it is *derandomised*, so every run tests the same 40 examples per property and the results can be reproduced. Locally, `HYPOTHESIS_PROFILE=thorough` raises this to 500 examples per property.

## 3. "Tests pass" is not the same as "the model is right"

This is the most important idea on the page.

A test compares the **implementation** (the code) with a **specification** (what we *believe* the code should do: here, our reading of the case study). A passing suite means *the code agrees with our reading of the rules*. It says nothing about:

1. **Whether our reading of the case is correct.** For example, `identical_overlap` uses a *strict* reading of p.32: two units of the same system may not overlap at all. If the organisers meant something looser, the code and its tests would agree with each other and both be wrong.
2. **Whether the case rules describe reality.** Real air defence isn't a flat 40%. Real war probabilities in successive years aren't independent. Real money has a time value (the model is undiscounted). These are modelling choices, not bugs.
3. **Whether the data is right.** The atlas was extracted from map images. The integrity tests show the data hasn't *changed*, not that every cell was *classified correctly*. That was the job of the Stage 3 verification and the owner's adjudication.
4. **Whether the optimiser found the best answer.** The greedy result is pinned as a regression, but that doesn't make it a global optimum. Proving optimality is Workstream A (MILP).

In physics terms, tests check the *derivation*, not the *assumptions*. A derivation can be flawless from a false premise.

## 4. What is an executable specification?

A specification written in English ("tanks don't protect mountains") can be misread. Written as a test, the same rule becomes a precise, checkable statement:

```python
assert evaluate({"tank": [...]}, ONES, g)["exposure"][0] == pytest.approx(0.65 * 400 + 400 + 0.65 * 100)
```

An **executable specification** is a set of tests like this that together pin down the expected behaviour. They give you three things:

- **Precise:** there is no ambiguity about what "×0.65, not on mountains" means in numbers.
- **Checked automatically:** anyone can run `pytest` and see whether the code still meets the spec.
- **Living documentation:** the test names and docstrings, with page references, are a readable list of the rules the model implements (see the table in section 6).

Where the engine behaves in a way that *might* not match the case, but which doesn't affect the audited results, the suite records it as an **expected failure** (`xfail`) with the reason written out. That is an honest, executable note of a known gap. It is not a fix, because the engine is frozen under the Stage 11 ground rules.

## 5. Continuous integration (CI)

**Continuous integration** means running the tests automatically every time code changes, on a clean machine, so that "it works on my laptop" isn't good enough.

`.github/workflows/tests.yml` tells GitHub Actions to do the following on every push and pull request:

1. Start a fresh Ubuntu virtual machine, twice: once with Python 3.11 and once with 3.12 (a *matrix*).
2. Check out the repository and `pip install -r requirements.txt`.
3. Run `python run.py --quick`: the one-command reproduction, which exits non-zero if any of its checks fail.
4. Run `pytest -q`. Tests marked `@pytest.mark.slow` (the full run with local search) are excluded by `pytest.ini`. They can be run manually from the Actions tab ("Run workflow" → *run_slow*) or locally with `pytest -m slow`.

Each step has a timeout, so a hung job fails instead of running forever. If any step fails, GitHub shows a red cross on the commit. A green tick means the code still meets its executable specification on two Python versions.

**Running it yourself:**

```bash
pip install -r requirements.txt
pytest -q                          # everything except slow tests (well under a minute)
pytest -m slow                     # only the slow tests
pytest -m "slow or not slow"       # everything
HYPOTHESIS_PROFILE=thorough pytest tests/test_properties.py   # 500 examples per property
```

The legacy v3-era scripts `tests/test_engine.py`, `tests/validate_stage3.py` and `tests/validate_stage4.py` are **excluded from collection** in `tests/conftest.py`. They point at folders and file names from the old v3 package that no longer exist, so they would fail on import or on file paths, not because of anything wrong with the model. They are kept unedited for the audit trail. Their checks are covered by `test_engine_builtin.py` (which wraps the engine's built-in `run_tests`), `test_data_integrity.py` and `test_reproduce.py`.

## 6. Case rule → test map

All rule tests are in `tests/test_case_rules.py` unless stated otherwise.

| Case rule (page) | What is checked by hand | Test(s) |
|---|---|---|
| Financing: cash in purchase year (p.31) | \$300M hardening bought 2028 → \$300M in 2028 only | `TestFinancing::test_cash_purchase_paid_in_full_in_purchase_year` |
| Financing: instalments, one-time 10% (p.32) | AD from 2027: 400×1.1/5 = \$88M/yr; total interest = 10% for every start year | `TestFinancing::test_instalments_from_2027_add_ten_percent_once`, `::test_interest_is_one_time_ten_percent_whatever_the_start_year` |
| Financing: 2030 example (p.32) | AD from 2030: \$220M in 2030 and 2031, \$0 before | `TestFinancing::test_instalments_2030_example` |
| Operating costs never financed (p.32) | Fighter financed from 2029: 550 + 300 = \$850M/yr | `TestFinancing::test_operating_costs_are_never_financed` |
| Operating costs from purchase year (p.31–32) | Fighter cash 2029: [0, 0, 1800, 300, 300]; AD \$450M / \$650M | `test_operating_costs_start_in_purchase_year` |
| WMP 3 × \$1,100M (p.20) | [1100, 1100, 1100, 0, 0]; a 2030 start leaves \$1,100M after 2031 | `TestWesternMountainPass::test_three_instalments_of_1100`, `::test_late_start_pushes_an_instalment_past_2031` |
| WMP 5/10/15% by year, every region (p.20) | Exposure 560 × (0.95, 0.90, 0.85…) for starts 2027–29; 80% → 76/72/68% | `TestWesternMountainPass::test_reduction_factor_by_year_applies_to_every_region`, `::test_case_example_80_percent` |
| Drone factory two-year lead (p.27) | Factory Y: exposure 800 until Y+2, then 560 | `TestDroneFactory::test_two_year_lead`, `::test_factory_cost_and_drone_cost`, `::test_drones_without_factory_protect_nothing` |
| Aerial strongest only, no stacking (p.29) | AD + fighter → 400, not 240; AD + drone → 480 | `TestAerialStrongestOnly::test_ad_and_fighter_do_not_stack`, `::test_ad_and_drone_do_not_stack`, `::test_single_system` |
| Radar +10 pp (p.26) | AD 40→50%, fighter 50→60%, drone 30→40%; no effect alone or out of range; two radars still +10 pp | `TestAerialStrongestOnly::test_radar_adds_ten_percentage_points`, `::test_radar_drone`, `::test_radar_then_strongest`, `::test_radar_alone_or_out_of_range_does_nothing`, `::test_two_radars_do_not_add_twenty_points` |
| Delivery at start of purchase year (p.32) | AD 2029 → [800, 800, 480, 480, 480] | `TestAerialStrongestOnly::test_delivery_at_start_of_purchase_year` |
| Tank ×0.65, not on mountain/river (p.24) | 0.65×400 + 400 + 0.65×100; tanks don't stack; sequential after aerial (13% example) | `TestTank::*` |
| Hardening ×0.5 (p.27, p.30) | 2300 → 1150 from the purchase year; with AD 800×0.6×0.5 = 240 | `test_hardening_halves_damage_on_one_region_and_combines` |
| Diplomacy ×0.85 on that year's p (p.13, p.31) | EL = [0.425, 0.2, 0.255, 0.1, 0.4] × 400; 17% × 48% = 8.16% | `test_diplomacy_scales_only_that_years_probability` |
| Partial regions keep full value (p.16) | Partial City keeps \$1,600M; all 91 Partial cells in v5 | `test_partial_regions_keep_full_value`, `test_partial_regions_keep_full_value_in_real_atlas` |
| Identical protection cannot overlap (p.32) | Overlapping AD/tank/radar/hardening → True; adjacent or different systems → False | `TestIdenticalOverlap::*` |
| Fighter: Capital Airport runway in central 4×4 (p.23, p.25) | Exactly 8 valid windows: r0 ∈ {2..5}, c0 ∈ {16, 17}; Q3:Z12 valid | `TestFighterCapitalOk::*` |
| Annual cap \$2,500M (p.34) | 1500 + 1000; a \$2,800M year breaks it; greedy obeys a tight cap and the real cap | `TestAnnualCap::*` |
| Worked examples built into the engine | The 24 checks in `run_tests` | `test_engine_builtin.py::test_builtin_case_check[...]` |
| Atlas v5 integrity | 512 unique, 333 Inside/Partial, threat→h, land→V, Outside empty, \$168,750M, \$74,875M | `test_data_integrity.py` |
| Protected files unchanged | SHA-256 of gate model, atlas v3/v4 history, atlas v5 | `test_data_integrity.py::test_gate_model_unchanged`, `::test_atlas_history_present_and_unchanged`, `::test_atlas_v5_unchanged` |
| Headline figures | \$79,367.5M; \$54,988.55M; [2486, 2478.5, 2478.5, 1778.5, 1778.5]; 13 greedy steps | `test_regression.py` |

## 7. Known gaps recorded as expected failures

These are written as `xfail(strict=True)` tests in `tests/test_engine_builtin.py`. "Strict" means that if the engine is ever changed so the behaviour matches the case, the test will report *XPASS* as a failure, which prompts someone to promote it to a normal test. Both are **interpretations** of the case. Neither affects the audited results, because the optimiser never builds the packages that trigger them.

1. **Runway conversion value applies in every year.** `evaluate()` sets a converted region's value to the airport value (\$1,200M) before the year loop, so a runway built in 2030 also raises the region's value in 2027–29. Runways are not optimiser candidates.
2. **Drones can be "bought" before the factory can make them.** `evaluate()` charges \$20M for a drone dated before factory year + 2 (or with no factory at all) and gives it no protection until the factory is operational. It doesn't reject the package. `greedy()` only adds drones at factory year + 2.

## 8. Limitations of this test suite

- The tests check the code against *our reading* of the case (section 3). They can't detect a misreading that is shared by the code and the tests, since both were written from the same reading.
- The property tests use the engine's own candidate generator. They don't explore placements outside it, such as runways, arbitrary masks or AD batteries on Outside centres.
- Placement legality is only partly tested. Fighter siting and identical overlap are covered. Radar siting on a mountain and factory siting are checked by `run.py`, not by unit tests, and `evaluate()` itself does not enforce them.
- `test_reproduce.py` (which predates this workstream) calls `run.main`, which rewrites `results/stage4_7_v5/summary.json` (its runtime field changes). Discard that change before committing.
- The regression values are pinned to an absolute tolerance of \$0.01M. A legitimate engine change will need these values updated deliberately, with the reason recorded.
