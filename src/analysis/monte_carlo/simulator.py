"""Workstream C: vectorised Monte Carlo simulator of the five-year war-damage loss.

Model (case assumptions, as encoded in the audited engine ``src/model/ewc26_stage4.py``)
------------------------------------------------------------------------------------------
* Each year t in 2027-2031 war occurs independently with probability ``p_t * d_t``, where
  ``d_t = 0.85`` in a year the policy funds diplomacy and 1 otherwise (exactly the engine's
  ``pt = p[i] * (0.85 if y in dip else 1.0)``).
* Given war in year t, each in-country region i is damaged with its *residual* probability
  ``q_i,t`` after protection (engine ``grids[t]["q"]``, already multiplied by the in-country mask).
* A damaged region loses ``V_i,t * h_i,t``: its value times the damage factor (``h = 0.5`` if
  hardened, else 1).  Hardening is modelled as halving the *amount* lost, matching the case
  worked example (p.27: "$2,300M damage -> $1,150M").  Halving the probability instead would give
  the same mean but a different spread.  (The original greedy recommendation had no hardening; the
  MILP-optimal recommendation hardens three regions, and run_monte_carlo_v2.hardening_check verifies
  that the simulator matches the engine exactly: q unchanged, 0.5 x V lost.)
* Loss is undiscounted and summed over the five years; total cost = deterministic spend + loss.

Then E[loss] = sum_t p_t d_t sum_i V_i h_i q_i,t, which is exactly ``evaluate()['total_el']``.

Common random numbers (coupling)
--------------------------------
Several policies are simulated *jointly* on the same random draws: the same uniform decides war in
each year for every policy, and the same latent normal decides each region's damage.  Because a
policy only ever lowers probabilities, this "monotone coupling" means the portfolio's damaged set is
always a subset of do-nothing's in the same simulated world.  The marginal distribution of each
policy does not depend on the coupling; ex-post comparisons ("did the portfolio cost more than doing
nothing in this world?") do, and the coupling is an interpretation (the same war, the same missile
salvo; defences only help).

Correlated-damage sensitivity (interpretation, not case-given)
--------------------------------------------------------------
Given war, region i is damaged iff ``Z_i < Phi^{-1}(q_i,t)`` with
``Z_i = sqrt(rho) * M + sqrt(1 - rho) * E_i`` (one-factor Gaussian copula; ``M`` common to the year,
``E_i`` idiosyncratic, all standard normal).  Each ``Z_i`` is N(0, 1) so every region keeps its
marginal probability ``q_i,t`` exactly; ``rho = 0`` recovers the case's independence assumption.
"""
from __future__ import annotations

import sys
from dataclasses import dataclass
from pathlib import Path

import numpy as np
from scipy.stats import multivariate_normal, norm

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT / "src" / "model"))
from ewc26_stage4 import NY, YEARS, evaluate  # noqa: E402  (engine: single source of truth)

DIPLOMACY_FACTOR = 0.85   # case p.13, as in the engine


@dataclass(frozen=True)
class PolicyArrays:
    """Everything the simulator needs about one policy under one forecast path."""
    name: str
    war_p: np.ndarray        # (NY,) annual war probability after diplomacy, p_t * d_t
    q: np.ndarray            # (NY, R) residual damage probability given war, in-country regions
    amount: np.ndarray       # (NY, R) $M lost if the region is damaged: V * damage factor
    spend: float             # deterministic five-year spend incl. any post-2031 payments, $M
    analytic_el: float       # engine expected loss, $M


def policy_arrays(name: str, pkg: dict, p: np.ndarray, G: dict) -> PolicyArrays:
    """Extract per-year probabilities and loss amounts for ``pkg`` from the engine (no case rules here)."""
    e = evaluate(pkg, p, G, detail=True)
    inc = G["IN"].ravel()
    q = np.vstack([g["q"].ravel()[inc] for g in e["grids"]])
    amount = np.vstack([(g["V"] * g["damage_factor"]).ravel()[inc] for g in e["grids"]])
    dip = pkg.get("diplomacy", set())
    war_p = np.array([p[i] * (DIPLOMACY_FACTOR if y in dip else 1.0) for i, y in enumerate(YEARS)])
    # Internal consistency: our reading of the engine must reproduce its annual expected loss exactly.
    assert np.allclose(war_p * (q * amount).sum(1), e["el"], rtol=0, atol=1e-6), "engine mismatch"
    return PolicyArrays(name, war_p, q, amount, float(e["total_spend"]), float(e["total_el"]))


