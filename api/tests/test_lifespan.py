from fastapi.testclient import TestClient

from app import main
from app.core.exceptions import AppError


class FakeS3:
    def head_bucket(self, Bucket):  # noqa: N803
        return {}


def test_แอปยังขึ้นและตอบ_liveness_ได้เมื่อ_db_init_ล้ม(monkeypatch):
    # ถ้าปล่อยให้ db init ฆ่าแอป การแก้โค้ดตอน DB ล่มจะทำให้ reload แล้วแอปตายทั้งตัว
    # และขัดกับหลักที่ว่า liveness ไม่ผูกชะตากับ dependency
    def boom(settings):
        raise AppError("ต่อ SQL Server ไม่ติด")

    monkeypatch.setattr(main, "run_db_init", boom)
    monkeypatch.setattr(main, "create_storage_client", lambda settings: FakeS3())
    monkeypatch.setattr(main, "ensure_bucket", lambda client, bucket: None)

    with TestClient(main.app) as client:
        assert client.get("/api/v1/health").status_code == 200


def test_แอปยังขึ้นได้เมื่อ_silo_ยังไม่พร้อม(monkeypatch):
    def boom(client, bucket):
        raise OSError("ต่อ silo ไม่ติด")

    monkeypatch.setattr(main, "run_db_init", lambda settings: None)
    monkeypatch.setattr(main, "create_storage_client", lambda settings: FakeS3())
    monkeypatch.setattr(main, "ensure_bucket", boom)

    with TestClient(main.app) as client:
        assert client.get("/api/v1/health").status_code == 200
