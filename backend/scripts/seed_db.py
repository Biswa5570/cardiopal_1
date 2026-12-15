from __future__ import annotations

from datetime import datetime, timedelta, timezone
from typing import Any, Dict, List

from sqlalchemy.orm import Session

from app.database.session import SessionLocal, init_db
from app.models.entities import (
    Allergy,
    AuditLog,
    CardiacEvent,
    ClinicalReference,
    Encounter,
    LaboratoryResult,
    Medication,
    Patient,
    TelemetrySample,
    VitalObservation,
)
from app.rag.knowledge_base import CURATED_REFERENCES, deterministic_text_embedding
from app.simulation.ecg_generator import generate_synthetic_ecg


def _dt(hours_ago: float) -> datetime:
    return datetime.now(timezone.utc) - timedelta(hours=hours_ago)


SYNTHETIC_PATIENTS: List[Dict[str, Any]] = [
    {
        "patient_id": "PAT-1001",
        "full_name": "Arthur Pendelton (Synthetic)",
        "age": 72,
        "sex": "Male",
        "mrn": "SYN-MRN-88401",
        "primary_condition": "Paroxysmal Atrial Fibrillation & Hypertension",
        "comorbidities": ["Hypertension", "Stage 3a CKD", "Hyperlipidemia"],
        "medical_history": [
            {"year": 2021, "condition": "Paroxysmal Atrial Fibrillation", "status": "Active"},
            {"year": 2019, "condition": "Stage 3a Chronic Kidney Disease", "status": "Active"},
            {"year": 2016, "condition": "Essential Hypertension", "status": "Active"},
        ],
        "baseline_hr": 74.0,
        "baseline_bp_systolic": 134,
        "baseline_bp_diastolic": 78,
        "baseline_spo2": 97.0,
        "baseline_qtc_ms": 438,
        "previous_ecg_summary": "Prior baseline 12-lead ECG (2026-11-12): Normal sinus rhythm at 72 bpm, mild LVH voltage, QTc 438 ms.",
        "data_flags": [],
        "allergies": [
            {"substance": "Sulfa Antibiotics", "reaction": "Generalized rash", "severity": "moderate"},
        ],
        "medications": [
            {"name": "Apixaban", "class": "DOAC Anticoagulant", "dose": "5 mg", "freq": "Twice daily", "status": "active"},
            {"name": "Metoprolol Succinate", "class": "Beta-Blocker", "dose": "50 mg", "freq": "Once daily", "status": "active"},
            {"name": "Lisinopril", "class": "ACE Inhibitor", "dose": "10 mg", "freq": "Once daily", "status": "active"},
        ],
        "labs": [
            {"code": "K", "name": "Serum Potassium", "val": 4.2, "unit": "mEq/L", "ref": "3.5-5.1", "flag": "normal", "hrs": 6},
            {"code": "MG", "name": "Serum Magnesium", "val": 2.0, "unit": "mg/dL", "ref": "1.7-2.2", "flag": "normal", "hrs": 6},
            {"code": "CR", "name": "Serum Creatinine", "val": 1.45, "unit": "mg/dL", "ref": "0.7-1.3", "flag": "high", "hrs": 6},
            {"code": "EGFR", "name": "Estimated GFR", "val": 48.0, "unit": "mL/min/1.73m2", "ref": ">=60", "flag": "low", "hrs": 6},
            {"code": "TROP", "name": "Troponin I (hs)", "val": 11.0, "unit": "ng/L", "ref": "<19", "flag": "normal", "hrs": 6},
        ],
    },
    {
        "patient_id": "PAT-1002",
        "full_name": "Beatrice Holloway (Synthetic)",
        "age": 68,
        "sex": "Female",
        "mrn": "SYN-MRN-88402",
        "primary_condition": "Heart Failure with Reduced Ejection Fraction (HFrEF)",
        "comorbidities": ["HFrEF (EF 35%)", "Type 2 Diabetes", "Atrial Flutter History"],
        "medical_history": [
            {"year": 2022, "condition": "Non-ischemic Cardiomyopathy", "status": "Active"},
            {"year": 2020, "condition": "Type 2 Diabetes Mellitus", "status": "Active"},
        ],
        "baseline_hr": 66.0,
        "baseline_bp_systolic": 116,
        "baseline_bp_diastolic": 72,
        "baseline_spo2": 96.0,
        "baseline_qtc_ms": 462,
        "previous_ecg_summary": "Prior baseline 12-lead ECG (2026-11-28): Sinus rhythm 66 bpm, non-specific ST-T changes, QTc 462 ms.",
        "data_flags": ["drug_interaction_context", "hypokalemia_risk"],
        "allergies": [
            {"substance": "Penicillin", "reaction": "Urticaria", "severity": "moderate"},
        ],
        "medications": [
            {"name": "Amiodarone", "class": "Class III Antiarrhythmic", "dose": "200 mg", "freq": "Once daily", "status": "active"},
            {"name": "Digoxin", "class": "Cardiac Glycoside", "dose": "0.125 mg", "freq": "Once daily", "status": "active"},
            {"name": "Furosemide", "class": "Loop Diuretic", "dose": "40 mg", "freq": "Once daily", "status": "active"},
            {"name": "Sotalol", "class": "Class III Antiarrhythmic", "dose": "80 mg", "freq": "Twice daily", "status": "conflicting", "notes": "Outpatient list shows Sotalol active; inpatient MAR lists held."},
        ],
        "labs": [
            {"code": "K", "name": "Serum Potassium", "val": 3.1, "unit": "mEq/L", "ref": "3.5-5.1", "flag": "low", "hrs": 4},
            {"code": "MG", "name": "Serum Magnesium", "val": 1.5, "unit": "mg/dL", "ref": "1.7-2.2", "flag": "low", "hrs": 4},
            {"code": "CR", "name": "Serum Creatinine", "val": 1.62, "unit": "mg/dL", "ref": "0.6-1.1", "flag": "high", "hrs": 4},
            {"code": "EGFR", "name": "Estimated GFR", "val": 38.0, "unit": "mL/min/1.73m2", "ref": ">=60", "flag": "low", "hrs": 4},
            {"code": "BNP", "name": "NT-proBNP", "val": 1480.0, "unit": "pg/mL", "ref": "<300", "flag": "high", "hrs": 18},
        ],
    },
    {
        "patient_id": "PAT-1003",
        "full_name": "Carlos Mendoza (Synthetic)",
        "age": 59,
        "sex": "Male",
        "mrn": "SYN-MRN-88403",
        "primary_condition": "Sinus Node Dysfunction Under Observation",
        "comorbidities": ["Hypertension", "Obstructive Sleep Apnea"],
        "medical_history": [
            {"year": 2024, "condition": "Symptomatic Sinus Bradycardia Evaluation", "status": "Active"},
            {"year": 2018, "condition": "Obstructive Sleep Apnea", "status": "Active"},
        ],
        "baseline_hr": 56.0,
        "baseline_bp_systolic": 128,
        "baseline_bp_diastolic": 76,
        "baseline_spo2": 95.0,
        "baseline_qtc_ms": 420,
        "previous_ecg_summary": "Prior baseline 12-lead ECG (2026-10-19): Sinus bradycardia 55 bpm, first-degree AV block (PR 212 ms).",
        "data_flags": ["additive_av_nodal_agents"],
        "allergies": [],
        "medications": [
            {"name": "Metoprolol Tartrate", "class": "Beta-Blocker", "dose": "25 mg", "freq": "Twice daily", "status": "active"},
            {"name": "Diltiazem ER", "class": "Non-DHP Calcium Channel Blocker", "dose": "120 mg", "freq": "Once daily", "status": "active"},
        ],
        "labs": [
            {"code": "K", "name": "Serum Potassium", "val": 4.4, "unit": "mEq/L", "ref": "3.5-5.1", "flag": "normal", "hrs": 10},
            {"code": "TSH", "name": "Thyroid Stimulating Hormone", "val": 2.1, "unit": "mIU/L", "ref": "0.4-4.0", "flag": "normal", "hrs": 24},
            {"code": "CR", "name": "Serum Creatinine", "val": 1.0, "unit": "mg/dL", "ref": "0.7-1.3", "flag": "normal", "hrs": 10},
            {"code": "EGFR", "name": "Estimated GFR", "val": 81.0, "unit": "mL/min/1.73m2", "ref": ">=60", "flag": "normal", "hrs": 10},
        ],
    },
    {
        "patient_id": "PAT-1004",
        "full_name": "Diana Lindqvist (Synthetic)",
        "age": 64,
        "sex": "Female",
        "mrn": "SYN-MRN-88404",
        "primary_condition": "Post-Ablation Atrial Arrhythmia Surveillance",
        "comorbidities": ["Hyperthyroidism (Treated)", "Osteopenia"],
        "medical_history": [
            {"year": 2025, "condition": "Catheter Ablation for Atrial Fibrillation", "status": "Resolved"},
            {"year": 2023, "condition": "Graves Disease", "status": "Controlled"},
        ],
        "baseline_hr": 78.0,
        "baseline_bp_systolic": 122,
        "baseline_bp_diastolic": 74,
        "baseline_spo2": 98.0,
        "baseline_qtc_ms": 430,
        "previous_ecg_summary": "Prior baseline ECG (2026-12-01): Normal sinus rhythm 78 bpm, normal intervals.",
        "data_flags": ["missing_recent_labs"],
        "allergies": [
            {"substance": "Iodinated Contrast", "reaction": "Mild flushing", "severity": "mild"},
        ],
        "medications": [
            {"name": "Apixaban", "class": "DOAC Anticoagulant", "dose": "5 mg", "freq": "Twice daily", "status": "active"},
            {"name": "Aspirin", "class": "Antiplatelet", "dose": "81 mg", "freq": "Once daily", "status": "active"},
        ],
        "labs": [
            # Intentionally stale/missing recent electrolyte panel for missing lab scenario
            {"code": "CR", "name": "Serum Creatinine", "val": 0.92, "unit": "mg/dL", "ref": "0.6-1.1", "flag": "normal", "hrs": 140},
        ],
    },
    {
        "patient_id": "PAT-1005",
        "full_name": "Edward Okafor (Synthetic)",
        "age": 77,
        "sex": "Male",
        "mrn": "SYN-MRN-88405",
        "primary_condition": "Ischemic Cardiomyopathy & Frequent PVCs",
        "comorbidities": ["Prior NSTEMI (2020)", "Stage 3b CKD", "Hypertension"],
        "medical_history": [
            {"year": 2020, "condition": "NSTEMI s/p PCI to LAD", "status": "Chronic"},
            {"year": 2021, "condition": "Frequent Premature Ventricular Contractions", "status": "Active"},
        ],
        "baseline_hr": 72.0,
        "baseline_bp_systolic": 130,
        "baseline_bp_diastolic": 78,
        "baseline_spo2": 96.0,
        "baseline_qtc_ms": 448,
        "previous_ecg_summary": "Prior baseline ECG (2026-11-20): Sinus rhythm 71 bpm, old anterior Q waves, occasional PVCs.",
        "data_flags": ["conflicting_ehr_records"],
        "allergies": [
            {"substance": "Amiodarone", "reaction": "Documented thyroid toxicity history", "severity": "severe"},
        ],
        "medications": [
            {"name": "Spironolactone", "class": "Mineralocorticoid Antagonist", "dose": "25 mg", "freq": "Once daily", "status": "active"},
            {"name": "Lisinopril", "class": "ACE Inhibitor", "dose": "20 mg", "freq": "Once daily", "status": "active"},
            {"name": "Carvedilol", "class": "Beta-Blocker", "dose": "12.5 mg", "freq": "Twice daily", "status": "active"},
            {"name": "Amiodarone", "class": "Class III Antiarrhythmic", "dose": "200 mg", "freq": "Once daily", "status": "conflicting", "notes": "Listed on transfer summary despite documented Amiodarone allergy/intolerance."},
        ],
        "labs": [
            {"code": "K", "name": "Serum Potassium", "val": 5.6, "unit": "mEq/L", "ref": "3.5-5.1", "flag": "critical", "hrs": 3},
            {"code": "MG", "name": "Serum Magnesium", "val": 2.1, "unit": "mg/dL", "ref": "1.7-2.2", "flag": "normal", "hrs": 3},
            {"code": "CR", "name": "Serum Creatinine", "val": 1.85, "unit": "mg/dL", "ref": "0.7-1.3", "flag": "high", "hrs": 3},
            {"code": "EGFR", "name": "Estimated GFR", "val": 36.0, "unit": "mL/min/1.73m2", "ref": ">=60", "flag": "low", "hrs": 3},
        ],
    },
    {
        "patient_id": "PAT-1006",
        "full_name": "Fiona Gallagher-Reed (Synthetic)",
        "age": 48,
        "sex": "Female",
        "mrn": "SYN-MRN-88406",
        "primary_condition": "Ambulatory Palpitation Telemetry Workup",
        "comorbidities": ["Iron Deficiency Anemia (Resolved)", "Migraine"],
        "medical_history": [
            {"year": 2025, "condition": "Benign Palpitations", "status": "Monitoring"},
        ],
        "baseline_hr": 70.0,
        "baseline_bp_systolic": 114,
        "baseline_bp_diastolic": 70,
        "baseline_spo2": 99.0,
        "baseline_qtc_ms": 412,
        "previous_ecg_summary": "Prior baseline ECG (2026-12-05): Normal sinus rhythm 70 bpm.",
        "data_flags": [],
        "allergies": [],
        "medications": [
            {"name": "Magnesium Oxide", "class": "Electrolyte Supplement", "dose": "400 mg", "freq": "Once daily", "status": "active"},
        ],
        "labs": [
            {"code": "K", "name": "Serum Potassium", "val": 4.1, "unit": "mEq/L", "ref": "3.5-5.1", "flag": "normal", "hrs": 12},
            {"code": "MG", "name": "Serum Magnesium", "val": 1.9, "unit": "mg/dL", "ref": "1.7-2.2", "flag": "normal", "hrs": 12},
            {"code": "HGB", "name": "Hemoglobin", "val": 12.8, "unit": "g/dL", "ref": "12.0-15.5", "flag": "normal", "hrs": 12},
        ],
    },
    {
        "patient_id": "PAT-1007",
        "full_name": "George Kowalski (Synthetic)",
        "age": 81,
        "sex": "Male",
        "mrn": "SYN-MRN-88407",
        "primary_condition": "Permanent Atrial Fibrillation & Anticoagulation Monitoring",
        "comorbidities": ["Permanent AFib", "COPD", "Hypertension"],
        "medical_history": [
            {"year": 2017, "condition": "Permanent Atrial Fibrillation", "status": "Active"},
            {"year": 2015, "condition": "COPD GOLD II", "status": "Active"},
        ],
        "baseline_hr": 82.0,
        "baseline_bp_systolic": 138,
        "baseline_bp_diastolic": 80,
        "baseline_spo2": 93.0,
        "baseline_qtc_ms": 444,
        "previous_ecg_summary": "Prior baseline ECG (2026-11-15): Atrial fibrillation with controlled ventricular response at 80 bpm.",
        "data_flags": ["anticoagulant_interaction"],
        "allergies": [
            {"substance": "Latex", "reaction": "Contact dermatitis", "severity": "mild"},
        ],
        "medications": [
            {"name": "Warfarin", "class": "Vitamin K Antagonist", "dose": "5 mg", "freq": "Once daily", "status": "active"},
            {"name": "Amiodarone", "class": "Class III Antiarrhythmic", "dose": "100 mg", "freq": "Once daily", "status": "active"},
            {"name": "Metoprolol Succinate", "class": "Beta-Blocker", "dose": "25 mg", "freq": "Once daily", "status": "active"},
        ],
        "labs": [
            {"code": "INR", "name": "Prothrombin INR", "val": 3.4, "unit": "ratio", "ref": "2.0-3.0", "flag": "high", "hrs": 8},
            {"code": "K", "name": "Serum Potassium", "val": 4.5, "unit": "mEq/L", "ref": "3.5-5.1", "flag": "normal", "hrs": 8},
            {"code": "CR", "name": "Serum Creatinine", "val": 1.24, "unit": "mg/dL", "ref": "0.7-1.3", "flag": "normal", "hrs": 8},
        ],
    },
    {
        "patient_id": "PAT-1008",
        "full_name": "Hannah Al-Mansoor (Synthetic)",
        "age": 54,
        "sex": "Female",
        "mrn": "SYN-MRN-88408",
        "primary_condition": "Post-Operative Thoracic Telemetry Observation",
        "comorbidities": ["Mild Asthma", "Anxiety"],
        "medical_history": [
            {"year": 2026, "condition": "Elective Thoracic Procedure Recovery", "status": "Recovering"},
        ],
        "baseline_hr": 76.0,
        "baseline_bp_systolic": 120,
        "baseline_bp_diastolic": 75,
        "baseline_spo2": 98.0,
        "baseline_qtc_ms": 424,
        "previous_ecg_summary": "Prior baseline ECG (2026-12-10): Normal sinus rhythm 75 bpm.",
        "data_flags": ["conflicting_vital_source"],
        "allergies": [
            {"substance": "Morphine", "reaction": "Nausea and pruritus", "severity": "mild"},
        ],
        "medications": [
            {"name": "Acetaminophen", "class": "Analgesic", "dose": "650 mg", "freq": "Every 6 hours PRN", "status": "active"},
        ],
        "labs": [
            {"code": "K", "name": "Serum Potassium", "val": 3.9, "unit": "mEq/L", "ref": "3.5-5.1", "flag": "normal", "hrs": 5},
            {"code": "MG", "name": "Serum Magnesium", "val": 1.8, "unit": "mg/dL", "ref": "1.7-2.2", "flag": "normal", "hrs": 5},
            {"code": "CR", "name": "Serum Creatinine", "val": 0.85, "unit": "mg/dL", "ref": "0.6-1.1", "flag": "normal", "hrs": 5},
        ],
    },
]

