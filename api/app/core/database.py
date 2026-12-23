from collections.abc import Iterator
from contextlib import contextmanager
from typing import Annotated

import mssql_python
from fastapi import Depends
from mssql_python import Connection

from app.core.config import Settings, get_settings


def build_connection_string(settings: Settings, database: str | None = None) -> str:
    """database ทับค่าจาก settings ได้ เพราะ db_init ต้องต่อ master เพื่อสร้าง database ที่ยังไม่เกิด"""
    parts = [
        f"Server={settings.db_server}",
        f"Database={database or settings.db_name}",
        f"Uid={settings.db_user}",
        f"Pwd={settings.db_password.get_secret_value()}",
        "Encrypt=yes",
        # cert ของ container เป็น self-signed ไม่มีใครเซ็นให้ ถ้าไม่ยอมรับตรงนี้จะต่อไม่ติดเลย
        "TrustServerCertificate=yes",
    ]
    return ";".join(parts) + ";"


@contextmanager
def connect(
    settings: Settings,
    database: str | None = None,
    autocommit: bool = False,
    timeout: int = 0,
) -> Iterator[Connection]:
    """pooling ของ driver เปิดมาให้ default ไม่ต้องตั้งเพิ่ม
    autocommit ต้องเป็น True เวลาสั่ง CREATE DATABASE เพราะ SQL Server ห้ามรันใน transaction
    timeout คือ login timeout วินาที 0 แปลว่าใช้ค่าของ driver ซึ่งรอนานเป็นสิบวินาที"""
    with mssql_python.connect(
        build_connection_string(settings, database),
        autocommit=autocommit,
        timeout=timeout,
    ) as connection:
        yield connection


def get_db_connection(
    settings: Annotated[Settings, Depends(get_settings)],
) -> Iterator[Connection]:
    """dependency ของ route ที่ต้องคุย DB ปิด connection ให้เองเมื่อจบ request
    readiness จงใจไม่ใช้ตัวนี้ เพราะถ้า DB ล่มจะ raise ตั้งแต่ตอน resolve dependency แล้วได้ 500 เปล่าๆ"""
    with connect(settings) as connection:
        yield connection


DbConnectionDep = Annotated[Connection, Depends(get_db_connection)]
