"""
Datasets & ML Problem-Solving API Router.
Exposes reporting, benchmarking, and ML problem-solving endpoints across:
1. microsoft/WorkflowPerturb (Hugging Face)
2. US Incident Management Situation Reports 2007-2026 (Figshare 33406060)
3. Microsoft Security Incident Prediction / GUIDE (Kaggle)
"""
from __future__ import annotations

import os
import re
from typing import Any, Dict, List, Optional

from fastapi import APIRouter, Depends, File, HTTPException, Query, UploadFile
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from app.agents.incident_agent import incident_agent
from app.agents.user_agent import user_agent
from app.core.database import get_db
from app.models.audit import AuditLog
from app.models.imdb import IncidentRecord
from app.services.dataset_engine import (
    MICROSOFT_GUIDE_DIR,
    microsoft_guide_service,
    us_imsr_service,
    workflow_perturb_service,
)
from app.services.hybrid_evaluator import uci_servicenow_service

router = APIRouter(prefix="/datasets", tags=["Datasets & ML Problem Solving"])


class WorkflowStressTestRequest(BaseModel):
    workflow_name: str = "ITIL Resolution Playbook"
    steps: List[str] = Field(default_factory=list)
    incident_id: Optional[str] = None
    perturbation_type: str = "missing_step"  # missing_step | compressed_steps | change_in_description
    perturbation_percent: int = 30  # 10 | 30 | 50


class IMSRPredictionRequest(BaseModel):
    new_fires: int = Field(120, ge=0)
    new_large_fires: int = Field(8, ge=0)
    contained_large_fires: int = Field(2, ge=0)
    uncontained_large_fires: int = Field(15, ge=0)
    active_imts: int = Field(6, ge=0)
    gacc: str = "SWCC"
    cumulative_size_acres: int = Field(180000, ge=0)
    dispatch_to_imdb: bool = False


class IMSRDispatchRequest(BaseModel):
    fire_name: str
    gacc: str
    unit: str = ""
    imsr_date: str = ""
    fire_size: int = 0
    percent_containment: float = 0.0
    personnel: int = 0


class KaggleSyncRequest(BaseModel):
    username: Optional[str] = None
    key: Optional[str] = None


class GUIDETriageRequest(BaseModel):
    incident_id: Optional[str] = None
    alert_title: str = "Suspicious PowerShell Credential Dump"
    category: str = "CredentialAccess"
    mitre_techniques: str = "T1003;T1059"
    detector_id: str = "42"
    entity_type: str = "User"
    evidence_role: str = "Impacted"
    suspicion_level: str = "Suspicious"
    last_verdict: str = "Suspicious"


@router.get("/overview")
def get_datasets_overview():
    """Return unified status, record counts, and citations for all datasets."""
    wp = workflow_perturb_service.get_summary()
    imsr = us_imsr_service.get_summary()
    guide = microsoft_guide_service.get_summary()
    uci = uci_servicenow_service.get_audit()
    return {
        "datasets": {
            "workflow_perturb": wp,
            "us_imsr": imsr,
            "microsoft_guide": guide,
            "uci_servicenow": uci,
        }
    }


# ---------------------------------------------------------------------------
# 1. microsoft/WorkflowPerturb
# ---------------------------------------------------------------------------
@router.get("/workflow-perturb/report")
def get_workflow_perturb_report(
    perturbation_type: str = Query("missing_step"),
    perturbation_percent: Optional[int] = Query(None),
    source: Optional[str] = Query(None),
    search: Optional[str] = Query(None),
    limit: int = Query(20, ge=1, le=100),
):
    summary = workflow_perturb_service.get_summary()
    records = workflow_perturb_service.query_records(
        perturbation_type=perturbation_type,
        perturbation_percent=perturbation_percent,
        source=source,
        search=search,
        limit=limit,
    )
    return {
        "summary": summary,
        "records": records,
    }