# 15 simulated cardiac event scenarios matching Section 6 requirements
SYNTHETIC_EVENTS: List[Dict[str, Any]] = [
    {
        "event_id": "EVT-2001",
        "patient_id": "PAT-1001",
        "event_type": "tachycardia_alert",
        "scenario_tag": "1_tachycardia_alert",
        "priority": "high",
        "hr": 134.0,
        "sbp": 118,
        "dbp": 74,
        "spo2": 95.0,
        "pr": 148,
        "qrs": 94,
        "qtc": 448,
        "quality": "acceptable",
        "preset": "sinus_tachycardia",
        "hrs_ago": 0.4,
        "meta": {"note": "Sustained elevated heart rate telemetry alert above baseline (74 bpm)."},
    },
    {
        "event_id": "EVT-2002",
        "patient_id": "PAT-1003",
        "event_type": "bradycardia_alert",
        "scenario_tag": "2_bradycardia_alert",
        "priority": "high",
        "hr": 41.0,
        "sbp": 98,
        "dbp": 62,
        "spo2": 94.0,
        "pr": 224,
        "qrs": 98,
        "qtc": 432,
        "quality": "acceptable",
        "preset": "sinus_bradycardia",
        "hrs_ago": 0.9,
        "meta": {"note": "Bradycardia alert in patient taking Metoprolol + Diltiazem."},
    },
    {
        "event_id": "EVT-2003",
        "patient_id": "PAT-1005",
        "event_type": "irregular_rhythm_alert",
        "scenario_tag": "3_irregular_rhythm_alert",
        "priority": "medium",
        "hr": 88.0,
        "sbp": 124,
        "dbp": 76,
        "spo2": 96.0,
        "pr": 168,
        "qrs": 116,
        "qtc": 460,
        "quality": "acceptable",
        "preset": "irregular_rhythm",
        "hrs_ago": 1.3,
        "meta": {"note": "Irregular beat spacing with intermittent wide complexes."},
    },
    {
        "event_id": "EVT-2004",
        "patient_id": "PAT-1001",
        "event_type": "possible_atrial_fibrillation_pattern",
        "scenario_tag": "4_possible_afib_pattern",
        "priority": "high",
        "hr": 126.0,
        "sbp": 114,
        "dbp": 72,
        "spo2": 95.0,
        "pr": None,
        "qrs": 92,
        "qtc": 452,
        "quality": "acceptable",
        "preset": "atrial_fibrillation_pattern",
        "hrs_ago": 1.8,
        "meta": {"note": "Irregularly irregular R-R intervals without clear P waves."},
    },
    {
        "event_id": "EVT-2005",
        "patient_id": "PAT-1002",
        "event_type": "possible_ventricular_rhythm_alert",
        "scenario_tag": "5_possible_ventricular_pattern",
        "priority": "critical",
        "hr": 152.0,
        "sbp": 94,
        "dbp": 58,
        "spo2": 92.0,
        "pr": None,
        "qrs": 146,
        "qtc": 508,
        "quality": "acceptable",
        "preset": "ventricular_rhythm_alert",
        "hrs_ago": 2.2,
        "meta": {"note": "Wide-complex tachycardia pattern with hypokalemia and prolonged QTc context."},
    },
    {
        "event_id": "EVT-2006",
        "patient_id": "PAT-1006",
        "event_type": "signal_artifact",
        "scenario_tag": "6_ecg_signal_artifact",
        "priority": "low",
        "hr": 145.0,
        "sbp": 116,
        "dbp": 72,
        "spo2": 99.0,
        "pr": None,
        "qrs": None,
        "qtc": None,
        "quality": "poor_artifact",
        "preset": "signal_artifact",
        "hrs_ago": 2.8,
        "meta": {"note": "High-frequency baseline noise and motion spike mimicking tachycardia."},
    },
    {
        "event_id": "EVT-2007",
        "patient_id": "PAT-1005",
        "event_type": "irregular_rhythm_alert",
        "scenario_tag": "7_electrolyte_data_discrepancy",
        "priority": "high",
        "hr": 62.0,
        "sbp": 126,
        "dbp": 78,
        "spo2": 96.0,
        "pr": 196,
        "qrs": 124,
        "qtc": 440,
        "quality": "acceptable",
        "preset": "irregular_rhythm",
        "hrs_ago": 3.4,
        "meta": {"note": "Hyperkalemia (K+ 5.6 mEq/L) flagged alongside Spironolactone + Lisinopril."},
    },
    {
        "event_id": "EVT-2008",
        "patient_id": "PAT-1004",
        "event_type": "tachycardia_alert",
        "scenario_tag": "8_missing_laboratory_results",
        "priority": "medium",
        "hr": 116.0,
        "sbp": 120,
        "dbp": 76,
        "spo2": 98.0,
        "pr": 154,
        "qrs": 88,
        "qtc": 436,
        "quality": "acceptable",
        "preset": "sinus_tachycardia",
        "hrs_ago": 4.0,
        "meta": {"note": "Electrolyte panel absent; creatinine outdated (>140h)."},
    },
    {
        "event_id": "EVT-2009",
        "patient_id": "PAT-1002",
        "event_type": "bradycardia_alert",
        "scenario_tag": "9_medication_record_inconsistency",
        "priority": "high",
        "hr": 47.0,
        "sbp": 106,
        "dbp": 64,
        "spo2": 95.0,
        "pr": 218,
        "qrs": 102,
        "qtc": 488,
        "quality": "acceptable",
        "preset": "sinus_bradycardia",
        "hrs_ago": 4.8,
        "meta": {"note": "Conflicting Sotalol status between outpatient list and inpatient MAR + Amiodarone/Digoxin."},
    },
    {
        "event_id": "EVT-2010",
        "patient_id": "PAT-1008",
        "event_type": "tachycardia_alert",
        "scenario_tag": "10_conflicting_patient_information",
        "priority": "medium",
        "hr": 112.0,
        "sbp": 158,
        "dbp": 94,
        "spo2": 98.0,
        "pr": 152,
        "qrs": 88,
        "qtc": 428,
        "quality": "acceptable",
        "preset": "sinus_tachycardia",
        "hrs_ago": 5.5,
        "meta": {
            "note": "Telemetry BP (158/94) conflicts with manual EHR cuff reading (116/72) recorded 10 min earlier.",
            "ehr_conflict_hint": "Manual cuff BP 116/72 differs by >40 mmHg from telemetry cuff.",
        },
    },
    {
        "event_id": "EVT-2011",
        "patient_id": "PAT-1001",
        "event_type": "possible_atrial_fibrillation_pattern",
        "scenario_tag": "11_repeated_telemetry_event",
        "priority": "medium",
        "hr": 118.0,
        "sbp": 122,
        "dbp": 76,
        "spo2": 96.0,
        "pr": None,
        "qrs": 92,
        "qtc": 445,
        "quality": "acceptable",
        "preset": "atrial_fibrillation_pattern",
        "hrs_ago": 6.2,
        "meta": {"note": "Repeated irregular rhythm alert within 6-hour window."},
    },
    {
        "event_id": "EVT-2012",
        "patient_id": "PAT-1006",
        "event_type": "normal_telemetry_sample",
        "scenario_tag": "12_normal_telemetry_sample",
        "priority": "low",
        "hr": 71.0,
        "sbp": 114,
        "dbp": 70,
        "spo2": 99.0,
        "pr": 156,
        "qrs": 86,
        "qtc": 414,
        "quality": "good",
        "preset": "normal_sinus",
        "hrs_ago": 7.0,
        "meta": {"note": "Scheduled baseline verification strip within expected parameters."},
    },
    {
        "event_id": "EVT-2013",
        "patient_id": "PAT-1008",
        "event_type": "inconclusive_telemetry",
        "scenario_tag": "13_inconclusive_signal",
        "priority": "medium",
        "hr": None,
        "sbp": 118,
        "dbp": 74,
        "spo2": 97.0,
        "pr": None,
        "qrs": None,
        "qtc": None,
        "quality": "inconclusive_dropout",
        "preset": "inconclusive_signal",
        "hrs_ago": 8.1,
        "meta": {"note": "Intermittent electrode contact dropout; HR and intervals unavailable."},
    },
    {
        "event_id": "EVT-2014",
        "patient_id": "PAT-1007",
        "event_type": "possible_atrial_fibrillation_pattern",
        "scenario_tag": "14_multiple_simultaneous_alerts",
        "priority": "critical",
        "hr": 138.0,
        "sbp": 102,
        "dbp": 64,
        "spo2": 89.0,
        "pr": None,
        "qrs": 96,
        "qtc": 468,
        "quality": "acceptable",
        "preset": "atrial_fibrillation_pattern",
        "hrs_ago": 9.0,
        "meta": {"note": "Simultaneous tachycardia, SpO2 desaturation (89%), and supratherapeutic INR (3.4) with Warfarin+Amiodarone."},
    },
    {
        "event_id": "EVT-2015",
        "patient_id": "PAT-1003",
        "event_type": "bradycardia_alert",
        "scenario_tag": "15_historical_event_comparison",
        "priority": "medium",
        "hr": 50.0,
        "sbp": 124,
        "dbp": 74,
        "spo2": 95.0,
        "pr": 214,
        "qrs": 96,
        "qtc": 422,
        "quality": "good",
        "preset": "sinus_bradycardia",
        "hrs_ago": 18.0,
        "meta": {"note": "Historical comparison event showing gradual HR decline from 56 bpm baseline."},
    },
]


