from contextlib import contextmanager

import pytest

from app.core import db_init
from app.core.config import Settings
from app.core.exceptions import AppError


def make_settings(**overrides) -> Settings:
    base = {
        "db_server": "sqlserver,1433",
        "db_name": "obj_detection",
        "db_user": "sa",
        "db_password": "secret@2026",
        "db_auto_init": True,
    }
    base.update(overrides)
    return Settings(**base)


class FakeCursor:
    def __init__(self, results):
        self.results = list(results)
        self.executed = []

    def execute(self, sql, *params):
        self.executed.append((sql, params))

    def fetchone(self):
        return self.results.pop(0) if self.results else None

    def close(self):
        pass


class FakeConnection:
    def __init__(self, results=()):
        self.cur = FakeCursor(results)

    def cursor(self):
        return self.cur


class FakeConnect:
    """แทน connect() ตัวจริง จดไว้ว่าถูกเรียกด้วย database/autocommit อะไรบ้าง"""

    def __init__(self, *outcomes):
        # outcome เป็น FakeConnection หรือ Exception ที่จะโยนตอนเปิด
        self.outcomes = list(outcomes)
        self.calls = []

    @contextmanager
    def __call__(self, settings, database=None, autocommit=False, timeout=0):
        self.calls.append(
            {"database": database, "autocommit": autocommit, "timeout": timeout}
        )
        outcome = self.outcomes.pop(0)
        if isinstance(outcome, Exception):
            raise outcome
        yield outcome


def test_ensure_database_ต่อ_master_ไม่ใช่_database_ปลายทาง():
    # ต่อเข้า database ที่ยังไม่เกิดไม่ได้ ต้องเข้าทาง master เสมอ
    fake = FakeConnect(FakeConnection(results=[(5,)]))

    db_init.ensure_database(make_settings(), connect=fake)

    assert fake.calls[0]["database"] == "master"
    # CREATE DATABASE รันใน transaction ไม่ได้ ต้อง autocommit
    assert fake.calls[0]["autocommit"] is True
    # ต้องจำกัดเวลารอ login ไม่งั้นแต่ละรอบ retry กินเวลาเป็นสิบวินาที รวมกันเป็นนาที
    assert 0 < fake.calls[0]["timeout"] <= 10


def test_ensure_database_ไม่สร้างซ้ำเมื่อมีอยู่แล้ว():
    conn = FakeConnection(results=[(5,)])

    created = db_init.ensure_database(make_settings(), connect=FakeConnect(conn))

    assert created is False
    assert not any("CREATE DATABASE" in sql for sql, _ in conn.cur.executed)


def test_ensure_database_สร้างเมื่อ_DB_ID_เป็น_None():
    conn = FakeConnection(results=[(None,)])

    created = db_init.ensure_database(make_settings(), connect=FakeConnect(conn))

    assert created is True
    assert any("CREATE DATABASE obj_detection" in sql for sql, _ in conn.cur.executed)


def test_ensure_database_ปฏิเสธชื่อที่ไม่ใช่_identifier():
    # ชื่อ database มาจาก env ซึ่งใส่อะไรก็ได้ และ CREATE DATABASE ใส่ parameter ไม่ได้
    with pytest.raises(AppError):
        db_init.ensure_database(
            make_settings(db_name="obj; DROP DATABASE master--"),
            connect=FakeConnect(FakeConnection(results=[(None,)])),
        )


def test_apply_sql_scripts_รันเรียงตามชื่อไฟล์(tmp_path):
    # เขียนสลับลำดับไว้ เพื่อพิสูจน์ว่ามีการ sort จริง ไม่ได้พึ่งลำดับที่ระบบไฟล์คืนมา
    (tmp_path / "02_second.sql").write_text("SELECT 2", encoding="utf-8")
    (tmp_path / "01_first.sql").write_text("SELECT 1", encoding="utf-8")
    (tmp_path / "notes.txt").write_text("ไม่ใช่ .sql ต้องถูกข้าม", encoding="utf-8")
    conn = FakeConnection()

    applied = db_init.apply_sql_scripts(make_settings(), tmp_path, connect=FakeConnect(conn))

    assert applied == ["01_first.sql", "02_second.sql"]
    assert [sql for sql, _ in conn.cur.executed] == ["SELECT 1", "SELECT 2"]


def test_run_db_init_ไม่ทำอะไรเมื่อปิดสวิตช์():
    fake = FakeConnect()

    db_init.run_db_init(make_settings(db_auto_init=False), connect=fake)

    assert fake.calls == []


def test_run_db_init_retry_แล้วผ่านเมื่อครั้งแรกต่อไม่ติด(tmp_path, monkeypatch):
    # healthcheck เขียวไม่ได้แปลว่า SQL Server รับ login แล้ว รอบแรกล้มเป็นเรื่องปกติ
    monkeypatch.setattr(db_init.time, "sleep", lambda _: None)
    fake = FakeConnect(
        ConnectionError("server ยังไม่รับ login"),
        FakeConnection(results=[(5,)]),
    )

    db_init.run_db_init(make_settings(), scripts_dir=tmp_path, connect=fake)

    assert len(fake.calls) == 2
