from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse


class AppError(Exception):
    """ฐานของ error ที่โมดูลต่างๆ โยนออกมา โมดูลใหม่สืบจากตัวนี้แล้วทับ status_code เอา"""

    status_code = 500

    def __init__(self, message: str) -> None:
        super().__init__(message)
        self.message = message


def register_exception_handlers(app: FastAPI) -> None:
    """รวมการแปลง AppError เป็น JSON ไว้ที่เดียว route แต่ละตัวจะได้ไม่ต้อง try เอง"""

    @app.exception_handler(AppError)
    async def handle_app_error(request: Request, exc: AppError) -> JSONResponse:
        return JSONResponse(status_code=exc.status_code, content={"detail": exc.message})