@router.post("/workflow-perturb/solve")
def solve_workflow_stress_test(
    payload: WorkflowStressTestRequest,
    db: Session = Depends(get_db),
):
    """
    Evaluate an ITIL incident resolution workflow (or custom step sequence)
    against calibrated WorkflowPerturb stress tests.
    """
    steps = list(payload.steps)
    wf_name = payload.workflow_name

    if payload.incident_id:
        inc = db.query(IncidentRecord).filter(IncidentRecord.id == payload.incident_id).first()
        if not inc:
            raise HTTPException(status_code=404, detail=f"Incident {payload.incident_id} not found.")
        wf_name = f"{inc.id}: {inc.title}"
        if not steps:
            raw_text = inc.solutions[0].solution_text if inc.solutions else inc.description
            # Split solution sentences/steps into workflow nodes
            parsed = [s.strip() for s in re.split(r"[;\n]+|\.\s+", raw_text) if s.strip()]
            if len(parsed) < 2:
                parsed = [
                    f"Detect {inc.problem_tag} on {inc.object_tag} ({inc.service_tag})",
                    f"Diagnose {inc.type_tag} telemetry and CMDB dependencies",
                    raw_text,
                    "Verify SLA compliance and close incident in IMDB",
                ]
            steps = parsed

    result = workflow_perturb_service.stress_test_workflow(
        steps=steps,
        perturbation_type=payload.perturbation_type,
        perturbation_percent=payload.perturbation_percent,
        workflow_name=wf_name,
    )

    if payload.incident_id:
        db.add(
            AuditLog(
                incident_id=payload.incident_id,
                agent_name="WorkflowPerturbSolver",
                action="WORKFLOW_STRESS_TESTED",
                details=(
                    f"Perturbation={payload.perturbation_type} ({payload.perturbation_percent}%): "
                    f"GraphF1={result['metrics']['graph_f1']}, Grade={result['resilience_grade']}"
                ),
            )
        )
        db.commit()

    return result


# ---------------------------------------------------------------------------
# 2. US Incident Management Situation Reports (2007-2026 IMSR)
# ---------------------------------------------------------------------------
@router.get("/us-imsr/report")
def get_us_imsr_report(
    gacc: Optional[str] = Query(None),
    year: Optional[str] = Query(None),
    uncontained_only: bool = Query(False),
    search: Optional[str] = Query(None),
    limit: int = Query(25, ge=1, le=100),
):
    summary = us_imsr_service.get_summary()
    wildfires = us_imsr_service.query_wildfires(
        gacc=gacc,
        year=year,
        uncontained_only=uncontained_only,
        search=search,
        limit=limit,
    )
    return {
        "summary": summary,
        "wildfires": wildfires,
    }


@router.post("/us-imsr/solve")
def solve_imsr_forecast(
    payload: IMSRPredictionRequest,
    db: Session = Depends(get_db),
):
    """
    Predict Preparedness Level (PL 1-5), required field resources, and ITIL SLA mapping
    using models trained on 2007-2026 US IMSR data.
    """
    prediction = us_imsr_service.predict_preparedness_and_resources(
        new_fires=payload.new_fires,
        new_large_fires=payload.new_large_fires,
        contained_large_fires=payload.contained_large_fires,
        uncontained_large_fires=payload.uncontained_large_fires,
        active_imts=payload.active_imts,
        gacc=payload.gacc,
        cumulative_size_acres=payload.cumulative_size_acres,
    )
    if "error" in prediction:
        raise HTTPException(status_code=503, detail=prediction["error"])

    dispatched: Optional[Dict[str, Any]] = None
    if payload.dispatch_to_imdb:
        rec = prediction["recommended_resources"]
        itil = prediction["itil_mapping"]
        desc = (
            f"US IMSR Forecast Dispatch for GACC {payload.gacc}: "
            f"Predicted PL-{prediction['predicted_preparedness_level']}. "
            f"New Fires={payload.new_fires}, Uncontained Large={payload.uncontained_large_fires}, "
            f"Recommended Personnel={rec['personnel']}, Crews={rec['crews']}, "
            f"Engines={rec['engines']}, Helicopters={rec['helicopters']}. "
            f"IMT: {rec['imt_recommendation']}."
        )
        query_payload = user_agent.create_incident_query(
            object_tag=itil["suggested_4tuple"]["object"],
            type_tag=itil["suggested_4tuple"]["type"],
            service_tag=itil["suggested_4tuple"]["service"],
            problem_tag=itil["suggested_4tuple"]["problem"],
            description=desc,
        )
        dispatched = incident_agent.process_incident_query(query_payload, db)

    return {
        "prediction": prediction,
        "dispatched_incident": dispatched,
    }


