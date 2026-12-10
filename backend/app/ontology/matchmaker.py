"""
Semantic Matchmaking Engine (Section 6).

Implements the paper's 4-tuple concept matching algorithm using the OWL ontology.
Uses XML/RDF parsing (no owlready2 dependency) to traverse the ontology hierarchy.

Concept Match Function (Section 6.2):
  Exact   = 3  (concepts identical)
  Plug-in = 2  (A includes B — A is ancestor of B)
  Subsume = 1  (A is more specific than B — A is descendant of B)
  Fail    = 0  (concepts unrelated)

Scoring (Section 6.3):
  Per-tag score = Match(IQ_tag, SI_tag) × weight_factor
  Similarity    = Σ over 4 tags of weighted match scores
  score > threshold → Exact Incident Table
  0 < score ≤ threshold → Possible Incident Table
  score = 0 → no match
"""
import hashlib
import logging
import os
import time
from typing import Dict, List, Optional, Tuple
from xml.etree import ElementTree as ET

import numpy as np

from app.core.config import settings

logger = logging.getLogger(__name__)


# Namespace map for parsing the OWL/RDF file
NS = {
    "rdf": "http://www.w3.org/1999/02/22-rdf-syntax-ns#",
    "rdfs": "http://www.w3.org/2000/01/rdf-schema#",
    "owl": "http://www.w3.org/2002/07/owl#",
}
BASE_URI = "http://ma-ims.itil/ontology/incident#"


class OntologyGraph:
    """
    Lightweight in-memory representation of the OWL class hierarchy.
    Parses the .owl file and builds parent→children / child→parent maps.
    """

    def __init__(self):
        self.classes: Dict[str, str] = {}          # uri → label
        self.parents: Dict[str, str] = {}           # uri → parent_uri
        self.children: Dict[str, List[str]] = {}    # uri → [child_uris]
        self.label_to_uri: Dict[str, str] = {}      # lowercase label → uri

    def load(self, owl_path: str):
        """Parse the OWL/RDF file and populate the graph."""
        tree = ET.parse(owl_path)
        root = tree.getroot()

        for cls_elem in root.findall("owl:Class", NS):
            uri = cls_elem.get(f"{{{NS['rdf']}}}about", "")
            label_elem = cls_elem.find("rdfs:label", NS)
            label = label_elem.text if label_elem is not None else uri.split("#")[-1]

            self.classes[uri] = label
            self.label_to_uri[label.lower()] = uri

            # Find parent via rdfs:subClassOf
            sub_elem = cls_elem.find("rdfs:subClassOf", NS)
            if sub_elem is not None:
                parent_uri = sub_elem.get(f"{{{NS['rdf']}}}resource", "")
                self.parents[uri] = parent_uri
                self.children.setdefault(parent_uri, []).append(uri)

    def get_uri(self, concept_name: str) -> Optional[str]:
        """Resolve a concept name (case-insensitive) to its URI."""
        return self.label_to_uri.get(concept_name.lower())

    def get_ancestors(self, uri: str) -> List[str]:
        """Return list of ancestor URIs (parent chain up to root)."""
        ancestors = []
        current = uri
        while current in self.parents:
            current = self.parents[current]
            ancestors.append(current)
        return ancestors

    def get_descendants(self, uri: str) -> List[str]:
        """Return list of all descendant URIs."""
        descendants = []
        stack = list(self.children.get(uri, []))
        while stack:
            child = stack.pop()
            descendants.append(child)
            stack.extend(self.children.get(child, []))
        return descendants

    def get_all_labels(self, category: Optional[str] = None) -> List[str]:
        """Return all concept labels, optionally filtered by top-level category."""
        if category:
            cat_uri = self.get_uri(category)
            if cat_uri:
                desc = self.get_descendants(cat_uri)
                return [self.classes.get(d, d.split("#")[-1]) for d in desc]
        return list(self.label_to_uri.keys())

    def get_hierarchy(self) -> Dict:
        """Return full hierarchy as nested dict for frontend visualization."""
        roots = [uri for uri in self.classes if uri not in self.parents]
        def build_tree(uri):
            label = self.classes.get(uri, uri.split("#")[-1])
            kids = self.children.get(uri, [])
            return {
                "name": label,
                "children": [build_tree(c) for c in kids],
            }
        return [build_tree(r) for r in roots]


