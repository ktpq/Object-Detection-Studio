import logging
import re
import time
from pathlib import Path

from app.core.config import Settings, get_settings
from app.core.database import connect as default_connect
from app.core.exceptions import AppError

logger = logging.getLogger(__name__)

# ไฟล์ .sql อยู่ข้างโค้ดใน api/db/init ไม่ใช่ที่รากโปรเจกต์ เพื่อให้ image ของ api หยิบไปด้วยได้
SCRIPTS_DIR = Path(__file__).resolve().parents[2] / "db" / "init"

# healthcheck ที่เขียวบอกแค่ว่า engine ตอบ SELECT 1 ได้ ยังไม่ได้แปลว่ารับ login แล้ว
# ปกติ depends_on รอ sqlserver healthy อยู่แล้ว รอบพวกนี้ไว้เผื่อกรณีที่มันตื่นช้ากว่านั้น
RETRY_ATTEMPTS = 5
RETRY_DELAY_SECONDS = 2
# ต้องจำกัดเวลารอ login ไม่งั้น default ของ driver รอเป็นสิบวินาทีต่อรอบ รวมแล้วกินเวลาเป็นนาที
CONNECT_TIMEOUT_SECONDS = 5

# CREATE DATABASE ใส่ parameter ไม่ได้ ชื่อจึงต้องต่อเป็นสตริง ตรงนี้กันของแปลกที่มาจาก env
IDENTIFIER = re.compile(r"^[A-Za-z_][A-Za-z0-9_]*$")


def ensure_database(settings: Settings, connect=default_connect) -> bool:
    """คืน True เมื่อเพิ่งสร้าง False เมื่อมีอยู่แล้ว ต้องเข้าทาง master เพราะต่อ database ที่ยังไม่เกิดไม่ได้"""
    name = settings.db_name
    if not IDENTIFIER.match(name):
        raise AppError(f"ชื่อ database ไม่ใช่ identifier ที่ปลอดภัย: {name!r}")

    with connect(
        settings, database="master", autocommit=True, timeout=CONNECT_TIMEOUT_SECONDS
    ) as conn:
        cursor = conn.cursor()
        try:
            cursor.execute("SELECT DB_ID(?)", name)
            row = cursor.fetchone()
            if row is not None and row[0] is not None:
                return False

            cursor.execute(f"CREATE DATABASE {name}")
        finally:
            cursor.close()

    return True


def apply_sql_scripts(
    settings: Settings, scripts_dir: Path = SCRIPTS_DIR, connect=default_connect
) -> list[str]:
    """รันไฟล์ .sql ทุกตัวเข้า database ปลายทาง sort เองเพราะลำดับจากระบบไฟล์ไม่รับประกัน"""
    scripts = sorted(Path(scripts_dir).glob("*.sql"))
    if not scripts:
        return []

    with connect(settings, autocommit=True, timeout=CONNECT_TIMEOUT_SECONDS) as conn:
        cursor = conn.cursor()
        try:
            for script in scripts:
                cursor.execute(script.read_text(encoding="utf-8"))
        finally:
            cursor.close()

    return [script.name for script in scripts]


def run_db_init(
    settings: Settings | None = None,
    scripts_dir: Path = SCRIPTS_DIR,
    connect=default_connect,
) -> None:
    """สร้าง database แล้วลงสคริปต์ทั้งหมด ทนต่อ SQL Server ที่ยังตื่นไม่เต็มที่ด้วยการ retry"""
    settings = settings or get_settings()
    if not settings.db_auto_init:
        logger.info("ข้าม db init เพราะ DB_AUTO_INIT ปิดอยู่")
        return

    last_error: Exception | None = None
    for attempt in range(1, RETRY_ATTEMPTS + 1):
        try:
            created = ensure_database(settings, connect=connect)
            applied = apply_sql_scripts(settings, scripts_dir, connect=connect)
        except AppError:
            # ชื่อ database ผิดรูป retry กี่รอบก็ไม่หาย โยนออกไปเลย
            raise
        except Exception as exc:
            last_error = exc
            logger.warning("db init ครั้งที่ %s ยังไม่ผ่าน: %s", attempt, exc)
            if attempt < RETRY_ATTEMPTS:
                time.sleep(RETRY_DELAY_SECONDS)
            continue

        logger.info(
            "db init เสร็จ: database %s %s, ลงสคริปต์ %s",
            settings.db_name,
            "ถูกสร้างใหม่" if created else "มีอยู่แล้ว",
            ", ".join(applied) or "(ไม่มีไฟล์)",
        )
        return

    raise AppError(f"db init ล้มครบ {RETRY_ATTEMPTS} ครั้ง ครั้งสุดท้าย: {last_error}")


if __name__ == "__main__":
    # สั่งมือได้ด้วย uv run python -m app.core.db_init เวลาอยากรันซ้ำโดยไม่รีสตาร์ทแอป
    from app.core.log import setup_logging

    setup_logging()
    run_db_init()
