from dataclasses import dataclass
from datetime import datetime

from app.core.exceptions import AppError

HEALTH_CHECK_PROC = "dbo.HEALTH_CHECK_Q"


@dataclass(frozen=True)
class HealthRow:
    """หนึ่งแถวที่ dbo.HEALTH_CHECK_Q คืนมา เป็นรูปของ DB ไม่ใช่รูปที่ส่งออก API"""

    server_time: datetime
    db_name: str


def fetch_health_row(connection) -> HealthRow:
    """เรียก stored procedure เพื่อพิสูจน์ว่าเส้นทาง proc ใช้ได้จริง ไม่ใช่แค่ต่อ DB ติด"""
    cursor = connection.cursor()
    try:
        cursor.execute(f"EXEC {HEALTH_CHECK_PROC}")
        row = cursor.fetchone()
    finally:
        cursor.close()

    if row is None:
        # proc ที่หายไปกับ proc ที่คืนศูนย์แถวเป็นคนละอาการ ถ้าปล่อยผ่านจะได้ None ที่ไประเบิดทีหลัง
        raise AppError(f"{HEALTH_CHECK_PROC} คืนศูนย์แถว")

    return HealthRow(server_time=row[0], db_name=row[1])
