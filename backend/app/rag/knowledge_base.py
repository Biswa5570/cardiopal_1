from __future__ import annotations

import hashlib
import math
import re
from typing import Any, Dict, List, Optional

from sqlalchemy.orm import Session

from app.models.entities import ClinicalReference

# Curated, versioned public clinical guideline summaries & reference passages (for research/demo use)
CURATED_REFERENCES: List[Dict[str, Any]] = [
    {
        "ref_code": "REF-AHA-AFIB-2023",
        "title": "2023 ACC/AHA/ACCP/HRS Guideline for the Diagnosis and Management of Atrial Fibrillation",
        "source_organization": "American Heart Association / American College of Cardiology",
        "publication_date": "2023-11-30",
        "version": "2023.1",
        "url": "https://www.ahajournals.org/doi/10.1161/CIR.0000000000001193",
        "category": "atrial_fibrillation",
        "keywords": ["atrial fibrillation", "afib", "irregular", "tachycardia", "anticoagulation", "rate", "rhythm"],
        "chunk_text": (
            "Evaluation of suspected atrial fibrillation requires 12-lead ECG confirmation to distinguish "
            "irregularly irregular R-R intervals without distinct P waves from artifact or multifocal atrial rhythms. "
            "Clinical review should assess hemodynamic stability, reversible contributors (electrolyte disturbances, "
            "thyroid function, infection), renal function (creatinine/eGFR) prior to medication reconciliation, "
            "and bleeding/thromboembolic risk context."
        ),
    },
    {
        "ref_code": "REF-AHA-BRADY-2018",
        "title": "2018 ACC/AHA/HRS Guideline on the Evaluation and Management of Patients With Bradycardia and Cardiac Conduction Delay",
        "source_organization": "American Heart Association / Heart Rhythm Society",
        "publication_date": "2018-11-06",
        "version": "2018.1",
        "url": "https://www.ahajournals.org/doi/10.1161/CIR.0000000000000628",
        "category": "bradycardia",
        "keywords": ["bradycardia", "sinus node", "conduction", "av block", "beta blocker", "digoxin", "pr interval"],
        "chunk_text": (
            "In telemetry alerts suggestive of bradycardia or conduction delay, clinician review prioritizes "
            "correlating heart rate and PR/QRS intervals with symptoms, blood pressure, and active rate-slowing "
            "medications (beta-blockers, non-dihydropyridine calcium channel blockers, digoxin, antiarrhythmics), "
            "as well as checking serum potassium and thyroid status to identify reversible causes."
        ),
    },
    {
        "ref_code": "REF-AHA-VENT-2017",
        "title": "2017 AHA/ACC/HRS Guideline for Management of Patients With Ventricular Arrhythmias",
        "source_organization": "American Heart Association / American College of Cardiology",
        "publication_date": "2017-10-30",
        "version": "2017.1",
        "url": "https://www.ahajournals.org/doi/10.1161/CIR.0000000000000549",
        "category": "ventricular_rhythm",
        "keywords": ["ventricular", "wide complex", "pvc", "qtc", "qt prolongation", "potassium", "magnesium"],
        "chunk_text": (
            "Wide-complex rhythm alerts on single-lead telemetry require immediate verification against a 12-lead ECG "
            "and lead-placement check to rule out motion artifact or bundle branch aberration. Review of serum "
            "potassium, magnesium, and QT-prolonging drugs (e.g., amiodarone, sotalol, certain antibiotics) is "
            "essential when QTc prolongation or ectopy is flagged."
        ),
    },
    {
        "ref_code": "REF-AHA-TELE-2017",
        "title": "Update to Practice Standards for Electrocardiographic Monitoring in Hospital Settings (AHA Scientific Statement)",
        "source_organization": "American Heart Association",
        "publication_date": "2017-10-03",
        "version": "2017.1",
        "url": "https://www.ahajournals.org/doi/10.1161/CIR.0000000000000527",
        "category": "telemetry_quality",
        "keywords": ["artifact", "signal quality", "inconclusive", "telemetry", "alarm fatigue", "lead", "noise"],
        "chunk_text": (
            "False alarms caused by motion artifact, poor electrode contact, or baseline wander can mimic "
            "arrhythmias on bedside telemetry. Standardized human verification of signal quality, multi-lead "
            "correlation, and skin-electrode integrity is recommended before initiating clinical escalation."
        ),
    },
    {
        "ref_code": "REF-KDIGO-ELEC-2024",
        "title": "Clinical Reference on Electrolyte & Renal Lab Reconciliation in Cardiac Telemetry Review",
        "source_organization": "CardioPal Curated Public Reference Digest (AHA/KDIGO Summary)",
        "publication_date": "2024-03-15",
        "version": "2024.1",
        "url": "https://kdigo.org/guidelines/ckd-evaluation-and-management/",
        "category": "electrolytes_renal",
        "keywords": ["potassium", "hyperkalemia", "hypokalemia", "magnesium", "creatinine", "egfr", "electrolyte", "missing"],
        "chunk_text": (
            "Serum potassium, magnesium, and renal function (creatinine/eGFR) directly influence cardiac conduction, "
            "repolarization (QTc), and clearance of renally excreted cardiovascular agents (such as digoxin, sotalol, "
            "and DOACs). Outdated (>24-48h) or missing electrolyte panels should be flagged as data gaps requiring verification."
        ),
    },
    {
        "ref_code": "REF-MED-RECON-2023",
        "title": "Medication Reconciliation and Drug-Safety Verification Standards in Acute Care",
        "source_organization": "AHRQ / Joint Commission National Patient Safety Goal Digest",
        "publication_date": "2023-07-01",
        "version": "2023.2",
        "url": "https://psnet.ahrq.gov/primer/medication-reconciliation",
        "category": "medication_safety",
        "keywords": ["medication", "interaction", "contraindication", "discrepancy", "reconciliation", "allergy", "conflict"],
        "chunk_text": (
            "Conflicting medication records between outpatient statements and inpatient administration logs represent "
            "a major source of preventable adverse events. Automated tools may flag potential interactions or "
            "duplicate therapies for pharmacist and clinician verification, but must never alter orders autonomously."
        ),
    },
]

