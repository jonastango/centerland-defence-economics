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

## What I learned

- **Economics:** expected-value reasoning, risk adjustment, opportunity cost, break-even analysis, regret-based robustness, fiscal constraints and financing.
- **Engineering:** image processing (NumPy, SciPy), constrained optimisation heuristics, test-driven validation, reproducible pipelines and data versioning.
- **Working with AI:** decompose the work, gate it in code, verify independently, keep the human in charge of judgement calls, and track the schedule explicitly.
