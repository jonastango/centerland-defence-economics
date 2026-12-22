"""Decision theory on an affine cost model (Workstream B).

Notation
  K portfolios, 5 stakeholders, 5 years.
  P      (5, 5)  stakeholder paths, row s = p_s (decimals, 2027-2031).
  S      (K,)    total spend of portfolio k.
  L      (K, 5)  L[k, t] = d_t * exposure_t for portfolio k.
  C_k(p) = S_k + L_k . p                    (affine in the path p)
  w on the simplex  ->  p(w) = w @ P        (a weighted pool of stakeholder forecasts)
  C_k(w) = S_k + L_k . (P^T w) = sum_s w_s C_k(p_s)   because sum_s w_s = 1.
So the cost of every portfolio is an affine function of the weights, and its value at w is the w-weighted
average of its costs under the five stakeholders. Everything below is exact arithmetic on the K x 5 matrix
V[k, s] = C_k(p_s), except the Dirichlet shares, which are Monte Carlo estimates.

All regrets are measured against the best portfolio *in the candidate set*, not against a true optimum.
"""
from __future__ import annotations

import numpy as np
from scipy.optimize import linprog


# ----------------------------------------------------------------------------------------- basic objects
def stakeholder_cost_matrix(S: np.ndarray, L: np.ndarray, P: np.ndarray) -> np.ndarray:
    """V[k, s] = total cost of portfolio k if stakeholder s's forecast is used."""
    return S[:, None] + L @ P.T


def costs_at_weights(V: np.ndarray, W: np.ndarray) -> np.ndarray:
    """Costs (K, n) at n weight vectors W (n, 5). Exact, by affinity: C(w) = V @ w."""
    return V @ np.atleast_2d(W).T


def regret(Cw: np.ndarray) -> np.ndarray:
    """Regret (K, n): cost minus the best cost in the set, column by column. Always >= 0."""
    return Cw - Cw.min(axis=0, keepdims=True)


# ----------------------------------------------------------------------------------------- Dirichlet
def dirichlet_summary(V: np.ndarray, alpha: float, n: int, seed: int, focus: int, baseline: int = 0) -> dict:
    """Monte Carlo over w ~ Dirichlet(alpha, ..., alpha).

    Returns the share of draws in which each portfolio is best (with binomial standard errors), and for the
    portfolio ``focus``: P(best), mean / 95th-percentile / max regret, and P(it beats ``baseline``)."""
    rng = np.random.default_rng(seed)
    W = rng.dirichlet(np.full(V.shape[1], alpha), size=n)
    Cw = costs_at_weights(V, W)
    R = regret(Cw)
    best = Cw.argmin(axis=0)
    share = np.bincount(best, minlength=V.shape[0]) / n
    rf = R[focus]
    return {
        "alpha": alpha, "n_draws": n, "seed": seed,
        "share_best": share, "share_best_se": np.sqrt(share * (1 - share) / n),
        "focus_p_best": float(share[focus]),
        "focus_mean_regret": float(rf.mean()), "focus_mean_regret_se": float(rf.std(ddof=1) / np.sqrt(n)),
        "focus_median_regret": float(np.median(rf)),
        "focus_p95_regret": float(np.quantile(rf, 0.95)), "focus_max_regret_sampled": float(rf.max()),
        "focus_p_beats_baseline": float((Cw[focus] < Cw[baseline]).mean()),
        "mean_regret_all": R.mean(axis=1), "p95_regret_all": np.quantile(R, 0.95, axis=1),
        "focus_regret_draws": rf, "max_regret_sampled_all": R.max(axis=1),
    }


# ----------------------------------------------------------------------------------------- minimax regret
def max_regret_over_simplex(V: np.ndarray) -> np.ndarray:
    """Exact maximum regret of each portfolio over the whole simplex.

    R_k(w) = V_k.w - min_j V_j.w is (affine) + (convex: minus a minimum of affine functions) = convex in w.
    A convex function on a polytope attains its maximum at a vertex, and the simplex's vertices are the five
    'one stakeholder is right' points. So the maximum over the simplex equals the maximum over stakeholders."""
    return regret(V).max(axis=1)


def minimax_regret_pure(V: np.ndarray) -> tuple[int, float, np.ndarray]:
    mr = max_regret_over_simplex(V)
    k = int(mr.argmin())
    return k, float(mr[k]), mr


def minimax_regret_mixed(V: np.ndarray) -> tuple[np.ndarray, float]:
    """LP: choose a probability mixture x over portfolios to minimise max_s [ sum_k x_k V[k,s] - min_j V[j,s] ].
    (Regret of a mixture is still convex in w, so checking the five vertices is again exact.) A real
    portfolio cannot be 'mixed'; this is a lower bound on what any randomised or blended choice could reach."""
    K, nS = V.shape
    m = V.min(axis=0)
    c = np.r_[np.zeros(K), 1.0]
    A_ub = np.c_[V.T, -np.ones(nS)]                # sum_k x_k V[k,s] - t <= m_s
    A_eq = np.r_[np.ones(K), 0.0][None, :]
    res = linprog(c, A_ub=A_ub, b_ub=m, A_eq=A_eq, b_eq=[1.0], bounds=[(0, None)] * K + [(None, None)],
                  method="highs")
    assert res.success, res.message
    return res.x[:K], float(res.x[K])


