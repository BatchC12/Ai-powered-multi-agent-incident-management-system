"""
Dataset Intelligence & ML Problem-Solving Engine for MA-IMS.

Integrates three real-world incident & workflow datasets:
1. microsoft/WorkflowPerturb (Hugging Face) — Multi-agent workflow robustness & playbook stress-testing.
2. Dataset of United States Incident Management Situation Reports 2007-2026 (Figshare 33406060) —
   Historical national/GACC/wildfire situation reports, preparedness & resource forecasting.
3. Microsoft Security Incident Prediction / GUIDE (Kaggle) — SOC alert triage, MITRE ATT&CK
   mapping, and guided remediation (ingested via user Kaggle API key or CSV upload).
"""
from __future__ import annotations

import logging
import math
import os
import random
import re
import zipfile
from collections import Counter
from typing import Any, Dict, List, Optional, Tuple

import numpy as np
import pandas as pd
import requests
from sklearn.ensemble import RandomForestClassifier, RandomForestRegressor
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.metrics import accuracy_score, f1_score
from sklearn.metrics.pairwise import cosine_similarity
from sklearn.model_selection import train_test_split
from sklearn.preprocessing import OrdinalEncoder

logger = logging.getLogger(__name__)

DATASETS_ROOT = os.path.abspath(
    os.path.join(os.path.dirname(__file__), "..", "..", "datasets")
)
WORKFLOW_PERTURB_DIR = os.path.join(DATASETS_ROOT, "workflow_perturb")
US_IMSR_DIR = os.path.join(DATASETS_ROOT, "us_imsr")
MICROSOFT_GUIDE_DIR = os.path.join(DATASETS_ROOT, "microsoft_guide")


def _safe_float(val: Any, default: float = 0.0) -> float:
    try:
        f = float(val)
        return default if (math.isnan(f) or math.isinf(f)) else round(f, 4)
    except (TypeError, ValueError):
        return default


def _safe_int(val: Any, default: int = 0) -> int:
    try:
        f = float(val)
        return default if (math.isnan(f) or math.isinf(f)) else int(round(f))
    except (TypeError, ValueError):
        return default


def _parse_workflow_nodes(text: str) -> List[str]:
    """Extract ordered step descriptions from a WorkflowPerturb Node/Edge string."""
    if not isinstance(text, str) or not text.strip():
        return []
    nodes: List[str] = []
    for line in text.splitlines():
        line_s = line.strip()
        if not line_s:
            continue
        if line_s.lower().startswith("edge:") or line_s.lower().startswith("edges:"):
            break
        m = re.match(r"^(?:node\s*)?\d+\s*[:.)\-]\s*(.+)$", line_s, re.IGNORECASE)
        if m:
            nodes.append(m.group(1).strip())
        elif not line_s.lower().startswith("node"):
            nodes.append(line_s)
    return nodes


def _kendall_tau_lists(ref_len: int, cand_indices: List[int]) -> float:
    """Compute normalized Kendall tau rank correlation for matched step indices."""
    n = len(cand_indices)
    if n < 2 or ref_len < 2:
        return 1.0 if n >= 1 else 0.0
    concordant = 0
    discordant = 0
    for i in range(n):
        for j in range(i + 1, n):
            if cand_indices[i] < cand_indices[j]:
                concordant += 1
            elif cand_indices[i] > cand_indices[j]:
                discordant += 1
    total_pairs = n * (n - 1) / 2.0
    return round((concordant - discordant) / total_pairs, 4) if total_pairs > 0 else 1.0