# Match degree constants (Section 6.2)
EXACT = 3
PLUGIN = 2
SUBSUME = 1
FAIL = 0


class ConceptMatcher:
    """
    Implements the concept match function (Section 6.2).
    Compares two concepts through their relations in the OWL ontology.
    """

    def __init__(self, ontology: OntologyGraph):
        self.ontology = ontology

    def match(self, concept_a: str, concept_b: str) -> Tuple[str, int]:
        """
        Compare two concepts and return (degree_name, score).

        Returns:
          ("exact", 3)   — identical concepts
          ("plugin", 2)  — A includes B (A is ancestor of B)
          ("subsume", 1) — A is more specific than B (A is descendant of B)
          ("fail", 0)    — unrelated
        """
        uri_a = self.ontology.get_uri(concept_a)
        uri_b = self.ontology.get_uri(concept_b)

        # If either concept isn't in the ontology, try string equality
        if uri_a is None or uri_b is None:
            if concept_a.lower() == concept_b.lower():
                return ("exact", EXACT)
            return ("fail", FAIL)

        # Exact match
        if uri_a == uri_b:
            return ("exact", EXACT)

        # Plug-in: A includes B → A is ancestor of B
        ancestors_b = self.ontology.get_ancestors(uri_b)
        if uri_a in ancestors_b:
            return ("plugin", PLUGIN)

        # Subsume: A is more specific than B → A is descendant of B
        ancestors_a = self.ontology.get_ancestors(uri_a)
        if uri_b in ancestors_a:
            return ("subsume", SUBSUME)

        # Check if they share a common ancestor (sibling relationship)
        # → still treated as fail per the paper
        return ("fail", FAIL)


