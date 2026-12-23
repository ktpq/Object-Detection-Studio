from botocore.client import BaseClient

from app.core.config import Settings
from app.core.database import connect

from .repository import fetch_health_row
from .schemas import DepStatus, HealthResponse

SQLSERVER = "sqlserver"
SILO = "silo"

# ค่า default ของ driver รอเป็นสิบวินาที ซึ่งนานเกินกว่าที่ probe ของ docker จะทน
# readiness ต้องตอบเร็วแม้ตอบว่าพัง
PROBE_TIMEOUT_SECONDS = 3


def check_liveness() -> HealthResponse:
    """บอกว่าโปรเซสยังอยู่ ไม่แตะ dependency เลย เพื่อให้ docker ไม่ restart แอปตอน DB ล่ม"""
    return HealthResponse(status="ok", deps=[])


def describe_error(exc: Exception) -> str:
    """พกชนิดของ exception มาด้วยเสมอ ไม่งั้นบั๊กในโค้ดเราเองจะถูกกลบกลายเป็น dependency ล่ม"""
    return f"{type(exc).__name__}: {exc}"


def probe_database(settings: Settings) -> DepStatus:
    """เปิด connection เองแทนที่จะรับผ่าน DbConnectionDep
    ถ้ารับผ่าน dependency พอ DB ล่มจะ raise ก่อนเข้า handler แล้วได้ 500 เปล่าๆ แทน 503 ที่บอกว่าใครล่ม"""
    try:
        with connect(settings, timeout=PROBE_TIMEOUT_SECONDS) as connection:
            fetch_health_row(connection)
    except Exception as exc:
        return DepStatus(name=SQLSERVER, ok=False, error=describe_error(exc))

    return DepStatus(name=SQLSERVER, ok=True)


def probe_storage(client: BaseClient, bucket: str) -> DepStatus:
    try:
        client.head_bucket(Bucket=bucket)
    except Exception as exc:
        return DepStatus(name=SILO, ok=False, error=describe_error(exc))

    return DepStatus(name=SILO, ok=True)


def check_readiness(settings: Settings, client: BaseClient) -> HealthResponse:
    """เรียก probe ทั้งสองเสมอ ไม่ลัดวงจรเมื่อตัวแรกล้ม เพราะอยากรู้ว่าใครล่มบ้าง ไม่ใช่ใครล่มก่อน"""
    deps = [probe_database(settings), probe_storage(client, settings.storage_bucket)]
    return HealthResponse(
        status="ok" if all(dep.ok for dep in deps) else "degraded",
        deps=deps,
    )