class WorkflowPerturbService:
    """
    Loads microsoft/WorkflowPerturb CSVs and provides:
    - Calibrated benchmark reporting across perturbation types & severities
    - Multi-agent resolution workflow stress-testing & robustness scoring
    """

    PERTURBATION_FILES = {
        "missing_step": "missing_step.csv",
        "compressed_steps": "compressed_steps.csv",
        "change_in_description": "change_in_description.csv",
    }

    def __init__(self, data_dir: str = WORKFLOW_PERTURB_DIR):
        self.data_dir = data_dir
        self._agg_df: Optional[pd.DataFrame] = None
        self._summary_cache: Optional[Dict[str, Any]] = None
        self._records_cache: Dict[str, pd.DataFrame] = {}

    def is_available(self) -> bool:
        return os.path.exists(os.path.join(self.data_dir, "aggregate_metrics_by_severity.csv"))

    def _get_agg_df(self) -> pd.DataFrame:
        if self._agg_df is None:
            agg_path = os.path.join(self.data_dir, "aggregate_metrics_by_severity.csv")
            if os.path.exists(agg_path):
                self._agg_df = pd.read_csv(agg_path)
            else:
                self._agg_df = pd.DataFrame()
        return self._agg_df

    def _load_split(self, ptype: str, full: bool = False) -> pd.DataFrame:
        filename = self.PERTURBATION_FILES.get(ptype)
        if not filename:
            return pd.DataFrame()
        path = os.path.join(self.data_dir, filename)
        if not os.path.exists(path):
            return pd.DataFrame()

        cache_key = f"{ptype}:{'full' if full else 'meta'}"
        if cache_key in self._records_cache:
            return self._records_cache[cache_key]

        cols = (
            None
            if full
            else [
                "source",
                "perturbation_type",
                "perturbation_percent",
                "num_nodes",
                "expected_nodes_after",
                "graph_f1",
                "chain_f1",
                "node_cosine_similarity",
                "bleu_score",
                "gleu_score",
                "bertscore",
                "kendall_tau",
                "llm_judge_score",
                "llm_judge_score_normalized",
                "llm_judge_reason",
                "expected_answer",
                "perturbed_answer",
            ]
        )
        df = pd.read_csv(path, usecols=cols)
        self._records_cache[cache_key] = df
        return df

    def get_summary(self) -> Dict[str, Any]:
        if self._summary_cache is not None:
            return self._summary_cache

        agg_df = self._get_agg_df()
        total_variants = 0
        domain_counts: Counter = Counter()
        files_present: List[str] = []

        for ptype, fname in self.PERTURBATION_FILES.items():
            fpath = os.path.join(self.data_dir, fname)
            if os.path.exists(fpath):
                files_present.append(fname)
                meta_df = pd.read_csv(fpath, usecols=["source", "perturbation_percent"])
                total_variants += len(meta_df)
                for src, cnt in meta_df["source"].value_counts().items():
                    domain_counts[str(src)] += int(cnt)

        aggregate_rows = agg_df.to_dict(orient="records") if not agg_df.empty else []

        self._summary_cache = {
            "dataset_id": "microsoft/WorkflowPerturb",
            "status": "loaded" if files_present else "missing",
            "source_url": "https://huggingface.co/datasets/microsoft/WorkflowPerturb",
            "paper": "WorkflowPerturb: Calibrated Stress Tests for Evaluating Multi-Agent Workflow Metrics (EMNLP / arXiv:2602.17990)",
            "files_present": files_present,
            "golden_workflows": 4973 if files_present else 0,
            "total_perturbed_variants": total_variants,
            "domain_distribution": dict(domain_counts.most_common()),
            "aggregate_metrics": aggregate_rows,
        }
        return self._summary_cache

    def query_records(
        self,
        perturbation_type: str = "missing_step",
        perturbation_percent: Optional[int] = None,
        source: Optional[str] = None,
        search: Optional[str] = None,
        limit: int = 20,
    ) -> List[Dict[str, Any]]:
        df = self._load_split(perturbation_type, full=False)
        if df.empty:
            return []

        filtered = df
        if perturbation_percent is not None:
            filtered = filtered[filtered["perturbation_percent"] == perturbation_percent]
        if source:
            filtered = filtered[filtered["source"] == source]
        if search:
            q = search.lower()
            mask = (
                filtered["expected_answer"].astype(str).str.lower().str.contains(q, regex=False)
                | filtered["llm_judge_reason"].astype(str).str.lower().str.contains(q, regex=False)
            )
            filtered = filtered[mask]

        subset = filtered.head(limit)
        records: List[Dict[str, Any]] = []
        for idx, row in subset.iterrows():
            records.append(
                {
                    "row_index": int(idx),
                    "source": str(row.get("source", "")),
                    "perturbation_type": str(row.get("perturbation_type", perturbation_type)),
                    "perturbation_percent": _safe_int(row.get("perturbation_percent")),
                    "num_nodes": _safe_int(row.get("num_nodes")),
                    "expected_nodes_after": _safe_int(row.get("expected_nodes_after")),
                    "graph_f1": _safe_float(row.get("graph_f1")),
                    "chain_f1": _safe_float(row.get("chain_f1")),
                    "node_cosine_similarity": _safe_float(row.get("node_cosine_similarity")),
                    "kendall_tau": _safe_float(row.get("kendall_tau")),
                    "llm_judge_score": _safe_float(row.get("llm_judge_score")),
                    "llm_judge_reason": str(row.get("llm_judge_reason", "")),
                    "expected_answer": str(row.get("expected_answer", ""))[:900],
                    "perturbed_answer": str(row.get("perturbed_answer", ""))[:900],
                }
            )
        return records

    def stress_test_workflow(
        self,
        steps: List[str],
        perturbation_type: str = "missing_step",
        perturbation_percent: int = 30,
        workflow_name: str = "ITIL Resolution Playbook",
    ) -> Dict[str, Any]:
        """
        Apply a calibrated WorkflowPerturb stress test to a list of workflow steps
        and benchmark the resulting resilience scores against the 44,757-variant dataset.
        """
        clean_steps = [s.strip() for s in steps if s and s.strip()]
        if len(clean_steps) < 2:
            clean_steps = [
                "Verify service health telemetry and CMDB configuration item dependencies",
                "Isolate affected endpoint or service instance and capture diagnostic logs",
                "Apply verified remediation patch or configuration rollback",
                "Validate service SLA restoration and record solution in IMDB",
            ]

        n = len(clean_steps)
        k_perturb = max(1, int(round(n * (perturbation_percent / 100.0))))
        k_perturb = min(k_perturb, max(1, n - 1))

        rng = random.Random(42 + n + perturbation_percent)
        kept_indices = list(range(n))
        perturbed_steps: List[str] = []

        if perturbation_type == "missing_step":
            drop_set = set(rng.sample(range(n), k_perturb))
            kept_indices = [i for i in range(n) if i not in drop_set]
            perturbed_steps = [clean_steps[i] for i in kept_indices]
        elif perturbation_type == "compressed_steps":
            # Merge adjacent steps into fewer coarse steps
            step_size = max(2, int(math.ceil(n / max(1, n - k_perturb))))
            idx = 0
            kept_indices = []
            while idx < n:
                chunk = clean_steps[idx : idx + step_size]
                perturbed_steps.append(" AND ".join(chunk))
                kept_indices.append(idx)
                idx += step_size
        else:  # change_in_description
            change_set = set(rng.sample(range(n), k_perturb))
            synonyms = {
                "verify": "confirm",
                "check": "inspect",
                "restart": "bounce",
                "service": "daemon",
                "logs": "telemetry",
                "error": "fault",
                "validate": "attest",
                "database": "datastore",
                "network": "connectivity",
            }
            for i, st in enumerate(clean_steps):
                if i in change_set:
                    words = st.split()
                    new_words = [synonyms.get(w.lower(), w) for w in words]
                    perturbed_steps.append(" ".join(new_words))
                else:
                    perturbed_steps.append(st)

        # Compute TF-IDF cosine similarity matrix between golden steps and perturbed steps
        vectorizer = TfidfVectorizer(ngram_range=(1, 2))
        matrix = vectorizer.fit_transform(clean_steps + perturbed_steps)
        golden_vecs = matrix[:n]
        pert_vecs = matrix[n:]
        sim_mat = cosine_similarity(golden_vecs, pert_vecs)

        matched_golden = 0
        matched_order: List[int] = []
        best_sims: List[float] = []
        for gi in range(n):
            row_sims = sim_mat[gi]
            best_j = int(np.argmax(row_sims))
            best_val = float(row_sims[best_j])
            best_sims.append(best_val)
            if best_val >= 0.35:
                matched_golden += 1
                matched_order.append(best_j)

        precision = matched_golden / max(len(perturbed_steps), 1)
        recall = matched_golden / max(n, 1)
        graph_f1 = (2 * precision * recall / (precision + recall)) if (precision + recall) > 0 else 0.0

        # Chain F1 checks preserved edge transitions
        golden_edges = set(zip(range(n - 1), range(1, n)))
        pert_edges = set()
        for a, b in zip(matched_order[:-1], matched_order[1:]):
            if b >= a:
                pert_edges.add((a, b))
        edge_prec = len(pert_edges) / max(len(perturbed_steps) - 1, 1) if len(perturbed_steps) > 1 else (1.0 if n == 1 else 0.0)
        edge_rec = len(pert_edges) / max(len(golden_edges), 1)
        chain_f1 = (2 * edge_prec * edge_rec / (edge_prec + edge_rec)) if (edge_prec + edge_rec) > 0 else 0.0

        node_cos = float(np.mean(best_sims)) if best_sims else 0.0
        kendall = _kendall_tau_lists(n, matched_order)

        # Compare against calibrated WorkflowPerturb baseline
        agg_df = self._get_agg_df()
        baseline_row: Dict[str, Any] = {}
        if not agg_df.empty:
            match_df = agg_df[
                (agg_df["perturbation_type"] == perturbation_type)
                & (agg_df["perturbation_percent"] == perturbation_percent)
            ]
            if not match_df.empty:
                baseline_row = match_df.iloc[0].to_dict()

        baseline_gf1 = _safe_float(baseline_row.get("graph_f1_mean"), 0.75)
        resilience_delta = round(graph_f1 - baseline_gf1, 4)

        if graph_f1 >= 0.85:
            grade = "HIGH_RESILIENCE"
            recommendation = (
                "Playbook exhibits strong structural redundancy and clear step boundaries under perturbation."
            )
        elif graph_f1 >= 0.65:
            grade = "MODERATE_RESILIENCE"
            recommendation = (
                "Playbook is vulnerable to step omission or compression; add explicit verification and rollback checkpoints."
            )
        else:
            grade = "FRAGILE_WORKFLOW"
            recommendation = (
                "Critical step loss degrades workflow integrity below benchmark tolerances. Expand into atomic, verifiable subtasks."
            )

        golden_edges_str = ["(START,1)"] + [f"({i+1},{i+2})" for i in range(n - 1)] + [f"({n},END)"]
        pert_n = len(perturbed_steps)
        pert_edges_str = ["(START,1)"] + [f"({i+1},{i+2})" for i in range(pert_n - 1)] + [f"({pert_n},END)"]

        return {
            "workflow_name": workflow_name,
            "perturbation_type": perturbation_type,
            "perturbation_percent": perturbation_percent,
            "golden_steps": clean_steps,
            "perturbed_steps": perturbed_steps,
            "golden_topology": " ".join(golden_edges_str),
            "perturbed_topology": " ".join(pert_edges_str),
            "metrics": {
                "graph_f1": round(graph_f1, 4),
                "chain_f1": round(chain_f1, 4),
                "node_cosine_similarity": round(node_cos, 4),
                "kendall_tau": round(kendall, 4),
            },
            "benchmark_baseline": {
                "graph_f1_mean": baseline_gf1,
                "chain_f1_mean": _safe_float(baseline_row.get("chain_f1_mean"), 0.75),
                "node_cosine_similarity_mean": _safe_float(baseline_row.get("node_cosine_similarity_mean"), 0.80),
                "kendall_tau_mean": _safe_float(baseline_row.get("kendall_tau_mean"), 0.60),
                "llm_judge_score_normalized_mean": _safe_float(
                    baseline_row.get("llm_judge_score_normalized_mean"), 0.50
                ),
            },
            "resilience_delta_vs_benchmark": resilience_delta,
            "resilience_grade": grade,
            "recommendation": recommendation,
        }


