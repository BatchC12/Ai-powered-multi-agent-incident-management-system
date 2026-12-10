# §4 Mechanism, Falsifiable Prediction, and Real-Log Carry-Over

## 1. Mechanism: Why $S_{\text{hyb}}$ Improves Retrieval

1. **Failure Mode of the 2015 Baseline:** When an incoming incident is worded differently or uses terms absent from the OWL hierarchy, $f$ fields score $m = 0$:
   $$\text{Sim} \le 3(4 - f); \quad f = 2 \implies \text{Sim} \le 6 < \tau = 9$$
   And when $f = 4$, $\text{Sim} = 0$ and the incident is never retrieved.
2. **Recovery via Dense Description Similarity:**
   $$S_{\text{hyb}} \ge (1 - \alpha) \cdot \cos^+\!\bigl(e(IQ_d), e(SI_d)\bigr) > 0 \quad \text{even when } \text{Sim} = 0$$

## 2. Pre-Registered Prediction & Falsification Criterion

- **Prediction:** MRR@5 increases over the 2015 baseline primarily on the subset where at least one field scores $m = 0$, with a smaller relative delta on incidents where all 4 fields match ($m \ge 1$), and optimal $\alpha \in (0, 1)$.
- **Falsification Criterion:** If the gain on the all-$m \ge 1$ subset equals or exceeds the $m = 0$ subset, or if optimal $\alpha = 1$, then the hypothesized recovery mechanism is falsified.

## 3. Carry-Over from 2015 Simulated Lab to Real ITSM Logs (UCI ServiceNow)

- **Dataset:** Amaral et al. (2018), *Incident management process enriched event log*, UCI ML Repository (`DOI: 10.24432/C57S4H`, CC BY 4.0) — **24,918 unique incidents**, **141,712 event rows**, **36 attributes**.
- **Empirical Audit of Anonymised Text:** All descriptive fields in `incident_event_log.csv` (`category`, `subcategory`, `u_symptom`, `cmdb_ci`, `closed_code`, `assignment_group`) are anonymised categorical codes (`Category 55`, `Subcategory 170`, `Symptom 72`, `code 5`); raw prose descriptions were stripped during UCI anonymisation.
- **Adaptation:**
  1. Build the 2-level `category -> subcategory` ontology tree directly from the UCI log to preserve directional $\subset$ and $\supset$ degrees.
  2. Extract the empirical $3 \times 3$ `impact x urgency -> priority` diagnostic matrix $g$ directly from the log.
  3. Evaluate 5-split `MRR@5` and `Recall@k` both on UCI structured descriptors and on natural-language incident descriptions (MA-IMS IMDB + `WorkflowPerturb`).
