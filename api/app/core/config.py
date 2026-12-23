from functools import lru_cache
from pathlib import Path
from typing import Annotated

from fastapi import Depends
from pydantic import AliasChoices, Field, SecretStr
from pydantic_settings import BaseSettings, SettingsConfigDict

# .env อยู่ที่ราก api/ คิดจากตำแหน่งไฟล์นี้เพื่อให้รันจากโฟลเดอร์ไหนก็ได้
# ใน container ไม่มีไฟล์นี้ ค่ามาจาก environment ของ compose แทน ซึ่งมีสิทธิ์เหนือ env_file อยู่แล้ว
ENV_FILE = Path(__file__).resolve().parents[2] / ".env"


class Settings(BaseSettings):
    # extra="ignore" จำเป็น เพราะ compose ยิง env ที่ไม่เกี่ยวกับแอปเข้ามาด้วย ถ้าไม่ยอมแอปจะไม่ขึ้น
    # populate_by_name ให้เทสต์ส่งชื่อฟิลด์ตรงๆ ได้ ไม่ต้องรู้ alias
    model_config = SettingsConfigDict(env_file=ENV_FILE, extra="ignore", populate_by_name=True)

    # แหล่งความจริงเดียวของ prefix ทั้ง route และ swagger อ่านจากตัวนี้
    api_v1_prefix: str = "/api/v1"

    # ---------- SQL Server ----------
    # ค่า default ใช้ตอนรันนอก container ส่วนใน compose ถูกทับด้วย DB_SERVER=sqlserver,1433
    db_server: str = "localhost,14330"
    # AliasChoices ทำให้ .env เก็บค่าเดียว (MSSQL_*) แล้ว compose ทับด้วยชื่อ DB_* ได้โดยไม่ต้องเขียนซ้ำ
    db_name: str = Field(default="obj_detection", validation_alias=AliasChoices("DB_NAME", "MSSQL_DB"))
    db_user: str = "sa"
    db_password: SecretStr = Field(
        default=SecretStr(""),
        validation_alias=AliasChoices("DB_PASSWORD", "MSSQL_SA_PASSWORD"),
    )
    # ให้แอปสร้าง database กับ stored procedure ตอนขึ้น ปิดเมื่อขึ้น production
    db_auto_init: bool = True

    # ---------- silo (object storage) ----------
    # ค่า default ใช้ตอนรันนอก container ใน compose ถูกทับด้วย http://silo:9000
    storage_endpoint_url: str = "http://localhost:9000"
    storage_access_key: str = Field(
        default="minioadmin",
        validation_alias=AliasChoices("STORAGE_ACCESS_KEY", "MINIO_ROOT_USER"),
    )
    storage_secret_key: SecretStr = Field(
        default=SecretStr("minioadmin"),
        validation_alias=AliasChoices("STORAGE_SECRET_KEY", "MINIO_ROOT_PASSWORD"),
    )
    storage_bucket: str = Field(
        default="obj-detection",
        validation_alias=AliasChoices("STORAGE_BUCKET", "SILO_BUCKET"),
    )


@lru_cache
def get_settings() -> Settings:
    """อ่าน env ครั้งเดียวแล้วใช้ซ้ำ ไม่งั้นทุก request จะไปแตะดิสก์"""
    return Settings()


SettingsDep = Annotated[Settings, Depends(get_settings)]
