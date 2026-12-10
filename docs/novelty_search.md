# Novelty Search Log

- **Search Date:** 2026-12-10
- **Sources Searched:** arXiv, IEEE Xplore / IEEE Access, Microsoft Research, UCI Machine Learning Repository, Hugging Face
- **Search Queries:**
  1. `"LLM multi-agent incident management ITIL semantic incident matching embeddings"`
  2. `"multi-agent LLM root cause analysis cloud incidents historical incidents"`
  3. `"incident management process enriched event log ITSM dataset"`

## Prior Art Comparison

| Paper | What It Does | What It Leaves Open for Us |
| --- | --- | --- |
| **Latrache, Nfaoui & Boumhidi (IEEE, 2015)** — Base Paper | ITIL-aligned multi-agent system (user, supervisor, incident, diagnostic, support, admin agents) on JADE; matches incidents on 4 ontology fields (`object`, `type`, `service`, `problem`). | Reports no accuracy figures, uses no free-text incident description, and uses no language model. Printed `Sim` equation omits $w_k$ and words plugin/subsume directions loosely. |
| **Las-Casas et al., LLexus (Microsoft, 2024)** | LLM planner turns troubleshooting guides (TSGs) into executable plans; an executor runs them. | Requires an existing TSG per incident type; does not search or rank past resolved incidents via ITIL ontology degrees. |
| **OpsAgent (arXiv:2510.24145)** | Multi-agent LLM system for cloud observability incidents; retrieves past experience by dense embedding similarity. | Operates on cloud telemetry (metrics, logs, traces) rather than ITSM tickets; has no ITIL process alignment or directional OWL ontology matching. |
| **Kubiak & Rass (IEEE Access, 2018)** | Survey of data-driven methods for IT Service Management, including ticket text analysis. DOI: `10.1109/ACCESS.2018.2875975`. | Survey only: no multi-agent system and no ITIL-aligned ontology matching baseline to compare against. |

## Verdict

No prior paper identified in this search combines directional ITIL OWL ontology match degrees (`exact = 3`, `plugin = 2`, `subsume = 1`, `fail = 0`) with a dense text-embedding similarity term $\cos^+(e(IQ_d), e(SI_d))$ and evaluates ranked retrieval accuracy (`MRR@5`, `Recall@k`) with ablations on real ITSM incident data.
