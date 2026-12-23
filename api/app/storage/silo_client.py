import logging
import time
from typing import Annotated

import boto3
from botocore.client import BaseClient
from botocore.config import Config
from botocore.exceptions import ClientError
from fastapi import Depends, Request

from app.core.config import Settings

logger = logging.getLogger(__name__)

# silo ใช้เวลา start นานกว่า api ต่อไม่ติดรอบแรกเป็นเรื่องปกติ ไม่ใช่ความผิดพลาด
RETRY_ATTEMPTS = 10
RETRY_DELAY_SECONDS = 3

# รหัสที่แปลว่า "ไม่มี bucket นี้" ซึ่งต่างจาก "ต่อไม่ติด" โดยสิ้นเชิง อันแรกต้องสร้าง อันหลังต้องรอ
MISSING_BUCKET_CODES = {"404", "NoSuchBucket", "NotFound"}


def create_storage_client(settings: Settings) -> BaseClient:
    """silo พูด S3 API ได้ เลยใช้ boto3 ตรงๆ แค่เปลี่ยน endpoint_url ให้ชี้มาที่มัน"""
    return boto3.client(
        "s3",
        endpoint_url=settings.storage_endpoint_url,
        aws_access_key_id=settings.storage_access_key,
        aws_secret_access_key=settings.storage_secret_key.get_secret_value(),
        # boto3 บังคับให้มี region แม้ปลายทางไม่ใช่ AWS ค่านี้เป็นแค่ตัวเติมช่อง
        region_name="us-east-1",
        config=Config(signature_version="s3v4"),
    )


def ensure_bucket(client: BaseClient, bucket: str) -> None:
    """สร้าง bucket ให้ถ้ายังไม่มี คน clone repo ไปจะได้ไม่ต้องเข้า console ไปกดสร้างเอง"""
    for attempt in range(1, RETRY_ATTEMPTS + 1):
        try:
            client.head_bucket(Bucket=bucket)
            return
        except ClientError as exc:
            if exc.response.get("Error", {}).get("Code") not in MISSING_BUCKET_CODES:
                raise
            client.create_bucket(Bucket=bucket)
            logger.info("สร้าง bucket %s แล้ว", bucket)
            return
        except Exception as exc:
            logger.warning("ยังต่อ silo ไม่ติด ครั้งที่ %s: %s", attempt, exc)
            if attempt == RETRY_ATTEMPTS:
                raise
            time.sleep(RETRY_DELAY_SECONDS)


def get_storage_client(request: Request) -> BaseClient:
    """client ถูกสร้างครั้งเดียวตอนแอปขึ้นแล้วเก็บไว้ใน app.state ตรงนี้แค่หยิบกลับมา"""
    return request.app.state.storage_client


StorageDep = Annotated[BaseClient, Depends(get_storage_client)]