def simulate_losses(policies: list[PolicyArrays], n_paths: int, seed: int, rhos: tuple[float, ...] = (0.0,),
                    chunk: int = 50_000) -> dict[float, np.ndarray]:
    """Jointly simulate five-year losses for several policies on common random numbers.

    Returns ``{rho: array (n_policies, n_paths)}`` of five-year *losses* (spend not included).
    The same draws are reused across ``rho`` values, so the correlation sensitivity is also coupled.
    Reproducible for a fixed (seed, n_paths, chunk).
    """
    k, R = len(policies), policies[0].q.shape[1]
    war_p = np.stack([pl.war_p for pl in policies])                         # (k, NY)
    with np.errstate(divide="ignore"):
        thr = np.stack([norm.ppf(pl.q) for pl in policies])                  # (k, NY, R); q=0 -> -inf
    amt = np.stack([pl.amount for pl in policies])                          # (k, NY, R)
    out = {r: np.zeros((k, n_paths)) for r in rhos}
    children = np.random.SeedSequence(seed).spawn((n_paths + chunk - 1) // chunk)
    for c, ss in enumerate(children):
        rng = np.random.default_rng(ss)
        lo, hi = c * chunk, min(n_paths, (c + 1) * chunk)
        n = hi - lo
        u_war = rng.random((n, NY))
        for t in range(NY):
            war = u_war[:, t][None, :] < war_p[:, t][:, None]                # (k, n)
            any_war = war.any(0)
            idx = np.flatnonzero(any_war)
            if idx.size == 0:
                continue
            m = rng.standard_normal(idx.size)
            e = rng.standard_normal((idx.size, R))
            for r in rhos:
                z = np.sqrt(r) * m[:, None] + np.sqrt(1.0 - r) * e if r > 0 else e
                for j in range(k):
                    dmg = (z < thr[j, t]) @ amt[j, t]                         # (idx.size,)
                    out[r][j, lo + idx] += np.where(war[j, idx], dmg, 0.0)
    return out


# ---------------------------------------------------------------- analytic moments (validation)
def analytic_moments(pl: PolicyArrays, rho: float = 0.0) -> dict[str, float]:
    """Exact mean, variance and P(zero war years) of the five-year loss.

    Years are independent; in year t, L_t = W_t * S_t with W_t ~ Bernoulli(w_t) and S_t = sum_i a_i D_i.
    Var(L_t) = w_t E[S_t^2] - w_t^2 E[S_t]^2.  Under the copula, Cov(D_i, D_j) = Phi2(z_i, z_j; rho) - q_i q_j,
    computed by grouping regions with equal q (few distinct values) so only a small number of bivariate
    normal CDFs is needed.
    """
    mean = var = 0.0
    for t in range(NY):
        w, q, a = pl.war_p[t], pl.q[t], pl.amount[t]
        es = float((a * q).sum())
        vs = float((a * a * q * (1 - q)).sum())
        if rho > 0:
            keep = q > 0
            qr = np.round(q[keep], 12)
            uq, inv = np.unique(qr, return_inverse=True)
            A = np.bincount(inv, weights=a[keep], minlength=uq.size)
            B = np.bincount(inv, weights=a[keep] ** 2, minlength=uq.size)
            z = norm.ppf(uq)
            zi, zj = np.meshgrid(z, z, indexing="ij")
            pts = np.column_stack([zi.ravel(), zj.ravel()])
            phi2 = multivariate_normal(mean=[0, 0], cov=[[1, rho], [rho, 1]]).cdf(pts).reshape(uq.size, uq.size)
            C = phi2 - np.outer(uq, uq)
            vs += float(A @ C @ A - (B * np.diag(C)).sum())                  # off-diagonal pairs only
        mean += w * es
        var += w * (vs + es ** 2) - (w * es) ** 2
    return {"mean": mean, "sd": float(np.sqrt(var)), "p_zero_war_years": float(np.prod(1 - pl.war_p))}
