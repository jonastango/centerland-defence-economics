# How this project was built: an AI-assisted workflow, honestly described

## Starting point

I started with roughly GCSE-level economics and no formal training in economic modelling. My background is mathematics and physics. The aim was to use AI to learn a new field quickly while producing work I could defend line by line.

## The system

| Component | Role |
|---|---|
| **ChatGPT** | Case extraction, stage planning, strategy reasoning, writing |
| **Claude (Claude Code)** | Image-analysis pipeline, verification, Python modelling, testing, reproducibility |
| **Notion** | Single source of truth: intelligence register, atlas database, stage status, decision logs |
| **Python** | Every number in the project is computed in code, never estimated in prose |
| **Me** | Every data decision, every adjudication of ambiguous evidence, every sign-off |

Two different AI systems were used deliberately. Each one's output was checked by the other, and by me.

## What worked

1. **Gates in the code, not just in the prose.** The original model refuses to compute expected loss unless every atlas row is marked verified. An AI cannot "helpfully" skip verification when the code won't run without it.
2. **Unresolved is a valid answer.** AI tools were instructed never to force a classification. The independent verification ended with 13 cells marked unresolved, each with evidence, and I decided them by looking at the maps myself.
3. **Never overwrite.** Atlas v2 → v3 → v4 → v5 are all preserved, with a change log for every field change. Any figure can be traced back to its source.
4. **Independent re-verification.** The atlas was re-checked with methods deliberately different from the ones that built it: a new calibration, cross-map differencing and colour unmixing. It found 15 errors the first pipeline had missed.
5. **Reproducibility checks.** The test suites and a clean-room rebuild confirm the outputs reproduce byte-for-byte.

## What failed, and what I changed

- **Deadline management.** The competition submission deadline passed while the AI tools and I were deep in analysis, and none of us flagged it. Lesson: an AI system optimises the task in front of it, so schedule awareness has to be built in. The system now holds explicit deadlines and fires timed checkpoint reminders before them.
- **Over-precision on low-value questions.** Hours went into cells worth $0–$50M of exposure, out of $74,875M in total. Lesson: rank open questions by their economic effect before spending effort on them.
- **Confident colour matching.** The first pipeline read tinted green as grey under a translucent overlay, which made three Forest cells Rural. Lesson: pixel classifiers need a physical model of how the image was rendered, not just a nearest-colour lookup.

## Stage 11: parallel agents (22–23 Dec)

After the competition, Claude took over as technical lead. The remaining work was split into independent workstreams, each run by a separate coding agent on its own Git branch (a "worktree"), so no agent could damage another's work or the audited engine:

| Workstream | Agent built | What it changed |
|---|---|---|
| A. Exact optimisation | Mixed-integer program (PuLP + HiGHS) | Proved the greedy portfolio was **not** optimal; the true optimum is 6.9% cheaper, with a gap-0 proof |
| B. Forecast uncertainty | Weight-space analysis, minimax regret, value of information | Showed how often the plan is best when we don't know which adviser to believe |
| C. Monte Carlo | 400,000–1,000,000 simulated futures | Measured tail risk (CVaR); validated the exact model |
| D. Sensitivity | Tornado, Sobol indices, discounting | Found the war forecast drives about 90% of the uncertainty; independently stumbled on a cheaper portfolio |
| E. Testing | 113 tests + GitHub Actions | Turned the case rules into an executable specification |
| Integration round | Per-forecast optima, healthcare frontier, refreshed risk and sensitivity | Re-measured everything against the new optimum |

**Rules that made it work**
- **Protected core.** Agents could not edit the engine, the data or `run.py`; they could only add modules that import the engine.
- **Prove agreement.** Any new formulation (the MILP) had to agree with the engine to $0.01M on the recommended portfolio and on 50 random portfolios.
- **No merge without independent verification.** Before every merge the lead re-ran each agent's headline numbers with separate code. That caught an apparent contradiction in the Monte Carlo output: theoretical vs simulated probabilities, which turned out to be sampling noise, not a bug.
- **Honest gaps.** Solves that hit time limits are reported with their optimality gap, never as proofs.

**What it taught me**
- **Agents speed up independent work**, not dependent work. The integration round had to wait for the optimiser, because everything else was measured against its answer.
- **The biggest finding came from checking.** A heuristic answer that looked settled turned out to be 6.9% worse than optimal. Exact methods tell you *how good* your answer is, not just what it is.
- **Compute is a real constraint.** Two processor cores shared by several solvers forced time limits and warm starts.

## What I learned

- **Economics:** expected-value reasoning, risk adjustment, opportunity cost, break-even analysis, regret-based robustness, fiscal constraints and financing.
- **Engineering:** image processing (NumPy, SciPy), integer programming and linearisation, Monte Carlo simulation, variance-based sensitivity analysis, test-driven validation, Git and CI, reproducible pipelines and data versioning.
- **Working with AI:** decompose the work, gate it in code, verify independently, keep the human in charge of judgement calls, and track the schedule explicitly.
