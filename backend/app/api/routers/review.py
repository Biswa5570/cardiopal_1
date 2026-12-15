from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from app.core.security import DemoUser, require_permission, sanitize_text
from app.database.session import get_db
from app.models.entities import ReviewDecision
from app.schemas.domain import HumanReviewRequest
from app.services.review_service import process_human_review

router = APIRouter(prefix="/api", tags=["human-review"])


def _handle_review(
    event_id: str,
    decision: str,
    payload: HumanReviewRequest,
    db: Session,
    user: DemoUser,
):
    try:
        return process_human_review(
            db=db,
            event_id=event_id,
            decision=decision,
            reviewer_id=sanitize_text(payload.reviewer_id) or user.user_id,
            reviewer_name=sanitize_text(payload.reviewer_name) or user.display_name,
            reviewer_role=user.role,
            comments=sanitize_text(payload.comments) or "",
            checklist=payload.checklist,
            confirmed=payload.confirmed,
            modified_notes=sanitize_text(payload.modified_notes),
        )
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


@router.post("/events/{event_id}/review/approve")
def approve_event_report(
    event_id: str,
    payload: HumanReviewRequest,
    db: Session = Depends(get_db),
    user: DemoUser = Depends(require_permission("review")),
):
    return _handle_review(event_id, "approve", payload, db, user)


@router.post("/events/{event_id}/review/reject")
def reject_event_report(
    event_id: str,
    payload: HumanReviewRequest,
    db: Session = Depends(get_db),
    user: DemoUser = Depends(require_permission("review")),
):
    return _handle_review(event_id, "reject", payload, db, user)


@router.post("/events/{event_id}/review/modify")
def modify_event_report(
    event_id: str,
    payload: HumanReviewRequest,
    db: Session = Depends(get_db),
    user: DemoUser = Depends(require_permission("review")),
):
    return _handle_review(event_id, "modify", payload, db, user)


@router.post("/events/{event_id}/review/request-data")
def request_additional_data(
    event_id: str,
    payload: HumanReviewRequest,
    db: Session = Depends(get_db),
    user: DemoUser = Depends(require_permission("review")),
):
    return _handle_review(event_id, "request_data", payload, db, user)


@router.get("/review/decisions")
def list_review_decisions(
    db: Session = Depends(get_db),
    _: DemoUser = Depends(require_permission("read")),
):
    rows = db.query(ReviewDecision).order_by(ReviewDecision.decided_at.desc()).limit(100).all()
    return {
        "items": [
            {
                "id": r.id,
                "event_id": r.event_id,
                "report_id": r.report_id,
                "decision": r.decision,
                "reviewer_id": r.reviewer_id,
                "reviewer_name": r.reviewer_name,
                "reviewer_role": r.reviewer_role,
                "comments": r.comments,
                "checklist": r.checklist,
                "decided_at": r.decided_at.isoformat(),
            }
            for r in rows
        ]
    }
