from __future__ import annotations

import html
import re
import time
from collections import defaultdict
from datetime import datetime, timedelta, timezone
from typing import Dict, List, Optional

from fastapi import Depends, HTTPException, Request, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from jose import JWTError, jwt
from pydantic import BaseModel

from app.core.config import get_settings

ALGORITHM = "HS256"
security_scheme = HTTPBearer(auto_error=False)


class DemoUser(BaseModel):
    user_id: str
    username: str
    display_name: str
    role: str  # Administrator | Clinician Demo User | Reviewer | Read-only Observer
    department: str


DEMO_USERS: Dict[str, Dict[str, str]] = {
    "admin": {
        "user_id": "USR-ADMIN-01",
        "username": "admin",
        "password": "cardiopal-admin-demo",
        "display_name": "Alex Morgan (Admin)",
        "role": "Administrator",
        "department": "Clinical Systems Engineering",
    },
    "clinician": {
        "user_id": "USR-CLIN-01",
        "username": "clinician",
        "password": "cardiopal-clinician-demo",
        "display_name": "Dr. Elena Vance (Demo Clinician)",
        "role": "Clinician Demo User",
        "department": "Cardiac Telemetry Demo Unit",
    },
    "reviewer": {
        "user_id": "USR-REV-01",
        "username": "reviewer",
        "password": "cardiopal-reviewer-demo",
        "display_name": "Dr. Marcus Chen (Demo Reviewer)",
        "role": "Reviewer",
        "department": "Clinical Quality & Review",
    },
    "observer": {
        "user_id": "USR-OBS-01",
        "username": "observer",
        "password": "cardiopal-observer-demo",
        "display_name": "Samira Patel (Observer)",
        "role": "Read-only Observer",
        "department": "Hackathon Evaluation",
    },
}

ROLE_PERMISSIONS: Dict[str, set[str]] = {
    "Administrator": {"read", "simulate", "analyze", "review", "task_complete", "admin"},
    "Clinician Demo User": {"read", "simulate", "analyze", "review", "task_complete"},
    "Reviewer": {"read", "analyze", "review", "task_complete"},
    "Read-only Observer": {"read"},
}


def sanitize_text(value: Optional[str]) -> Optional[str]:
    if value is None:
        return None
    cleaned = re.sub(r"<script.*?>.*?</script>", "", value, flags=re.IGNORECASE | re.DOTALL)
    return html.escape(cleaned.strip(), quote=False)


def create_access_token(user: DemoUser) -> str:
    settings = get_settings()
    expire = datetime.now(timezone.utc) + timedelta(minutes=settings.ACCESS_TOKEN_EXPIRE_MINUTES)
    payload = {
        "sub": user.username,
        "user_id": user.user_id,
        "display_name": user.display_name,
        "role": user.role,
        "department": user.department,
        "exp": expire,
    }
    return jwt.encode(payload, settings.SECRET_KEY, algorithm=ALGORITHM)


def authenticate_demo_user(username: str, password: str) -> Optional[DemoUser]:
    record = DEMO_USERS.get(username.lower().strip())
    if not record or record["password"] != password:
        return None
    return DemoUser(
        user_id=record["user_id"],
        username=record["username"],
        display_name=record["display_name"],
        role=record["role"],
        department=record["department"],
    )


def get_current_user(
    request: Request,
    credentials: Optional[HTTPAuthorizationCredentials] = Depends(security_scheme),
) -> DemoUser:
    # Support explicit demo role header for seamless local demo switching when unauthenticated
    demo_role_header = request.headers.get("X-Demo-User")
    if credentials is not None and credentials.credentials:
        settings = get_settings()
        try:
            payload = jwt.decode(credentials.credentials, settings.SECRET_KEY, algorithms=[ALGORITHM])
            return DemoUser(
                user_id=payload.get("user_id", "USR-REV-01"),
                username=payload.get("sub", "reviewer"),
                display_name=payload.get("display_name", "Dr. Marcus Chen (Demo Reviewer)"),
                role=payload.get("role", "Reviewer"),
                department=payload.get("department", "Clinical Quality & Review"),
            )
        except JWTError as exc:
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="Invalid or expired demonstration token.",
            ) from exc

    if demo_role_header and demo_role_header.lower() in DEMO_USERS:
        rec = DEMO_USERS[demo_role_header.lower()]
        return DemoUser(
            user_id=rec["user_id"],
            username=rec["username"],
            display_name=rec["display_name"],
            role=rec["role"],
            department=rec["department"],
        )

    # Default demonstration user (Reviewer) so local workspace works out-of-the-box
    rec = DEMO_USERS["reviewer"]
    return DemoUser(
        user_id=rec["user_id"],
        username=rec["username"],
        display_name=rec["display_name"],
        role=rec["role"],
        department=rec["department"],
    )


def require_permission(permission: str):
    def _checker(user: DemoUser = Depends(get_current_user)) -> DemoUser:
        allowed = ROLE_PERMISSIONS.get(user.role, set())
        if permission not in allowed:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail=f"Role '{user.role}' does not have '{permission}' permission in demo RBAC.",
            )
        return user

    return _checker


class SimpleRateLimiter:
    """In-memory sliding-window rate limiter suitable for single-instance demo protection."""

    def __init__(self, max_requests: int = 120, window_seconds: int = 60) -> None:
        self.max_requests = max_requests
        self.window_seconds = window_seconds
        self._hits: Dict[str, List[float]] = defaultdict(list)

    def check(self, key: str) -> bool:
        now = time.monotonic()
        cutoff = now - self.window_seconds
        recent = [t for t in self._hits[key] if t > cutoff]
        if len(recent) >= self.max_requests:
            self._hits[key] = recent
            return False
        recent.append(now)
        self._hits[key] = recent
        return True


rate_limiter = SimpleRateLimiter(max_requests=300, window_seconds=60)