# Mock medication interaction & safety rules database (non-prescriptive, data-level flags only)
MOCK_DRUG_INTERACTION_DB: List[Dict[str, Any]] = [
    {
        "id": "INT-001",
        "pair": ["amiodarone", "digoxin"],
        "severity": "high",
        "summary": "Potential interaction flag: Amiodarone co-prescribed with Digoxin may elevate digoxin exposure and increase bradycardia/conduction delay risk.",
        "reference": "REF-AHA-BRADY-2018",
    },
    {
        "id": "INT-002",
        "pair": ["amiodarone", "warfarin"],
        "severity": "high",
        "summary": "Potential interaction flag: Amiodarone with Warfarin may potentiate anticoagulation effect (INR monitoring context).",
        "reference": "REF-AHA-AFIB-2023",
    },
    {
        "id": "INT-003",
        "pair": ["metoprolol", "diltiazem"],
        "severity": "moderate",
        "summary": "Potential interaction flag: Concurrent beta-blocker (Metoprolol) and non-DHP calcium channel blocker (Diltiazem) can cause additive AV nodal slowing.",
        "reference": "REF-AHA-BRADY-2018",
    },
    {
        "id": "INT-004",
        "pair": ["sotalol", "furosemide"],
        "severity": "high",
        "summary": "Potential safety flag: Loop diuretic (Furosemide) associated hypokalemia may compound QTc prolongation risk with Sotalol.",
        "reference": "REF-AHA-VENT-2017",
    },
    {
        "id": "INT-005",
        "pair": ["apixaban", "aspirin"],
        "severity": "moderate",
        "summary": "Potential bleeding-risk flag: Concurrent anticoagulant (Apixaban) and antiplatelet (Aspirin) requires documented clinical indication review.",
        "reference": "REF-AHA-AFIB-2023",
    },
    {
        "id": "INT-006",
        "pair": ["spironolactone", "lisinopril"],
        "severity": "moderate",
        "summary": "Potential electrolyte flag: Dual RAAS / aldosterone blockade (Lisinopril + Spironolactone) warrants close serum potassium and renal function review.",
        "reference": "REF-KDIGO-ELEC-2024",
    },
]


def deterministic_text_embedding(text: str, dims: int = 64) -> List[float]:
    """Local deterministic feature-hashing vector embedding when external embedding API is absent."""
    vec = [0.0] * dims
    tokens = re.findall(r"[a-z0-9]+", text.lower())
    if not tokens:
        return vec
    for tok in tokens:
        digest = hashlib.sha256(tok.encode("utf-8")).digest()
        idx = int.from_bytes(digest[:2], "big") % dims
        sign = 1.0 if (digest[2] % 2 == 0) else -1.0
        vec[idx] += sign
    norm = math.sqrt(sum(v * v for v in vec)) or 1.0
    return [round(v / norm, 6) for v in vec]


def cosine_similarity(a: List[float], b: List[float]) -> float:
    if not a or not b or len(a) != len(b):
        return 0.0
    dot = sum(x * y for x, y in zip(a, b))
    na = math.sqrt(sum(x * x for x in a))
    nb = math.sqrt(sum(y * y for y in b))
    if na == 0 or nb == 0:
        return 0.0
    return dot / (na * nb)


