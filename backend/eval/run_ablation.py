"""
Standalone Evaluation & Ablation Runner (CSM-C12 Review 2 Criterion 3).
Runs the 5-split grid search and 4-row ablation across:
1. UCI ServiceNow Incident Event Log (24,918 incidents, DOI: 10.24432/C57S4H)
2. Natural-language paraphrased ITSM tickets (testing m=0 recovery via S_hyb)

Outputs results to stdout and backend/eval/ablation_results.json.
"""
import json
import os
import sys

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))

from app.services.hybrid_evaluator import uci_servicenow_service


def main():
    print("[+] Running UCI ServiceNow audit & 5-split hybrid ablation...")
    results = uci_servicenow_service.run_benchmark(force_recompute=True)

    out_path = os.path.join(os.path.dirname(__file__), "ablation_results.json")
    with open(out_path, "w", encoding="utf-8") as f:
        json.dump(results, f, indent=2)

    print(f"[+] Saved benchmark report to {out_path}")
    for track_key in ["uci_servicenow_5split", "nl_paraphrase_5split"]:
        track = results.get(track_key, {})
        print(f"\n=== {track_key} (N={track.get('num_incidents')}, splits={track.get('num_splits')}) ===")
        print(f"Best alpha={track.get('best_alpha')}, Best w_k={track.get('best_weights')}, Delta MRR@5={track.get('delta_mrr5_vs_baseline')}")
        for row in track.get("ablation_table", []):
            print(
                f"  {row['variant']:38s} | MRR@5={row['mrr_at_5_mean']:.4f} ± {row['mrr_at_5_std']:.4f} "
                f"| R@1={row['recall_at_1_mean']:.4f} | R@5={row['recall_at_5_mean']:.4f} "
                f"| m=0:{row['mrr5_m0_subset']:.4f}"
            )


if __name__ == "__main__":
    main()