# ----------------------------------------------------------------------------------------- value of information
def evpi_discrete(V: np.ndarray, prior: np.ndarray) -> dict:
    """EVPI about which stakeholder is right, with prior probabilities ``prior`` over stakeholders.

    Without information: pick the k minimising E[cost] = sum_s prior_s V[k,s]  (= cost at the pooled forecast
    sum_s prior_s p_s, by linearity). With perfect information: learn s, then pick argmin_k V[k,s]."""
    exp_cost = V @ prior
    k0 = int(exp_cost.argmin())
    with_info = float(prior @ V.min(axis=0))
    return {"best_without_info": k0, "expected_cost_without_info": float(exp_cost[k0]),
            "expected_cost_with_perfect_info": with_info, "evpi": float(exp_cost[k0] - with_info),
            "best_given_stakeholder": V.argmin(axis=0)}


def evsi_symmetric_signal(V: np.ndarray, prior: np.ndarray, accuracy: float) -> float:
    """Expected value of *imperfect* information from an intelligence signal that names the right stakeholder
    with probability ``accuracy`` and each wrong one with probability (1 - accuracy)/4.

    For each possible signal: update the prior by Bayes' rule, choose the portfolio with the lowest posterior
    expected cost, and average the true expected cost over signals. accuracy = 0.2 is pure noise (value 0);
    accuracy = 1 is perfect information (value = EVPI)."""
    nS = V.shape[1]
    lik = np.full((nS, nS), (1 - accuracy) / (nS - 1))           # lik[signal, truth]
    np.fill_diagonal(lik, accuracy)
    no_info = float((V @ prior).min())
    total = 0.0
    for sig in range(nS):
        joint = lik[sig] * prior                                  # P(signal, truth)
        if joint.sum() <= 0:
            continue
        k = int((V @ joint).argmin())                             # same argmin as posterior expected cost
        total += float(V[k] @ joint)
    return no_info - total


def evpi_dirichlet(V: np.ndarray, alpha: float, n: int, seed: int) -> dict:
    """EVPI when the 'true' weight vector is uncertain, w ~ Dirichlet(alpha): learn w exactly before choosing.
    Without information the best fixed choice minimises E[C_k(w)] = C_k(E w) = cost at the equal-weight pool."""
    rng = np.random.default_rng(seed)
    W = rng.dirichlet(np.full(V.shape[1], alpha), size=n)
    Cw = costs_at_weights(V, W)
    exp_cost = V.mean(axis=1)                    # E[w] = (1/5, ..., 1/5) for a symmetric Dirichlet
    k0 = int(exp_cost.argmin())
    best = Cw.min(axis=0)
    return {"alpha": alpha, "best_without_info": k0, "evpi": float(exp_cost[k0] - best.mean()),
            "evpi_se": float(best.std(ddof=1) / np.sqrt(n))}


# ----------------------------------------------------------------------------------------- break-evens
def savings_by_stakeholder(V: np.ndarray, k: int, baseline: int = 0) -> np.ndarray:
    """Delta_s = cost of baseline (do nothing) - cost of portfolio k, under stakeholder s."""
    return V[baseline] - V[k]


def two_point_breakeven(d_low: float, d_high: float) -> float:
    """Weight h on 'high' (rest on 'low') at which h d_high + (1 - h) d_low = 0."""
    return -d_low / (d_high - d_low)


def scaling_breakeven(S_k: float, a_k: float, S_0: float, a_0: float) -> float:
    """lambda at which S_k + lambda a_k = S_0 + lambda a_0 (costs along the path lambda * p)."""
    return (S_k - S_0) / (a_0 - a_k)


def lower_envelope(S: np.ndarray, a: np.ndarray, lam_max: float) -> list[tuple[float, float, int]]:
    """Exact lower envelope of the lines S_k + lambda a_k on [0, lam_max]: list of (from, to, k)."""
    out, lam = [], 0.0
    k = int(np.lexsort((a, S + lam * a))[0])
    while lam < lam_max:
        cross = [((S[j] - S[k]) / (a[k] - a[j]), j) for j in range(len(S)) if a[j] < a[k] - 1e-12]
        cross = [(x, j) for x, j in cross if x > lam + 1e-12]
        if not cross:
            out.append((lam, lam_max, k)); break
        x = min(c[0] for c in cross)
        j = min((c for c in cross if abs(c[0] - x) < 1e-9), key=lambda c: a[c[1]])[1]
        out.append((lam, min(x, lam_max), k))
        lam, k = x, j
    return out