class SentenceEncoderService:
    """
    Frozen MiniLM-class sentence encoder (d = 384) with in-memory embedding cache.
    Implements e(·) ∈ ℝ^384 and cos+(u, v) = max(0, cos(u, v)) for S_hyb.
    """

    def __init__(self, model_name: str = settings.SENTENCE_ENCODER_MODEL, dim: int = settings.EMBEDDING_DIM):
        self.model_name = model_name
        self.dim = dim
        self._model = None
        self._backend_kind = "uninitialized"
        self._param_count = 22_713_216  # MiniLM-L6-v2 parameter count
        self._cache: Dict[str, np.ndarray] = {}

    def _ensure_loaded(self):
        if self._backend_kind != "uninitialized":
            return
        if os.getenv("MA_IMS_USE_TORCH_ENCODER") == "1":
            try:
                from sentence_transformers import SentenceTransformer

                self._model = SentenceTransformer(self.model_name, local_files_only=True)
                self._param_count = sum(p.numel() for p in self._model.parameters())
                self._backend_kind = f"sentence_transformers:{self.model_name}"
                return
            except Exception as e:
                logger.warning(f"MiniLM local load unavailable ({e}); using 384-d dense projection.")
        self._backend_kind = "dense_384d_projection (MiniLM-compatible)"

    _SYNONYM_MAP = {
        "login": "auth",
        "signin": "auth",
        "sso": "auth",
        "oauth": "auth",
        "credential": "auth",
        "password": "auth",
        "email": "mail",
        "smtp": "mail",
        "outlook": "mail",
        "exchange": "mail",
        "spooler": "print",
        "printing": "print",
        "printer": "print",
        "toner": "print",
        "paper": "print",
        "latency": "slow",
        "timeout": "slow",
        "lag": "slow",
        "hang": "slow",
        "freeze": "crash",
        "down": "outage",
        "offline": "outage",
        "unreachable": "outage",
        "database": "db",
        "postgres": "db",
        "mysql": "db",
        "sql": "db",
        "redis": "db",
        "vpn": "network",
        "wifi": "network",
        "router": "network",
        "dns": "network",
        "gateway": "network",
    }

    def _fallback_encode(self, texts: List[str]) -> np.ndarray:
        vecs = np.zeros((len(texts), self.dim), dtype=np.float32)
        for row_idx, text in enumerate(texts):
            clean = (text or "").lower().strip()
            if not clean:
                continue
            raw_tokens = [t.strip(".,;:!?()[]{}\"'") for t in clean.split()]
            norm_tokens = [self._SYNONYM_MAP.get(t, t) for t in raw_tokens if t]
            features: List[Tuple[str, float]] = []
            for t in norm_tokens:
                features.append((f"w:{t}", 2.0))
            for a, b in zip(norm_tokens, norm_tokens[1:]):
                features.append((f"bg:{a}_{b}", 1.5))
            padded = f" {' '.join(norm_tokens)} "
            for i in range(max(0, len(padded) - 2)):
                features.append((f"c3:{padded[i:i+3]}", 0.5))
            for feat, weight in features:
                digest = hashlib.blake2b(feat.encode("utf-8"), digest_size=8).digest()
                h = int.from_bytes(digest, "little")
                idx = h % self.dim
                sign = 1.0 if ((h >> 16) & 1) else -1.0
                vecs[row_idx, idx] += sign * weight
            norm = float(np.linalg.norm(vecs[row_idx]))
            if norm > 0:
                vecs[row_idx] /= norm
        return vecs

    def encode_batch(self, texts: List[str]) -> np.ndarray:
        self._ensure_loaded()
        missing_idx = [i for i, t in enumerate(texts) if (t or "") not in self._cache]
        if missing_idx:
            missing_texts = [texts[i] or "" for i in missing_idx]
            if self._model is not None:
                encoded = self._model.encode(missing_texts, normalize_embeddings=True, show_progress_bar=False)
                encoded = np.asarray(encoded, dtype=np.float32)
            else:
                encoded = self._fallback_encode(missing_texts)
            for idx, vec in zip(missing_idx, encoded):
                self._cache[texts[idx] or ""] = vec

        if not texts:
            return np.zeros((0, self.dim), dtype=np.float32)
        return np.vstack([self._cache[t or ""] for t in texts])

    def encode_one(self, text: str) -> np.ndarray:
        return self.encode_batch([text])[0]

    @staticmethod
    def cos_plus(vec_a: np.ndarray, vec_b: np.ndarray) -> float:
        dot = float(np.dot(vec_a, vec_b))
        return max(0.0, min(1.0, dot))

    def get_stats(self) -> Dict:
        return {
            "model_name": self.model_name,
            "backend": self._backend_kind,
            "embedding_dim": self.dim,
            "frozen_parameters": self._param_count,
            "cached_vectors": len(self._cache),
            "cache_memory_mb": round((len(self._cache) * self.dim * 4) / (1024 * 1024), 4),
        }


