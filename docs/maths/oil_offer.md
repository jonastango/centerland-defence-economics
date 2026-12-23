# The oil offer: pricing a political decision

## The question

Northland offers to buy oil for five years if Centerland reopens its refinery: **$350M a year** that "Centerland could use to fund its national defence". In 2025, **83% of citizens voted** to end oil production. Should Centerland accept?

The case gives the money a number but gives the vote, the environment and dependence on a powerful neighbour no number. So the honest approach is to measure the part that *can* be measured, and let the decision-maker weigh it against the part that can't.

## How we measured it

The defence budget is $1.5bn a year, and up to $1.0bn a year can be redirected from healthcare, so the annual cash limit is $2.5bn. **Our interpretation:** accepting the offer raises that limit by $350M, to **$2.85bn a year**.

We re-solved the full integer program (Workstream A's tier-2 choice set, every rule unchanged) with the higher cap, warm-started from the recommended portfolio.

| | Annual cap | Spend | Expected loss | Total cost | Status |
|---|---|---|---|---|---|
| Recommended (reject oil) | $2,500M | $12,450M | $38,757.7M | **$51,207.7M** | proven optimal |
| Accept oil, spend it on defence | $2,850M | $14,056M | $36,469.5M | **$50,525.5M** | proven optimal |

**Accepting would lower total risk-adjusted cost by $682M over five years (1.3%).** With more cash, the optimiser re-introduces the drone factory and 36 drones, adds three tank companies and a fourth hardened region, and uses four AD batteries instead of six.

There is an alternative use of the money: keep the recommended plan unchanged and use the oil revenue to cut healthcare redirection from $4.95bn to $3.2bn, protecting **$1.75bn** of hospital investment.

## Our recommendation, and why

**Reject.** The measured gain is small: 1.3% of total cost, or $136M a year. Against it:
- reversing a decision taken by 83% of citizens damages democratic legitimacy;
- the refinery brings back the environmental harm the vote was about;
- the revenue depends on a single, powerful neighbour.

None of these is priced in the case. The point of the analysis is that ministers now know exactly what honouring the vote costs: about $0.7bn.

## Limits

- Raising the cap by the oil revenue is an interpretation of "could use to fund its national defence".
- The result is optimal on the pooled forecast and within the modelled choice set, like every other optimum in this project.
- Reproduce with `python src/analysis/oil_offer/solve_oil.py` (about 20 minutes). The saved solution and solver logs are in `results/oil_offer/`. `tests/test_oil_offer.py` checks it against the engine.
