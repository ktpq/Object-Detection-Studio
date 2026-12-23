import pytest
from botocore.exceptions import ClientError, EndpointConnectionError

from app.core.config import Settings
from app.storage import silo_client
from app.storage.silo_client import create_storage_client, ensure_bucket


def make_settings(**overrides) -> Settings:
    base = {
        "storage_endpoint_url": "http://silo:9000",
        "storage_access_key": "minioadmin",
        "storage_secret_key": "minioadmin",
        "storage_bucket": "obj-detection",
    }
    base.update(overrides)
    return Settings(**base)


def not_found() -> ClientError:
    return ClientError({"Error": {"Code": "404", "Message": "Not Found"}}, "HeadBucket")


class FakeS3:
    def __init__(self, head_outcomes):
        self.head_outcomes = list(head_outcomes)
        self.created = []

    def head_bucket(self, Bucket):  # noqa: N803 - ชื่อ keyword ของ boto3
        outcome = self.head_outcomes.pop(0)
        if isinstance(outcome, Exception):
            raise outcome
        return outcome

    def create_bucket(self, Bucket):  # noqa: N803
        self.created.append(Bucket)


def test_client_ชี้ไปที่_endpoint_ของ_silo():
    assert create_storage_client(make_settings()).meta.endpoint_url == "http://silo:9000"


def test_ไม่สร้างซ้ำเมื่อ_bucket_มีอยู่แล้ว():
    client = FakeS3([{}])

    ensure_bucket(client, "obj-detection")

    assert client.created == []


def test_สร้างเมื่อยังไม่มี_bucket():
    client = FakeS3([not_found()])

    ensure_bucket(client, "obj-detection")

    assert client.created == ["obj-detection"]


def test_retry_เมื่อ_silo_ตื่นช้ากว่า_api(monkeypatch):
    # api ขึ้นก่อน silo ได้ เพราะ silo ใช้เวลา start นานกว่า ต่อไม่ติดรอบแรกเป็นเรื่องปกติ
    monkeypatch.setattr(silo_client.time, "sleep", lambda _: None)
    client = FakeS3([EndpointConnectionError(endpoint_url="http://silo:9000"), {}])

    ensure_bucket(client, "obj-detection")

    assert client.created == []


def test_ยอมแพ้เมื่อต่อไม่ติดจนครบรอบ(monkeypatch):
    monkeypatch.setattr(silo_client.time, "sleep", lambda _: None)
    fails = [EndpointConnectionError(endpoint_url="http://silo:9000")] * silo_client.RETRY_ATTEMPTS
    client = FakeS3(fails)

    with pytest.raises(Exception):
        ensure_bucket(client, "obj-detection")
