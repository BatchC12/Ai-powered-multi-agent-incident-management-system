# §3 Hybrid Similarity Delta, Ablation Design, and Cost Analysis

## 1. Baseline vs. Hybrid Similarity ($S_{\text{hyb}}$)

- **Baseline (Latrache et al., 2015):**
  $$\text{Sim}(IQ, SI) = \sum_{k \in \{O,T,S,P\}} w_k \cdot m(IQ_k, SI_k)$$
- **Hybrid Similarity (Ours):**
  $$S_{\text{hyb}}(IQ, SI) = \alpha \cdot \frac{\sum_{k \in \{O,T,S,P\}} w_k \cdot m(IQ_k, SI_k)}{3 \sum_{k \in \{O,T,S,P\}} w_k} + (1 - \alpha) \cdot \cos^+\!\bigl(e(IQ_d), e(SI_d)\bigr)$$
  where $w_k$ and $\alpha \in [0, 1]$ are fitted by grid search on a validation split, and $e(\cdot) \in \mathbb{R}^{384}$ is a frozen `all-MiniLM-L6-v2` encoder.
- **Recovery Property:** Setting $\alpha = 1$ with hand-fixed $w_k = (1, 1, 1, 1)$ recovers $\text{Sim}/12$, reproducing the exact 2015 ranking.

## 2. Four-Row Ablation Protocol

1. **Baseline ($\alpha = 1$, hand-fixed $w_k$):** Reference 2015 ontology-only ranking.
2. **+ Text term only ($\alpha = 0$):** Pure dense sentence-embedding retrieval.
3. **+ Fitted $w_k$ only ($\alpha = 1$):** Isolates the effect of weight optimization on the 4-tuple ontology fields.
4. **Full method (fitted $\alpha$ and $w_k$):** Combines directional ontology matching with semantic description retrieval.

## 3. Cost Derivation (Hand-Derived & Measured)

- **Parameters:** $P_{\text{frozen}} \approx 22.7\text{M}$ (`all-MiniLM-L6-v2`), plus $1$ fitted scalar ($\alpha$) and $4$ fitted weights ($w_k$).
- **Embedding Cache Memory ($N = 24{,}918$, $d = 384$, fp32):**
  $$N \cdot d \cdot 4\text{ B} = 24{,}918 \times 384 \times 4\text{ B} \approx 38.27\text{ MB}$$
- **Encoder Footprint (fp32):** $22.7\text{M} \times 4\text{ B} \approx 90.8\text{ MB}$ (total $\approx 129\text{ MB}$).
- **Compute per Query:**
  - Ontology field scan: $4N = 99{,}672$ field comparisons.
  - Cosine dot products: $N \cdot d = 9{,}568{,}512 \approx 9.57\text{M}$ multiply-adds.
  - One encoder pass ($L = 64$ tokens): $\approx 2 \cdot P \cdot L \approx 2.9\text{ GFLOPs}$.
