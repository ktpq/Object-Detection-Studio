import pytest
from fastapi.testclient import TestClient

from app.core.config import Settings
from app.main import app
from app.modules.health import service
from app.modules.health.schemas import DepStatus

client = TestClient(app)


def make_settings() -> Settings:
    return Settings(db_password="secret@2026", storage_bucket="obj-detection")


def up(name: str) -> DepStatus:
    return DepStatus(name=name, ok=True)


def down(name: str, error: str) -> DepStatus:
    return DepStatus(name=name, ok=False, error=error)


@pytest.fixture
def probes(monkeypatch):
    """ตั้งผลของ probe ทั้งสองได้โดยไม่ต้องมี SQL Server หรือ silo จริง"""

    def setup(database: DepStatus, storage: DepStatus):
        monkeypatch.setattr(service, "probe_database", lambda settings: database)
        monkeypatch.setattr(service, "probe_storage", lambda client, bucket: storage)

    return setup


# ---------- liveness ----------


def test_liveness_ตอบ_ok():
    res = client.get("/api/v1/health")

    assert res.status_code == 200
    assert res.json()["status"] == "ok"


def test_health_ที่ไม่มี_prefix_ต้องเป็น_404():
    # พิสูจน์ว่า prefix ถูกบังคับจริง ไม่ใช่บังเอิญตอบถูกทั้งสองทาง
    assert client.get("/health").status_code == 404


def test_openapi_อยู่ใต้_prefix():
    res = client.get("/api/v1/openapi.json")

    assert res.status_code == 200
    assert "/api/v1/health" in res.json()["paths"]
    assert "/api/v1/health/ready" in res.json()["paths"]


# ---------- readiness ----------


def test_ready_200_เมื่อทั้งคู่ผ่าน(probes):
    probes(up("sqlserver"), up("silo"))

    res = client.get("/api/v1/health/ready")

    assert res.status_code == 200
    assert res.json()["status"] == "ok"


def test_ready_503_เมื่อ_database_ล่ม(probes):
    probes(down("sqlserver", "OperationalError: ต่อไม่ติด"), up("silo"))

    res = client.get("/api/v1/health/ready")

    assert res.status_code == 503
    deps = {d["name"]: d for d in res.json()["deps"]}
    assert deps["sqlserver"]["ok"] is False
    assert deps["silo"]["ok"] is True


def test_ready_503_เมื่อ_silo_ล่ม(probes):
    probes(up("sqlserver"), down("silo", "EndpointConnectionError: ต่อไม่ติด"))

    res = client.get("/api/v1/health/ready")

    assert res.status_code == 503
    deps = {d["name"]: d for d in res.json()["deps"]}
    assert deps["sqlserver"]["ok"] is True
    assert deps["silo"]["ok"] is False


def test_liveness_ยังเขียวตอน_database_ล่ม(probes):
    # liveness กับ readiness ต้องไม่ผูกชะตากัน ไม่งั้น docker จะ restart แอปทิ้งทุกครั้งที่ DB ล่ม
    probes(down("sqlserver", "OperationalError: ต่อไม่ติด"), up("silo"))

    assert client.get("/api/v1/health").status_code == 200


def test_probe_database_พกชนิดกับข้อความของ_exception_จริง(monkeypatch):
    # ถ้าคืนสตริงตายตัว บั๊กในโค้ดเราเองจะถูกกลบกลายเป็น "DB ล่ม"
    def boom(settings, **kwargs):
        raise RuntimeError("login timeout หลัง 1234 ms")

    monkeypatch.setattr(service, "connect", boom)

    dep = service.probe_database(make_settings())

    assert dep.ok is False
    assert "RuntimeError" in dep.error
    assert "1234" in dep.error


def test_probe_database_จำกัดเวลารอ_login(monkeypatch):
    # ค่า default ของ driver รอเป็นสิบวินาที probe ของ docker timeout ไปก่อนแน่
    captured = {}

    def boom(settings, **kwargs):
        captured.update(kwargs)
        raise RuntimeError("ต่อไม่ติด")

    monkeypatch.setattr(service, "connect", boom)

    service.probe_database(make_settings())

    assert 0 < captured["timeout"] <= 5