def search_clinical_references(
    db: Session,
    query: str,
    category: Optional[str] = None,
    top_k: int = 3,
) -> List[Dict[str, Any]]:
    """Retrieve stored clinical references via vector similarity + keyword scoring."""
    rows = db.query(ClinicalReference).all()
    if category:
        filtered = [r for r in rows if r.category == category]
        if filtered:
            rows = filtered

    query_tokens = set(re.findall(r"[a-z0-9]+", query.lower()))
    query_emb = deterministic_text_embedding(query)

    scored: List[tuple[float, ClinicalReference]] = []
    for row in rows:
        emb = row.embedding if row.embedding and len(row.embedding) == len(query_emb) else deterministic_text_embedding(row.chunk_text)
        vec_score = cosine_similarity(query_emb, emb)
        kw_hits = sum(1 for kw in (row.keywords or []) if any(tok in kw.lower() for tok in query_tokens))
        text_hits = sum(1 for tok in query_tokens if tok in row.chunk_text.lower() or tok in row.title.lower())
        combined = vec_score * 0.5 + kw_hits * 0.25 + min(text_hits, 5) * 0.08
        scored.append((combined, row))

    scored.sort(key=lambda item: item[0], reverse=True)
    results: List[Dict[str, Any]] = []
    for score, row in scored[:top_k]:
        results.append(
            {
                "ref_code": row.ref_code,
                "title": row.title,
                "source_organization": row.source_organization,
                "publication_date": row.publication_date,
                "version": row.version,
                "url": row.url,
                "category": row.category,
                "excerpt": row.chunk_text,
                "relevance_score": round(float(score), 3),
                "verified_local_source": True,
            }
        )
    return results


def check_drug_interactions(medication_names: List[str], labs: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
    """Check mock medication interaction DB and electrolyte/renal safety conditions."""
    lower_meds = [m.lower() for m in medication_names]
    flags: List[Dict[str, Any]] = []

    for rule in MOCK_DRUG_INTERACTION_DB:
        a, b = rule["pair"]
        if any(a in m for m in lower_meds) and any(b in m for m in lower_meds):
            flags.append(
                {
                    "flag_id": rule["id"],
                    "severity": rule["severity"],
                    "medications_involved": [a.title(), b.title()],
                    "description": rule["summary"],
                    "source_ref": rule["reference"],
                    "requires_clinical_review": True,
                }
            )

    # Check potassium / creatinine flags with meds
    k_lab = next((lab for lab in labs if lab.get("test_code") == "K"), None)
    egfr_lab = next((lab for lab in labs if lab.get("test_code") == "EGFR"), None)

    if k_lab and k_lab.get("value") is not None:
        k_val = float(k_lab["value"])
        if k_val < 3.5 and any("digoxin" in m or "sotalol" in m for m in lower_meds):
            flags.append(
                {
                    "flag_id": "ELEC-K-LOW",
                    "severity": "high",
                    "medications_involved": [m for m in medication_names if "digoxin" in m.lower() or "sotalol" in m.lower()],
                    "description": f"Hypokalemia flag (K+ = {k_val} mEq/L) alongside pro-arrhythmic/narrow-index agent; requires immediate clinician review.",
                    "source_ref": "REF-KDIGO-ELEC-2024",
                    "requires_clinical_review": True,
                }
            )
        elif k_val > 5.2 and any("spironolactone" in m or "lisinopril" in m for m in lower_meds):
            flags.append(
                {
                    "flag_id": "ELEC-K-HIGH",
                    "severity": "high",
                    "medications_involved": [m for m in medication_names if "spironolactone" in m.lower() or "lisinopril" in m.lower()],
                    "description": f"Hyperkalemia flag (K+ = {k_val} mEq/L) in context of potassium-retaining therapy.",
                    "source_ref": "REF-KDIGO-ELEC-2024",
                    "requires_clinical_review": True,
                }
            )

    if egfr_lab and egfr_lab.get("value") is not None and float(egfr_lab["value"]) < 45:
        renal_meds = [m for m in medication_names if any(x in m.lower() for x in ("digoxin", "sotalol", "apixaban", "dabigatran"))]
        if renal_meds:
            flags.append(
                {
                    "flag_id": "RENAL-EGFR-LOW",
                    "severity": "moderate",
                    "medications_involved": renal_meds,
                    "description": f"Reduced eGFR ({egfr_lab['value']} mL/min/1.73m2) flagged alongside renally cleared agents for pharmacist/clinician verification.",
                    "source_ref": "REF-KDIGO-ELEC-2024",
                    "requires_clinical_review": True,
                }
            )

    return flags
