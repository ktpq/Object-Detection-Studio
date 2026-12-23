from datetime import datetime

import pytest

from app.core.config import Settings
from app.core.database import build_connection_string
from app.modules.health.repository import HealthRow, fetch_health_row


def make_settings(**overrides) -> Settings:
    base = {
        "db_server": "sqlserver,1433",
        "db_name": "obj_detection",
        "db_user": "sa",
        "db_password": "secret@2026",
    }
    base.update(overrides)
    return Settings(**base)


def test_connection_string_ยอมรับ_self_signed_cert():
    # cert ของ container เป็น self-signed ถ้าไม่มีบรรทัดนี้ Encrypt=yes ที่เป็น default จะทำให้ต่อไม่ติด
    assert "TrustServerCertificate=yes" in build_connection_string(make_settings())


def test_connection_string_ชี้_database_ตาม_settings():
    assert "Database=obj_detection" in build_connection_string(make_settings())


def test_พารามิเตอร์_database_ทับค่าจาก_settings():
    # db_init ต้องต่อ master เพื่อสร้าง database ที่ยังไม่เกิด
    conn_str = build_connection_string(make_settings(), database="master")
    assert "Database=master" in conn_str
    assert "obj_detection" not in conn_str


def test_รหัสผ่านไม่โผล่ใน_repr_ของ_settings():
    assert "secret@2026" not in repr(make_settings())


class FakeCursor:
    def __init__(self, row):
        self._row = row
        self.executed = None

    def execute(self, sql):
        self.executed = sql

    def fetchone(self):
        return self._row

    def close(self):
        pass


class FakeConnection:
    def __init__(self, row):
        self.cur = FakeCursor(row)

    def cursor(self):
        return self.cur


def test_fetch_health_row_แปลงคอลัมน์ตามลำดับของ_proc():
    when = datetime(2026, 12, 23, 10, 0, 0)
    conn = FakeConnection((when, "obj_detection"))

    assert fetch_health_row(conn) == HealthRow(server_time=when, db_name="obj_detection")
    assert "HEALTH_CHECK_Q" in conn.cur.executed


def test_fetch_health_row_โยน_error_ที่บอกชื่อ_proc_เมื่อไม่ได้แถว():
    # proc ที่หายไปกับ proc ที่คืนศูนย์แถวเป็นคนละอาการ ถ้าปล่อยผ่านจะกลายเป็น None ที่ไประเบิดทีหลัง
    with pytest.raises(Exception) as exc:
        fetch_health_row(FakeConnection(None))

    assert "HEALTH_CHECK_Q" in str(exc.value)


class FakeDriver:
    """จดว่า connect ของ driver ถูกเรียกด้วยอะไร"""

    def __init__(self):
        self.kwargs = None

    def connect(self, conn_str, **kwargs):
        self.kwargs = kwargs
        return FakeDriverConnection()


class FakeDriverConnection:
    def __enter__(self):
        return self

    def __exit__(self, *exc):
        return False


def test_connect_ส่ง_login_timeout_ต่อให้_driver(monkeypatch):
    # ถ้าไม่ส่ง readiness จะค้างเป็นสิบวินาทีตอน SQL Server ล่ม ซึ่ง probe ของ docker ทนไม่ไหว
    from app.core import database

    driver = FakeDriver()
    monkeypatch.setattr(database.mssql_python, "connect", driver.connect)

    with database.connect(make_settings(), timeout=3):
        pass

    assert driver.kwargs["timeout"] == 3
