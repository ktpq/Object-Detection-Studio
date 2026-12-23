from typing import Literal

from pydantic import BaseModel


class DepStatus(BaseModel):
    """สถานะของ dependency หนึ่งตัวที่ readiness ไปเช็กมา"""

    name: str
    ok: bool
    error: str | None = None


class HealthResponse(BaseModel):
    status: Literal["ok", "degraded"]
    # liveness คืนลิสต์ว่าง เพราะไม่ได้ไปแตะใครเลย
    deps: list[DepStatus] = []