@router.post("/us-imsr/dispatch-incident")
def dispatch_imsr_incident(
    payload: IMSRDispatchRequest,
    db: Session = Depends(get_db),
):
    """Convert a real 2007-2026 IMSR wildfire report into a live MA-IMS Incident."""
    problem = "Containment" if payload.percent_containment < 50 else "ResourceExhaustion"
    desc = (
        f"[US IMSR {payload.imsr_date}] Incident '{payload.fire_name}' in GACC {payload.gacc} "
        f"(Unit: {payload.unit or 'N/A'}): Size={payload.fire_size:,} acres, "
        f"Containment={payload.percent_containment}%, Assigned Personnel={payload.personnel:,}."
    )
    query_payload = user_agent.create_incident_query(
        object_tag="WildfireResponse",
        type_tag="InfrastructureType",
        service_tag="EmergencyCommand",
        problem_tag=problem,
        description=desc,
    )
    result = incident_agent.process_incident_query(query_payload, db)
    return result


# ---------------------------------------------------------------------------
# 3. Microsoft Security Incident Prediction (GUIDE - Kaggle)
# ---------------------------------------------------------------------------
@router.get("/guide/report")
def get_guide_report():
    return microsoft_guide_service.get_summary()


@router.post("/guide/kaggle-sync")
def sync_guide_from_kaggle(payload: KaggleSyncRequest):
    res = microsoft_guide_service.download_from_kaggle(
        username=payload.username,
        key=payload.key,
    )
    if not res.get("success"):
        raise HTTPException(status_code=400, detail=res.get("message", "Kaggle sync failed"))
    return {
        **res,
        "summary": microsoft_guide_service.get_summary(),
    }


@router.post("/guide/upload")
async def upload_guide_csv(file: UploadFile = File(...)):
    if not file.filename or not file.filename.lower().endswith(".csv"):
        raise HTTPException(status_code=400, detail="Only .csv files (e.g., GUIDE_Train.csv) are accepted.")

    safe_name = os.path.basename(file.filename)
    os.makedirs(MICROSOFT_GUIDE_DIR, exist_ok=True)
    dest_path = os.path.join(MICROSOFT_GUIDE_DIR, safe_name)

    with open(dest_path, "wb") as out:
        while True:
            chunk = await file.read(1024 * 1024)
            if not chunk:
                break
            out.write(chunk)

    microsoft_guide_service.reset_cache()
    summary = microsoft_guide_service.get_summary()
    return {
        "success": True,
        "filename": safe_name,
        "summary": summary,
    }


@router.post("/guide/solve")
def solve_guide_triage(
    payload: GUIDETriageRequest,
    db: Session = Depends(get_db),
):
    """Predict SOC IncidentGrade (TP/BP/FP) & remediation action using Microsoft GUIDE."""
    alert_title = payload.alert_title
    category = payload.category

    if payload.incident_id:
        inc = db.query(IncidentRecord).filter(IncidentRecord.id == payload.incident_id).first()
        if not inc:
            raise HTTPException(status_code=404, detail=f"Incident {payload.incident_id} not found.")
        alert_title = f"{inc.title} — {inc.description[:200]}"
        category = inc.problem_tag

    res = microsoft_guide_service.predict_triage(
        alert_title=alert_title,
        category=category,
        mitre_techniques=payload.mitre_techniques,
        detector_id=payload.detector_id,
        entity_type=payload.entity_type,
        evidence_role=payload.evidence_role,
        suspicion_level=payload.suspicion_level,
        last_verdict=payload.last_verdict,
    )

    if payload.incident_id and res.get("model_trained"):
        db.add(
            AuditLog(
                incident_id=payload.incident_id,
                agent_name="GUIDESecuritySolver",
                action="SECURITY_TRIAGE_PREDICTED",
                details=(
                    f"Predicted Grade={res['predicted_incident_grade']}, "
                    f"Recommended Action={res['recommended_action_grouped']}"
                ),
            )
        )
        db.commit()

    return res


# ---------------------------------------------------------------------------
# 4. UCI ServiceNow Audit & 5-Split Hybrid Ablation (Review 2 Criterion 3)
# ---------------------------------------------------------------------------
@router.get("/uci-servicenow/audit")
def get_uci_servicenow_audit():
    """Return UCI ServiceNow 24,918-incident audit, 2-level tree, and 3x3 matrix."""
    return uci_servicenow_service.get_audit()


@router.get("/hybrid-eval/benchmark")
def get_hybrid_ablation_benchmark(force_recompute: bool = Query(False)):
    """Run or fetch cached 5-split grid search, 4-row ablation, and cost metrics."""
    return uci_servicenow_service.run_benchmark(force_recompute=force_recompute)