class USIMSRService:
    """
    Loads the 2007-2026 United States Incident Management Situation Reports (Figshare 33406060)
    and provides multi-year analytics + scikit-learn Preparedness Level & Resource Forecasting.
    """

    CITATION = (
        "Nguyen, D., Belval, E.J., Wei, Y. et al. Dataset of United States Incident Management "
        "Situation Reports from 2007 to 2021. Sci Data 11, 23 (2024). "
        "https://doi.org/10.1038/s41597-023-02876-8 (CC BY 4.0)"
    )

    def __init__(self, data_dir: str = US_IMSR_DIR):
        self.data_dir = data_dir
        self._nat_df: Optional[pd.DataFrame] = None
        self._gacc_df: Optional[pd.DataFrame] = None
        self._res_df: Optional[pd.DataFrame] = None
        self._wf_df: Optional[pd.DataFrame] = None
        self._summary_cache: Optional[Dict[str, Any]] = None
        self._pl_model: Optional[RandomForestClassifier] = None
        self._res_model: Optional[RandomForestRegressor] = None
        self._gacc_encoder: Optional[OrdinalEncoder] = None
        self._model_metrics: Dict[str, Any] = {}

    def is_available(self) -> bool:
        return os.path.exists(os.path.join(self.data_dir, "national_activity.csv"))

    def _load_tables(self):
        if self._nat_df is None:
            nat_path = os.path.join(self.data_dir, "national_activity.csv")
            if os.path.exists(nat_path):
                df = pd.read_csv(nat_path)
                df["year"] = df["imsr_date"].astype(str).str[:4]
                self._nat_df = df
            else:
                self._nat_df = pd.DataFrame()

        if self._gacc_df is None:
            gacc_path = os.path.join(self.data_dir, "gacc_activity.csv")
            if os.path.exists(gacc_path):
                df = pd.read_csv(gacc_path, low_memory=False)
                df = df[[c for c in df.columns if not str(c).startswith("Unnamed")]]
                df["year"] = df["imsr_date"].astype(str).str[:4]
                self._gacc_df = df
            else:
                self._gacc_df = pd.DataFrame()

        if self._res_df is None:
            res_path = os.path.join(self.data_dir, "resource_summary.csv")
            if os.path.exists(res_path):
                df = pd.read_csv(res_path, low_memory=False)
                df["year"] = df["imsr_date"].astype(str).str[:4]
                self._res_df = df
            else:
                self._res_df = pd.DataFrame()

        if self._wf_df is None:
            wf_path = os.path.join(self.data_dir, "wildfire_activity.csv")
            if os.path.exists(wf_path):
                df = pd.read_csv(wf_path, encoding="latin-1", low_memory=False)
                df = df[[c for c in df.columns if not str(c).startswith("Unnamed")]]
                df["year"] = df["imsr_date"].astype(str).str[:4]
                self._wf_df = df
            else:
                self._wf_df = pd.DataFrame()

    def _ensure_models(self):
        self._load_tables()
        if self._pl_model is not None and self._res_model is not None:
            return
        if self._nat_df.empty or self._res_df.empty:
            return

        # 1. Train Preparedness Level Classifier on national_activity.csv
        nat = self._nat_df.copy()
        num_cols = [
            "new_fires",
            "new_large_fires",
            "contained_large_fires",
            "uncontained_large_fires",
            "area_command_teams",
            "nimos",
            "type_1_teams",
            "type_2_teams",
            "fire_use_teams",
            "complex_teams",
        ]
        for c in num_cols:
            nat[c] = pd.to_numeric(nat[c], errors="coerce").fillna(0)
        nat["preparedness_level"] = pd.to_numeric(nat["preparedness_level"], errors="coerce")
        nat = nat.dropna(subset=["preparedness_level"])
        nat["pl_int"] = nat["preparedness_level"].astype(int)
        nat["total_imts"] = (
            nat["area_command_teams"]
            + nat["nimos"]
            + nat["type_1_teams"]
            + nat["type_2_teams"]
            + nat["fire_use_teams"]
            + nat["complex_teams"]
        )

        X_pl = nat[["new_fires", "new_large_fires", "contained_large_fires", "uncontained_large_fires", "total_imts"]]
        y_pl = nat["pl_int"]
        X_tr, X_te, y_tr, y_te = train_test_split(X_pl, y_pl, test_size=0.2, random_state=42, stratify=y_pl)
        pl_clf = RandomForestClassifier(n_estimators=80, max_depth=10, random_state=42, n_jobs=-1)
        pl_clf.fit(X_tr, y_tr)
        y_pred = pl_clf.predict(X_te)
        self._pl_model = pl_clf

        # 2. Train Resource Demand Regressor on resource_summary.csv
        res = self._res_df.copy()
        for c in ["incidents", "cumulative_size", "crews", "engines", "helicopters", "personnel"]:
            res[c] = pd.to_numeric(res[c], errors="coerce").fillna(0)
        res["gacc_clean"] = res["gacc"].astype(str).str.strip().str.upper()
        enc = OrdinalEncoder(handle_unknown="use_encoded_value", unknown_value=-1)
        gacc_encoded = enc.fit_transform(res[["gacc_clean"]])
        self._gacc_encoder = enc

        X_res = pd.DataFrame({
            "gacc_enc": gacc_encoded.ravel(),
            "incidents": res["incidents"].values,
            "cumulative_size": res["cumulative_size"].values,
        })
        y_res = res[["personnel", "crews", "engines", "helicopters"]].values
        res_reg = RandomForestRegressor(n_estimators=60, max_depth=10, random_state=42, n_jobs=-1)
        res_reg.fit(X_res, y_res)
        self._res_model = res_reg

        self._model_metrics = {
            "preparedness_accuracy": round(float(accuracy_score(y_te, y_pred)), 4),
            "preparedness_f1_weighted": round(float(f1_score(y_te, y_pred, average="weighted")), 4),
            "national_training_rows": int(len(nat)),
            "resource_training_rows": int(len(res)),
        }

    def get_summary(self) -> Dict[str, Any]:
        if self._summary_cache is not None:
            return self._summary_cache

        self._load_tables()
        if self._nat_df.empty:
            return {
                "dataset_id": "us_imsr_2007_2026",
                "status": "missing",
                "source_url": "https://figshare.com/articles/dataset/Dataset_of_United_States_Incident_Management_Situation_Reports_from_2007_to_2026/33406060",
                "citation": self.CITATION,
            }

        nat = self._nat_df.copy()
        for c in ["preparedness_level", "new_fires", "new_large_fires", "contained_large_fires", "uncontained_large_fires"]:
            nat[c] = pd.to_numeric(nat[c], errors="coerce").fillna(0)

        yearly_df = (
            nat.groupby("year", as_index=False)
            .agg(
                reports=("imsr_date", "count"),
                new_fires=("new_fires", "sum"),
                new_large_fires=("new_large_fires", "sum"),
                max_uncontained=("uncontained_large_fires", "max"),
                avg_pl=("preparedness_level", "mean"),
                max_pl=("preparedness_level", "max"),
            )
            .sort_values("year")
        )
        yearly_trends = [
            {
                "year": str(r["year"]),
                "reports": int(r["reports"]),
                "new_fires": int(r["new_fires"]),
                "new_large_fires": int(r["new_large_fires"]),
                "max_uncontained": int(r["max_uncontained"]),
                "avg_pl": round(float(r["avg_pl"]), 2),
                "max_pl": int(r["max_pl"]),
            }
            for _, r in yearly_df.iterrows()
        ]

        pl_dist = {
            f"PL-{int(k)}": int(v)
            for k, v in nat["preparedness_level"].astype(int).value_counts().sort_index().items()
        }
        attack_dist = {
            str(k): int(v)
            for k, v in nat["initial_attack_activity"].fillna("UNKNOWN").value_counts().items()
        }

        res = self._res_df.copy()
        for c in ["incidents", "cumulative_size", "crews", "engines", "helicopters", "personnel"]:
            res[c] = pd.to_numeric(res[c], errors="coerce").fillna(0)
        res["gacc_clean"] = res["gacc"].astype(str).str.strip().str.upper()

        gacc_df = (
            res.groupby("gacc_clean", as_index=False)
            .agg(
                reports=("imsr_date", "count"),
                avg_incidents=("incidents", "mean"),
                peak_personnel=("personnel", "max"),
                peak_crews=("crews", "max"),
                peak_engines=("engines", "max"),
                peak_helicopters=("helicopters", "max"),
                peak_acres=("cumulative_size", "max"),
            )
            .sort_values("peak_personnel", ascending=False)
            .head(12)
        )
        gacc_breakdown = [
            {
                "gacc": str(r["gacc_clean"]),
                "reports": int(r["reports"]),
                "avg_incidents": round(float(r["avg_incidents"]), 1),
                "peak_personnel": int(r["peak_personnel"]),
                "peak_crews": int(r["peak_crews"]),
                "peak_engines": int(r["peak_engines"]),
                "peak_helicopters": int(r["peak_helicopters"]),
                "peak_acres": int(r["peak_acres"]),
            }
            for _, r in gacc_df.iterrows()
        ]

        self._summary_cache = {
            "dataset_id": "us_imsr_2007_2026",
            "status": "loaded",
            "source_url": "https://figshare.com/articles/dataset/Dataset_of_United_States_Incident_Management_Situation_Reports_from_2007_to_2026/33406060",
            "citation": self.CITATION,
            "date_range": {
                "start": str(nat["imsr_date"].min()),
                "end": str(nat["imsr_date"].max()),
            },
            "row_counts": {
                "national_activity": int(len(self._nat_df)),
                "gacc_activity": int(len(self._gacc_df)),
                "resource_summary": int(len(self._res_df)),
                "wildfire_activity": int(len(self._wf_df)),
            },
            "preparedness_distribution": pl_dist,
            "initial_attack_distribution": attack_dist,
            "yearly_trends": yearly_trends,
            "gacc_breakdown": gacc_breakdown,
        }
        return self._summary_cache

    def query_wildfires(
        self,
        gacc: Optional[str] = None,
        year: Optional[str] = None,
        uncontained_only: bool = False,
        search: Optional[str] = None,
        limit: int = 25,
    ) -> List[Dict[str, Any]]:
        self._load_tables()
        if self._wf_df.empty:
            return []

        df = self._wf_df.copy()
        df["fire_size_num"] = pd.to_numeric(df["fire_size"], errors="coerce").fillna(0)
        df["personnel_num"] = pd.to_numeric(df["personnel"], errors="coerce").fillna(0)
        df["containment_num"] = pd.to_numeric(df["percent_containment"], errors="coerce").fillna(0)

        if gacc:
            df = df[df["gacc"].astype(str).str.upper() == gacc.strip().upper()]
        if year:
            df = df[df["year"] == str(year)]
        if uncontained_only:
            df = df[df["containment_num"] < 100]
        if search:
            q = search.lower()
            df = df[
                df["fire_name"].astype(str).str.lower().str.contains(q, regex=False)
                | df["unit"].astype(str).str.lower().str.contains(q, regex=False)
            ]

        df = df.sort_values(["personnel_num", "fire_size_num"], ascending=False).head(limit)
        results: List[Dict[str, Any]] = []
        for idx, r in df.iterrows():
            results.append(
                {
                    "row_index": int(idx),
                    "imsr_date": str(r.get("imsr_date", "")),
                    "gacc": str(r.get("gacc", "")),
                    "fire_name": str(r.get("fire_name", "UNKNOWN")),
                    "unit": str(r.get("unit", "")),
                    "fire_size": _safe_int(r.get("fire_size_num")),
                    "percent_containment": _safe_float(r.get("containment_num")),
                    "personnel": _safe_int(r.get("personnel_num")),
                    "crews": _safe_int(r.get("crews")),
                    "engines": _safe_int(r.get("engines")),
                    "helicopters": _safe_int(r.get("helicopters")),
                    "structures_lost": _safe_int(r.get("structures_lost")),
                    "cost_to_date": str(r.get("cost_to_date", "NR")),
                    "origin_ownership": str(r.get("origin_ownership", "")),
                }
            )
        return results

    def predict_preparedness_and_resources(
        self,
        new_fires: int = 120,
        new_large_fires: int = 8,
        contained_large_fires: int = 2,
        uncontained_large_fires: int = 15,
        active_imts: int = 6,
        gacc: str = "SWCC",
        cumulative_size_acres: int = 180000,
    ) -> Dict[str, Any]:
        """
        Use RandomForest models trained on 2007-2026 IMSR data to predict Preparedness Level (PL 1-5),
        required operational resources, and mapped MA-IMS ITIL Priority & SLA targets.
        """
        self._ensure_models()
        if self._pl_model is None or self._res_model is None:
            return {"error": "US IMSR dataset not loaded."}

        X_in = pd.DataFrame([{
            "new_fires": new_fires,
            "new_large_fires": new_large_fires,
            "contained_large_fires": contained_large_fires,
            "uncontained_large_fires": uncontained_large_fires,
            "total_imts": active_imts,
        }])
        pred_pl = int(self._pl_model.predict(X_in)[0])
        probs = self._pl_model.predict_proba(X_in)[0]
        pl_classes = [int(c) for c in self._pl_model.classes_]
        pl_probs = {f"PL-{c}": round(float(p), 4) for c, p in zip(pl_classes, probs)}

        gacc_clean = (gacc or "SWCC").strip().upper()
        gacc_val = float(self._gacc_encoder.transform(pd.DataFrame({"gacc_clean": [gacc_clean]}))[0][0]) if self._gacc_encoder else 0.0
        X_res_in = pd.DataFrame([{
            "gacc_enc": gacc_val,
            "incidents": max(1, uncontained_large_fires + new_large_fires),
            "cumulative_size": cumulative_size_acres,
        }])
        res_pred = self._res_model.predict(X_res_in)[0]

        personnel_est = max(0, int(round(res_pred[0])))
        crews_est = max(0, int(round(res_pred[1])))
        engines_est = max(0, int(round(res_pred[2])))
        helicopters_est = max(0, int(round(res_pred[3])))

        if pred_pl >= 5:
            itil_priority, itil_severity, sla_minutes = "P1", "1-Critical", 60
            imt_rec = "National Area Command / Complex IMT + Type 1 IMTs"
        elif pred_pl == 4:
            itil_priority, itil_severity, sla_minutes = "P1", "1-Critical", 60
            imt_rec = "Type 1 / Complex Incident Management Team"
        elif pred_pl == 3:
            itil_priority, itil_severity, sla_minutes = "P2", "2-High", 240
            imt_rec = "Type 2 / Complex IMT Regional Support"
        elif pred_pl == 2:
            itil_priority, itil_severity, sla_minutes = "P3", "3-Medium", 480
            imt_rec = "Type 3 / Local GACC Coordination"
        else:
            itil_priority, itil_severity, sla_minutes = "P4", "4-Low", 1440
            imt_rec = "Initial Attack / Standard Unit Dispatch"

        return {
            "predicted_preparedness_level": pred_pl,
            "preparedness_probabilities": pl_probs,
            "recommended_resources": {
                "gacc": gacc_clean,
                "personnel": personnel_est,
                "crews": crews_est,
                "engines": engines_est,
                "helicopters": helicopters_est,
                "imt_recommendation": imt_rec,
            },
            "itil_mapping": {
                "priority": itil_priority,
                "severity": itil_severity,
                "sla_allowed_minutes": sla_minutes,
                "suggested_4tuple": {
                    "object": "FieldResource",
                    "type": "InfrastructureType",
                    "service": "EmergencyCommand",
                    "problem": "ResourceExhaustion" if pred_pl >= 4 else "Containment",
                },
            },
            "model_metrics": self._model_metrics,
        }


