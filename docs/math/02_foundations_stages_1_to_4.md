# Foundations: Pipeline Stages 1–4

## Stage 1 — Detect and Represent the Incident
- **Role:** Raw log or GUI report $e \to$ 4-tuple incident query $IQ \in C_O \times C_T \times C_S \times C_P$.
- **Equations:**
  1. $IQ = (IQ_O, IQ_T, IQ_S, IQ_P) = \phi(e)$
  2. $\text{IMDB} = \{ (SI_j, r_j) : j = 1, \dots, N \}$
  3. $IQ_k, SI_k \in C_k, \quad k \in \{O, T, S, P\}$
- **Number Check:** Scanning $N = 24{,}918$ incidents performs $4N = 99{,}672$ field comparisons.

## Stage 2 — Concept Match Degree
- **Role:** Two concepts $a \in IQ_k, b \in SI_k \to$ match degree $m(a, b) \in \{0, 1, 2, 3\}$.
- **Equations:**
  1. $m(a, b) = 3 \text{ if } a = b;\; 2 \text{ if } a \subset b;\; 1 \text{ if } a \supset b;\; 0 \text{ otherwise}$
  2. $a \subset b \iff a$ is a subclass of $b$ in the OWL ontology
  3. $0 \le \sum_k m(IQ_k, SI_k) \le 12$ (unweighted)
- **Number Check:** With `LaserPrinter` $\subset$ `Printer`, $m(\text{LaserPrinter}, \text{Printer}) = 2$, $m(\text{Printer}, \text{LaserPrinter}) = 1$, $m(\text{Printer}, \text{Printer}) = 3$, $m(\text{Printer}, \text{Browser}) = 0$.

## Stage 3 — Weighted Similarity and Threshold
- **Role:** Four degrees and weights $\to$ score $\text{Sim}$ and class (`exact` / `possible` / `rejected`).
- **Equations:**
  1. $\text{Sim}(IQ, SI) = \sum_{k \in \{O,T,S,P\}} w_k \cdot m(IQ_k, SI_k)$
  2. $\text{class}(SI) = \text{exact if } \text{Sim} > \tau;\; \text{possible if } 0 < \text{Sim} \le \tau;\; \text{rejected if } \text{Sim} = 0$
  3. $SI^* = \arg\max_{SI \in \text{exact}} \text{Sim}(IQ, SI), \quad \text{answer} = r(SI^*)$

## Stage 4 — Diagnose, Set SLA Time, and Route
- **Role:** Incident class + CMDB impact/urgency $\to$ severity, SLA window, and support agent team.
- **Equations:**
  1. $\text{sev} = g(\text{impact}, \text{urgency})$
  2. $t_{\max} = \text{SLA}(\text{sev})$
  3. $a = \text{route}(c, \text{sev})$
- **Number Check:** The $3 \times 3$ impact–urgency grid in UCI ServiceNow has $9$ cells, letting $g$ be verified empirically from the event log.
