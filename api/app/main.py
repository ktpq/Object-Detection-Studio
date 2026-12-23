import logging
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

from fastapi import APIRouter, FastAPI

from app.core.config import get_settings
from app.core.db_init import run_db_init
from app.core.exceptions import register_exception_handlers
from app.core.log import setup_logging
from app.modules.health.router import router as health_router
from app.storage.silo_client import create_storage_client, ensure_bucket

setup_logging()
logger = logging.getLogger(__name__)
settings = get_settings()


@asynccontextmanager
async def lifespan(app: FastAPI) -> AsyncIterator[None]:
    # dependency ที่ยังไม่พร้อมต้องไม่กันแอปไม่ให้ขึ้น ไม่งั้นแก้โค้ดตอน DB ล่มแล้ว reload จะทำให้แอปตายทั้งตัว
    # และขัดกับหลักที่ว่า liveness ไม่ผูกชะตากับ dependency ปล่อยให้ /health/ready เป็นคนรายงานแทน
    # driver เป็น sync ล้วน แต่ตรงนี้รันก่อนเปิดรับ request จึงไม่มีใครถูกบล็อก
    try:
        run_db_init(settings)
    except Exception as exc:
        logger.error("db init ไม่สำเร็จ แอปจะขึ้นต่อแต่ /health/ready จะเป็น degraded: %s", exc)

    # client ตัวเดียวใช้ทั้งแอป สร้างใหม่ทุก request จะเสียเวลาเปิด session ซ้ำเปล่าๆ
    app.state.storage_client = create_storage_client(settings)
    try:
        ensure_bucket(app.state.storage_client, settings.storage_bucket)
    except Exception as exc:
        logger.error("เตรียม bucket ไม่สำเร็จ แอปจะขึ้นต่อ: %s", exc)

    yield


app = FastAPI(
    title="obj-detection API",
    # swagger กับ openapi ต้องอยู่ใต้ prefix เดียวกับ route ไม่งั้น reverse proxy ที่ตัดตาม prefix จะหาไม่เจอ
    docs_url=f"{settings.api_v1_prefix}/docs",
    redoc_url=f"{settings.api_v1_prefix}/redoc",
    openapi_url=f"{settings.api_v1_prefix}/openapi.json",
    lifespan=lifespan,
)

# lifespan เป็นคนเติมค่าจริง ตั้งไว้ก่อนเพื่อให้ dependency resolve ได้ตอนเทสต์ที่ไม่ได้รัน lifespan
app.state.storage_client = None

register_exception_handlers(app)

# จุดเดียวที่รู้จัก /api/v1 โมดูลใหม่มา include_router ตรงนี้
api_v1 = APIRouter(prefix=settings.api_v1_prefix)
api_v1.include_router(health_router)
app.include_router(api_v1)
