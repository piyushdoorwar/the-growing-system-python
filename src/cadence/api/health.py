"""Health checks for the load balancer."""

from fastapi import APIRouter, Response
from sqlalchemy import text

from cadence.deps import Session

router = APIRouter(prefix="/health")


@router.get("/live")
async def live() -> dict[str, str]:
    """The process is up. Nothing else."""
    return {"status": "ok"}


@router.get("/ready")
async def ready(
    session: Session, response: Response
) -> dict[str, str]:
    """Can this instance serve a booking right now?"""
    try:
        await session.execute(text("SELECT 1"))
    except Exception:
        response.status_code = 503
        return {"status": "database unavailable"}
    return {"status": "ok"}
