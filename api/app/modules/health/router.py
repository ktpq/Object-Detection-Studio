from fastapi import APIRouter, Response, status

from app.core.config import SettingsDep
from app.storage.silo_client import StorageDep

from .schemas import HealthResponse
from .service import check_liveness, check_readiness

# router รู้จักแค่ /health ส่วน /api/v1 ไปเติมที่ main.py ที่เดียว
router = APIRouter(prefix="/health", tags=["health"])


@router.get("", response_model=HealthResponse)
def read_liveness() -> HealthResponse:
    return check_liveness()


# ประกาศเป็น def ไม่ใช่ async def เพราะข้างในเรียก driver ของ SQL Server ที่เป็น sync ล้วน
# ถ้าเป็น async def จะบล็อก event loop ทั้งแอป
@router.get(
    "/ready",
    response_model=HealthResponse,
    responses={status.HTTP_503_SERVICE_UNAVAILABLE: {"model": HealthResponse}},
)
def read_readiness(
    response: Response, settings: SettingsDep, storage: StorageDep
) -> HealthResponse:
    report = check_readiness(settings, storage)
    # ตั้ง status code ผ่าน response ที่รับเข้ามา เพื่อให้ body ยังเป็น HealthResponse เต็มรูปแบบ
    if report.status != "ok":
        response.status_code = status.HTTP_503_SERVICE_UNAVAILABLE
    return report