def seed_database(db: Session, run_sample_workflows: bool = True) -> Dict[str, Any]:
    existing_patients = db.query(Patient).count()
    if existing_patients > 0:
        return {"seeded": False, "patients": existing_patients, "events": db.query(CardiacEvent).count()}

    # 1. Seed Curated Clinical References
    for ref in CURATED_REFERENCES:
        db.add(
            ClinicalReference(
                ref_code=ref["ref_code"],
                title=ref["title"],
                source_organization=ref["source_organization"],
                publication_date=ref["publication_date"],
                version=ref["version"],
                url=ref["url"],
                category=ref["category"],
                keywords=ref["keywords"],
                chunk_text=ref["chunk_text"],
                embedding=deterministic_text_embedding(ref["chunk_text"]),
            )
        )

    # 2. Seed Synthetic Patients + FHIR-inspired EHR records
    for idx, p in enumerate(SYNTHETIC_PATIENTS):
        patient = Patient(
            patient_id=p["patient_id"],
            full_name=p["full_name"],
            age=p["age"],
            sex=p["sex"],
            mrn=p["mrn"],
            is_synthetic=True,
            primary_condition=p["primary_condition"],
            comorbidities=p["comorbidities"],
            medical_history=p["medical_history"],
            baseline_hr=p["baseline_hr"],
            baseline_bp_systolic=p["baseline_bp_systolic"],
            baseline_bp_diastolic=p["baseline_bp_diastolic"],
            baseline_spo2=p["baseline_spo2"],
            baseline_qtc_ms=p["baseline_qtc_ms"],
            previous_ecg_summary=p["previous_ecg_summary"],
            data_flags=p["data_flags"],
        )
        db.add(patient)

        db.add(
            Encounter(
                encounter_code=f"ENC-{1001 + idx}",
                patient_id=p["patient_id"],
                encounter_class="IMP" if idx % 2 == 0 else "OBS",
                department="Simulated Cardiac Telemetry Unit",
                status="in-progress",
                reason=p["primary_condition"],
                started_at=_dt(36 + idx * 4),
                fhir_resource={
                    "resourceType": "Encounter",
                    "id": f"ENC-{1001 + idx}",
                    "status": "in-progress",
                    "subject": {"reference": f"Patient/{p['patient_id']}"},
                    "synthetic": True,
                },
            )
        )

        # Historical vitals (4 timepoints per patient)
        for v_i in range(4):
            hrs = 2 + v_i * 6
            hr_delta = (v_i - 1.5) * 2.0
            db.add(
                VitalObservation(
                    patient_id=p["patient_id"],
                    heart_rate=round(p["baseline_hr"] + hr_delta, 1),
                    bp_systolic=p["baseline_bp_systolic"] + (2 if v_i == 0 else -1),
                    bp_diastolic=p["baseline_bp_diastolic"],
                    spo2=p["baseline_spo2"],
                    respiratory_rate=16 + (v_i % 3),
                    temperature_c=36.7,
                    recorded_at=_dt(hrs),
                    source="Mock EHR Observation (Synthetic)",
                    fhir_resource={
                        "resourceType": "Observation",
                        "category": "vital-signs",
                        "subject": {"reference": f"Patient/{p['patient_id']}"},
                        "synthetic": True,
                    },
                )
            )

        for a in p["allergies"]:
            db.add(
                Allergy(
                    patient_id=p["patient_id"],
                    substance=a["substance"],
                    reaction=a["reaction"],
                    severity=a["severity"],
                    clinical_status="active",
                    fhir_resource={
                        "resourceType": "AllergyIntolerance",
                        "code": {"text": a["substance"]},
                        "patient": {"reference": f"Patient/{p['patient_id']}"},
                        "synthetic": True,
                    },
                )
            )

        for m in p["medications"]:
            db.add(
                Medication(
                    patient_id=p["patient_id"],
                    medication_name=m["name"],
                    drug_class=m["class"],
                    dosage_display=m["dose"],
                    frequency=m["freq"],
                    status=m["status"],
                    started_at=_dt(240),
                    notes=m.get("notes"),
                    fhir_resource={
                        "resourceType": "MedicationStatement",
                        "medicationCodeableConcept": {"text": f"{m['name']} {m['dose']}"},
                        "status": m["status"],
                        "subject": {"reference": f"Patient/{p['patient_id']}"},
                        "synthetic": True,
                    },
                )
            )

        for lab in p["labs"]:
            db.add(
                LaboratoryResult(
                    patient_id=p["patient_id"],
                    test_code=lab["code"],
                    test_name=lab["name"],
                    value=lab["val"],
                    unit=lab["unit"],
                    reference_range=lab["ref"],
                    abnormal_flag=lab["flag"],
                    collected_at=_dt(lab["hrs"]),
                    fhir_resource={
                        "resourceType": "Observation",
                        "category": "laboratory",
                        "code": {"text": lab["name"]},
                        "valueQuantity": {"value": lab["val"], "unit": lab["unit"]},
                        "synthetic": True,
                    },
                )
            )

    db.flush()

    # 3. Seed 15 Simulated Cardiac Events + NumPy Waveforms
    for e_idx, ev in enumerate(SYNTHETIC_EVENTS):
        event = CardiacEvent(
            event_id=ev["event_id"],
            patient_id=ev["patient_id"],
            idempotency_key=f"seed-{ev['event_id']}",
            event_type=ev["event_type"],
            scenario_tag=ev["scenario_tag"],
            priority=ev["priority"],
            workflow_status="ingested",
            source_device="SIM-TELEMETRY-GATEWAY",
            heart_rate=ev["hr"],
            bp_systolic=ev["sbp"],
            bp_diastolic=ev["dbp"],
            spo2=ev["spo2"],
            pr_interval_ms=ev["pr"],
            qrs_duration_ms=ev["qrs"],
            qtc_ms=ev["qtc"],
            signal_quality=ev["quality"],
            waveform_preset=ev["preset"],
            event_timestamp=_dt(ev["hrs_ago"]),
            metadata_json={**ev["meta"], "is_synthetic": True},
        )
        db.add(event)

        waveform = generate_synthetic_ecg(
            preset=ev["preset"],
            heart_rate=ev["hr"] or 72.0,
            duration_seconds=6.0,
            sampling_rate_hz=250,
            seed=100 + e_idx,
        )
        db.add(
            TelemetrySample(
                event_id=ev["event_id"],
                lead_name=waveform["lead_name"],
                sampling_rate_hz=waveform["sampling_rate_hz"],
                duration_seconds=waveform["duration_seconds"],
                preset=waveform["preset"],
                samples=waveform["samples"],
                timestamps_ms=waveform["timestamps_ms"],
                annotations=waveform["annotations"],
                is_synthetic=True,
            )
        )

    db.add(
        AuditLog(
            actor_type="system",
            actor_id="SEED-ENGINE",
            operation="database_seeded",
            workflow_transition="empty -> seeded_synthetic_demo",
            status="success",
            details={
                "patients_seeded": len(SYNTHETIC_PATIENTS),
                "events_seeded": len(SYNTHETIC_EVENTS),
                "references_seeded": len(CURATED_REFERENCES),
                "synthetic_only": True,
            },
        )
    )
    db.commit()

    # Optionally run initial workflow analysis on 3 representative events so Reports/Review/Audit are populated on startup
    if run_sample_workflows:
        from app.agents.orchestrator import run_cardiopal_workflow
        from app.services.review_service import process_human_review

        for sample_event_id in ("EVT-2001", "EVT-2005", "EVT-2009"):
            try:
                run_cardiopal_workflow(db, sample_event_id)
            except Exception:
                pass

        # Approve EVT-2001 as a completed demo example so Tasks & Review History show real data
        try:
            process_human_review(
                db=db,
                event_id="EVT-2001",
                decision="approve",
                reviewer_id="USR-REV-01",
                reviewer_name="Dr. Marcus Chen (Demo Reviewer)",
                reviewer_role="Reviewer",
                comments="Seeded demonstration approval: tachycardia telemetry verified against baseline; simulated review tasks generated.",
                checklist={"telemetry_reviewed": True, "ehr_checked": True, "disclaimer_acknowledged": True},
                confirmed=True,
            )
        except Exception:
            pass

    return {"seeded": True, "patients": len(SYNTHETIC_PATIENTS), "events": len(SYNTHETIC_EVENTS)}


if __name__ == "__main__":
    init_db()
    with SessionLocal() as session:
        result = seed_database(session, run_sample_workflows=True)
        print(f"Seed complete: {result}")