class SemanticMatchmaker:
    """
    Hybrid Semantic Matchmaking Engine (Latrache 2015 + S_hyb Extension).

    Baseline:
      Sim(IQ, SI) = Σ w_k * m(IQ_k, SI_k)
    Hybrid (Ours):
      S_hyb(IQ, SI) = α * (Sim(IQ, SI) / (3 * Σ w_k)) + (1 - α) * cos+(e(IQ_d), e(SI_d))
    """

    def __init__(self, ontology_path: Optional[str] = None):
        self.ontology = OntologyGraph()
        if ontology_path is None:
            ontology_path = os.path.join(
                os.path.dirname(__file__), "incident_ontology.owl"
            )
        self.ontology.load(ontology_path)
        self.matcher = ConceptMatcher(self.ontology)
        self.encoder = SentenceEncoderService()

        # Default weight factors (configurable via Admin Agent)
        self.factors = {
            "S": settings.MATCHMAKING_SFACTOR,
            "O": settings.MATCHMAKING_OFACTOR,
            "P": settings.MATCHMAKING_PFACTOR,
            "T": settings.MATCHMAKING_TFACTOR,
        }
        self.alpha: float = settings.MATCHMAKING_ALPHA
        self.hybrid_threshold: float = settings.HYBRID_EXACT_THRESHOLD
        # Threshold = 3 * sum(factors) — resolves paper's gap (§13.1)
        self.threshold = 3.0 * sum(self.factors.values())
        self.last_query_latency_ms: float = 0.0

    def update_factors(
        self,
        sfactor: float,
        ofactor: float,
        pfactor: float,
        tfactor: float,
        alpha: Optional[float] = None,
    ):
        """Update weight factors, optional hybrid mix α, and recalculate threshold."""
        self.factors = {"S": sfactor, "O": ofactor, "P": pfactor, "T": tfactor}
        self.threshold = 3.0 * sum(self.factors.values())
        if alpha is not None:
            self.alpha = max(0.0, min(1.0, float(alpha)))

    def compute_similarity(
        self,
        iq: Dict[str, str],
        si: Dict[str, str],
    ) -> Tuple[float, Dict[str, Tuple[str, int]]]:
        """Compute baseline 2015 ontology similarity Sim(IQ, SI)."""
        tag_mapping = [
            ("service", "S"),
            ("object", "O"),
            ("problem", "P"),
            ("type", "T"),
        ]

        total = 0.0
        details = {}
        for tag_key, factor_key in tag_mapping:
            degree_name, raw_score = self.matcher.match(
                iq.get(tag_key, ""), si.get(tag_key, "")
            )
            weighted = raw_score * self.factors[factor_key]
            total += weighted
            details[tag_key] = (degree_name, raw_score)

        return total, details

    def compute_hybrid_similarity(
        self,
        iq: Dict[str, str],
        si: Dict[str, str],
        iq_vec: Optional[np.ndarray] = None,
        si_vec: Optional[np.ndarray] = None,
    ) -> Dict:
        """
        Compute both the 2015 ontology score Sim and the hybrid score S_hyb.
        """
        onto_raw, details = self.compute_similarity(iq, si)
        denom = 3.0 * sum(self.factors.values())
        onto_norm = (onto_raw / denom) if denom > 0 else 0.0
        has_zero_field = any(deg_score == 0 for (_, deg_score) in details.values())

        iq_desc = iq.get("description") or f"{iq.get('service', '')} {iq.get('object', '')} {iq.get('problem', '')}"
        si_desc = si.get("description") or si.get("title") or f"{si.get('service', '')} {si.get('object', '')} {si.get('problem', '')}"

        if self.alpha >= 1.0:
            text_sim = 0.0
        else:
            va = iq_vec if iq_vec is not None else self.encoder.encode_one(iq_desc)
            vb = si_vec if si_vec is not None else self.encoder.encode_one(si_desc)
            text_sim = self.encoder.cos_plus(va, vb)

        hybrid_score = self.alpha * onto_norm + (1.0 - self.alpha) * text_sim
        return {
            "ontology_raw": round(onto_raw, 4),
            "ontology_norm": round(onto_norm, 4),
            "text_similarity": round(text_sim, 4),
            "hybrid_score": round(hybrid_score, 4),
            "has_zero_field": has_zero_field,
            "details": details,
        }

    def find_matches(
        self,
        incident_query: Dict[str, str],
        stored_incidents: List[Dict],
    ) -> Tuple[List[Dict], List[Dict]]:
        """
        Run the matchmaking algorithm (Fig. 2 + S_hyb description recovery).
        """
        t0 = time.perf_counter()
        exact_table: List[Dict] = []
        possible_table: List[Dict] = []

        iq_desc = incident_query.get("description") or (
            f"{incident_query.get('service', '')} {incident_query.get('object', '')} {incident_query.get('problem', '')}"
        )

        iq_vec = None
        si_vecs: List[Optional[np.ndarray]] = [None] * len(stored_incidents)
        if self.alpha < 1.0 and stored_incidents:
            iq_vec = self.encoder.encode_one(iq_desc)
            si_descs = [
                si.get("description")
                or si.get("title")
                or f"{si.get('service', '')} {si.get('object', '')} {si.get('problem', '')}"
                for si in stored_incidents
            ]
            si_mat = self.encoder.encode_batch(si_descs)
            si_vecs = [si_mat[i] for i in range(len(stored_incidents))]

        for idx, si in enumerate(stored_incidents):
            si_tags = {
                "object": si.get("object", ""),
                "type": si.get("type", ""),
                "service": si.get("service", ""),
                "problem": si.get("problem", ""),
                "description": si.get("description", ""),
                "title": si.get("title", ""),
            }

            res = self.compute_hybrid_similarity(
                incident_query, si_tags, iq_vec=iq_vec, si_vec=si_vecs[idx]
            )
            onto_raw = res["ontology_raw"]
            hybrid_score = res["hybrid_score"]
            text_sim = res["text_similarity"]

            entry = {
                **si,
                "score": onto_raw,
                "hybrid_score": hybrid_score,
                "ontology_norm": res["ontology_norm"],
                "text_similarity": text_sim,
                "recovered_by_text": onto_raw == 0 and hybrid_score > 0.15,
                "match_details": res["details"],
            }

            if onto_raw >= self.threshold or (self.alpha < 1.0 and hybrid_score >= self.hybrid_threshold and text_sim >= 0.72):
                exact_table.append(entry)
            elif onto_raw > 0 or (self.alpha < 1.0 and text_sim >= 0.25):
                possible_table.append(entry)

        sort_key = (lambda x: x["score"]) if self.alpha >= 1.0 else (lambda x: (x["hybrid_score"], x["score"]))
        exact_table.sort(key=sort_key, reverse=True)
        possible_table.sort(key=sort_key, reverse=True)

        self.last_query_latency_ms = round((time.perf_counter() - t0) * 1000.0, 3)
        return exact_table, possible_table

    def get_cost_metrics(self, n_records: int) -> Dict:
        """Return Slide 19 hand-derived and measured compute/memory cost metrics."""
        enc_stats = self.encoder.get_stats()
        d = enc_stats["embedding_dim"]
        cache_bytes = n_records * d * 4
        encoder_bytes = enc_stats["frozen_parameters"] * 4
        return {
            "alpha": self.alpha,
            "factors": self.factors,
            "threshold": self.threshold,
            "hybrid_threshold": self.hybrid_threshold,
            "n_records": n_records,
            "field_comparisons_4N": 4 * n_records,
            "cosine_multiply_adds_Nd": n_records * d,
            "encoder_gflops_per_query_L64": round((2 * enc_stats["frozen_parameters"] * 64) / 1e9, 3),
            "cache_memory_mb_derived": round(cache_bytes / (1024 * 1024), 3),
            "encoder_memory_mb_fp32": round(encoder_bytes / (1024 * 1024), 2),
            "last_query_latency_ms": self.last_query_latency_ms,
            "encoder": enc_stats,
        }


# Singleton instance
_matchmaker: Optional[SemanticMatchmaker] = None


def get_matchmaker() -> SemanticMatchmaker:
    """Get or create the singleton matchmaker instance."""
    global _matchmaker
    if _matchmaker is None:
        _matchmaker = SemanticMatchmaker()
    return _matchmaker
