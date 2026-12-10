# §1–2 Notation and Formal Problem Statement

## 1. Notation Table

| Symbol | Meaning | Shape or Range |
| --- | --- | --- |
| $IQ, SI$ | Query incident; stored resolved incident | 4-tuple over fields $O, T, S, P$ + description $d$ |
| $k$ | Field index: Object, Type, Service, Problem | $k \in \{O, T, S, P\}$ |
| $m(a, b)$ | Concept match degree | $\{0, 1, 2, 3\}$ |
| $w_k$ | Field weight (hand-fixed in 2015; fitted in ours) | $\mathbb{R}_{>0}$, 4 values |
| $\tau$ | Exact-match threshold | $\mathbb{R}_{>0}$ |
| $N$ | Stored resolved incidents in the IMDB | $\mathbb{N}$ ($24{,}918$ unique incidents in UCI log) |
| $\alpha$ | Mix weight between ontology score and text score | $[0, 1]$ |
| $e(\cdot)$ | Frozen sentence encoder on description $d$ | $\mathbb{R}^d$, $d = 384$ (`all-MiniLM-L6-v2`) |
| $\cos^+(u, v)$ | Clamped cosine similarity $\max(0, \cos(u, v))$ | $[0, 1]$ |

## 2. Formal Problem Statement

- **Task:** Rank stored resolved incidents $SI \in \text{IMDB}$ for an incoming incident query $IQ$.
- **Data Assumptions:**
  - $\text{IMDB}$ = training partition of an incident-level split.
  - Queries $Q$ = held-out test incidents across 5 repeated splits.
  - Relevant = stored incident sharing the same ground-truth resolution class (e.g., `closed_code` in UCI ServiceNow or service/problem class in ITIL IMDB).
- **Objective:**
  $$SI^* = \arg\max_{SI \in \text{IMDB}} S_{\text{hyb}}(IQ, SI)$$
  Choose $(w, \alpha)$ via grid search on a validation split to maximize **MRR@5**.
- **Metrics:**
  $$\text{MRR@5} = \frac{1}{|Q|} \sum_{q \in Q} \frac{1}{\text{rank}_q} \quad (0 \text{ if no relevant incident in top } 5)$$
  Also evaluate **Recall@1**, **Recall@5**, and **Recall@10**.
- **Testable Hypothesis:** On held-out incidents, $S_{\text{hyb}}$ ($0 < \alpha < 1$) outperforms the 2015 baseline ($\alpha = 1$) on MRR@5 by more than the split-to-split standard deviation over 5 splits, with the largest gain on incidents where at least one ontology field scores $m = 0$.
