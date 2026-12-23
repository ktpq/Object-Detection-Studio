import logging
import sys


def setup_logging(level: int = logging.INFO) -> None:
    """คอนโซล Windows ใช้ cp874 ทำให้ log ภาษาไทยออกมาเป็นตัวยึกยือ ต้องบังคับ utf-8 ก่อนตั้ง handler"""
    for stream in (sys.stdout, sys.stderr):
        reconfigure = getattr(stream, "reconfigure", None)
        if reconfigure is not None:
            reconfigure(encoding="utf-8", errors="replace")

    # uvicorn ตั้ง logger ของตัวเองเท่านั้น ไม่แตะ root ถ้าไม่ทำตรงนี้ log ของแอปจะหายเงียบ
    logging.basicConfig(level=level, format="%(levelname)s %(name)s: %(message)s")