class MicrosoftGUIDEService:
    """
    Integrates Microsoft Security Incident Prediction (GUIDE) from Kaggle:
    https://www.kaggle.com/datasets/Microsoft/microsoft-security-incident-prediction

    Supports Kaggle API download (with user credentials) or CSV upload/local placement.
    Trains a scikit-learn triage classifier on loaded GUIDE data to predict IncidentGrade
    (TruePositive / BenignPositive / FalsePositive) and recommend ActionGrouped remediation.
    """

    KAGGLE_SLUG = "Microsoft/microsoft-security-incident-prediction"
    KAGGLE_URL = "https://www.kaggle.com/datasets/Microsoft/microsoft-security-incident-prediction"

    def __init__(self, data_dir: str = MICROSOFT_GUIDE_DIR):
        self.data_dir = data_dir
        self._df: Optional[pd.DataFrame] = None
        self._loaded_files: List[str] = []
        self._summary_cache: Optional[Dict[str, Any]] = None
        self._triage_clf: Optional[RandomForestClassifier] = None
        self._action_clf: Optional[RandomForestClassifier] = None
        self._vectorizer: Optional[TfidfVectorizer] = None
        self._model_metrics: Dict[str, Any] = {}

    def _discover_csvs(self) -> List[str]:
        if not os.path.exists(self.data_dir):
            return []
        files = [
            f
            for f in os.listdir(self.data_dir)
            if f.lower().endswith(".csv") and os.path.getsize(os.path.join(self.data_dir, f)) > 0
        ]
        # Prefer GUIDE_Train.csv first
        files.sort(key=lambda x: (0 if "train" in x.lower() else 1, x))
        return files

    def reset_cache(self):
        self._df = None
        self._loaded_files = []
        self._summary_cache = None
        self._triage_clf = None
        self._action_clf = None
        self._vectorizer = None
        self._model_metrics = {}

    def _load_sample(self, max_rows: int = 80000) -> pd.DataFrame:
        if self._df is not None:
            return self._df

        csvs = self._discover_csvs()
        self._loaded_files = csvs
        if not csvs:
            self._df = pd.DataFrame()
            return self._df

        target_path = os.path.join(self.data_dir, csvs[0])
        try:
            df = pd.read_csv(target_path, nrows=max_rows, low_memory=False)
            self._df = df
        except Exception as e:
            logger.error(f"Failed to read Microsoft GUIDE CSV {target_path}: {e}")
            self._df = pd.DataFrame()
        return self._df

    def _ensure_models(self):
        df = self._load_sample()
        if self._triage_clf is not None or df.empty:
            return
        if "IncidentGrade" not in df.columns:
            return

        work = df.dropna(subset=["IncidentGrade"]).copy()
        if len(work) < 20:
            return

        text_cols = [c for c in ["Category", "AlertTitle", "MitreTechniques", "EntityType", "EvidenceRole", "SuspicionLevel", "LastVerdict", "DetectorId"] if c in work.columns]
        if not text_cols:
            return

        combined = work[text_cols].fillna("Unknown").astype(str).agg(" | ".join, axis=1)
        vec = TfidfVectorizer(max_features=1200, ngram_range=(1, 2))
        X = vec.fit_transform(combined)
        y = work["IncidentGrade"].astype(str)

        X_tr, X_te, y_tr, y_te = train_test_split(X, y, test_size=0.2, random_state=42)
        clf = RandomForestClassifier(n_estimators=60, max_depth=16, random_state=42, n_jobs=-1)
        clf.fit(X_tr, y_tr)
        y_pred = clf.predict(X_te)

        self._vectorizer = vec
        self._triage_clf = clf
        self._model_metrics = {
            "triage_accuracy": round(float(accuracy_score(y_te, y_pred)), 4),
            "triage_f1_weighted": round(float(f1_score(y_te, y_pred, average="weighted")), 4),
            "trained_rows": int(len(work)),
        }

        if "ActionGrouped" in work.columns:
            act_df = work.dropna(subset=["ActionGrouped"])
            if len(act_df) >= 20:
                X_act = vec.transform(act_df[text_cols].fillna("Unknown").astype(str).agg(" | ".join, axis=1))
                y_act = act_df["ActionGrouped"].astype(str)
                act_clf = RandomForestClassifier(n_estimators=50, max_depth=14, random_state=42, n_jobs=-1)
                act_clf.fit(X_act, y_act)
                self._action_clf = act_clf

    def download_from_kaggle(self, username: Optional[str] = None, key: Optional[str] = None) -> Dict[str, Any]:
        """Download Microsoft Security Incident Prediction dataset using Kaggle API credentials."""
        os.makedirs(self.data_dir, exist_ok=True)
        uname = username or os.environ.get("KAGGLE_USERNAME")
        ukey = key or os.environ.get("KAGGLE_KEY")

        if not (uname and ukey):
            kaggle_json = os.path.expanduser("~/.kaggle/kaggle.json")
            if os.path.exists(kaggle_json):
                import json

                with open(kaggle_json, "r", encoding="utf-8") as f:
                    creds = json.load(f)
                uname = creds.get("username")
                ukey = creds.get("key")

        if not (uname and ukey):
            return {
                "success": False,
                "message": "Kaggle API credentials not found. Provide username & key or place ~/.kaggle/kaggle.json.",
            }

        url = f"https://www.kaggle.com/api/v1/datasets/download/{self.KAGGLE_SLUG}"
        zip_path = os.path.join(self.data_dir, "guide_dataset.zip")
        try:
            with requests.get(url, auth=(uname, ukey), stream=True, timeout=120) as r:
                if r.status_code in (401, 403):
                    return {"success": False, "message": "Kaggle authentication failed (401/403). Verify username and API key."}
                r.raise_for_status()
                with open(zip_path, "wb") as f:
                    for chunk in r.iter_content(chunk_size=1024 * 512):
                        if chunk:
                            f.write(chunk)

            with zipfile.ZipFile(zip_path, "r") as zf:
                zf.extractall(self.data_dir)
            os.remove(zip_path)
            self.reset_cache()
            return {"success": True, "message": "Microsoft GUIDE dataset downloaded and extracted.", "files": self._discover_csvs()}
        except Exception as e:
            return {"success": False, "message": f"Kaggle download failed: {e}"}

    def get_summary(self) -> Dict[str, Any]:
        if self._summary_cache is not None:
            return self._summary_cache

        df = self._load_sample()
        if df.empty:
            return {
                "dataset_id": "microsoft_security_incident_prediction",
                "status": "awaiting_data",
                "source_url": self.KAGGLE_URL,
                "kaggle_slug": self.KAGGLE_SLUG,
                "target_directory": self.data_dir,
                "files_present": self._loaded_files,
                "expected_schema": [
                    "Id", "OrgId", "IncidentId", "AlertId", "Timestamp", "DetectorId",
                    "AlertTitle", "Category", "MitreTechniques", "IncidentGrade",
                    "ActionGrouped", "ActionGranular", "EntityType", "EvidenceRole",
                    "SuspicionLevel", "LastVerdict",
                ],
                "message": (
                    "Kaggle requires authentication to download GUIDE_Train.csv / GUIDE_Test.csv. "
                    "Use Kaggle API Sync or upload CSV files in the Datasets tab."
                ),
            }

        self._ensure_models()
        grades = (
            {str(k): int(v) for k, v in df["IncidentGrade"].fillna("Unknown").value_counts().items()}
            if "IncidentGrade" in df.columns
            else {}
        )
        categories = (
            {str(k): int(v) for k, v in df["Category"].fillna("Unknown").value_counts().head(12).items()}
            if "Category" in df.columns
            else {}
        )
        mitre = (
            {str(k): int(v) for k, v in df["MitreTechniques"].dropna().astype(str).value_counts().head(12).items()}
            if "MitreTechniques" in df.columns
            else {}
        )
        actions = (
            {str(k): int(v) for k, v in df["ActionGrouped"].dropna().astype(str).value_counts().head(10).items()}
            if "ActionGrouped" in df.columns
            else {}
        )

        self._summary_cache = {
            "dataset_id": "microsoft_security_incident_prediction",
            "status": "loaded",
            "source_url": self.KAGGLE_URL,
            "files_present": self._loaded_files,
            "loaded_sample_rows": int(len(df)),
            "unique_incidents": int(df["IncidentId"].nunique()) if "IncidentId" in df.columns else 0,
            "unique_alerts": int(df["AlertId"].nunique()) if "AlertId" in df.columns else 0,
            "grade_distribution": grades,
            "top_categories": categories,
            "top_mitre_techniques": mitre,
            "top_remediation_actions": actions,
            "model_metrics": self._model_metrics,
        }
        return self._summary_cache

    def predict_triage(
        self,
        alert_title: str,
        category: str = "CredentialAccess",
        mitre_techniques: str = "T1110",
        detector_id: str = "0",
        entity_type: str = "User",
        evidence_role: str = "Impacted",
        suspicion_level: str = "Suspicious",
        last_verdict: str = "Suspicious",
    ) -> Dict[str, Any]:
        self._ensure_models()
        if self._triage_clf is None or self._vectorizer is None:
            return {
                "model_trained": False,
                "status": "awaiting_data",
                "message": (
                    "Microsoft GUIDE dataset (GUIDE_Train.csv) is not loaded yet. "
                    "Upload CSV or sync via Kaggle API to enable ML SOC triage."
                ),
            }

        query_text = " | ".join(
            [category, alert_title, mitre_techniques, entity_type, evidence_role, suspicion_level, last_verdict, detector_id]
        )
        X_in = self._vectorizer.transform([query_text])
        grade = str(self._triage_clf.predict(X_in)[0])
        probs = self._triage_clf.predict_proba(X_in)[0]
        grade_probs = {str(c): round(float(p), 4) for c, p in zip(self._triage_clf.classes_, probs)}

        recommended_action = "Investigate & Escalate"
        if self._action_clf is not None:
            recommended_action = str(self._action_clf.predict(X_in)[0])

        return {
            "model_trained": True,
            "predicted_incident_grade": grade,
            "grade_probabilities": grade_probs,
            "recommended_action_grouped": recommended_action,
            "suppress_as_false_positive": grade == "FalsePositive" and grade_probs.get("FalsePositive", 0.0) >= 0.75,
            "model_metrics": self._model_metrics,
        }


workflow_perturb_service = WorkflowPerturbService()
us_imsr_service = USIMSRService()
microsoft_guide_service = MicrosoftGUIDEService()
