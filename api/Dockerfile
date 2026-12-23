# ตรึงให้ตรงกับ .python-version เพื่อให้ uv.lock ที่ล็อกบนเครื่องใช้ได้กับ image นี้
FROM python:3.13-slim

# mssql-python แถม ODBC driver มาให้ ไม่ต้องลง msodbcsql18 เอง แต่ตัว driver ยังลิงก์หา
# libkrb5.so.3, libgssapi_krb5.so.2, libltdl.so.7 ซึ่ง python:slim ไม่มีมาให้
RUN apt-get update \
    && apt-get install -y --no-install-recommends libkrb5-3 libgssapi-krb5-2 libltdl7 \
    && rm -rf /var/lib/apt/lists/*

# uv มาจาก image ทางการของ astral เร็วกว่าไป pip install
COPY --from=ghcr.io/astral-sh/uv:latest /uv /uvx /usr/local/bin/

# ใช้ python ของ image ไม่ต้องให้ uv ไปโหลดอีกชุด
ENV UV_PYTHON_DOWNLOADS=never \
    UV_PROJECT_ENVIRONMENT=/app/.venv \
    PYTHONUNBUFFERED=1

WORKDIR /app

# คัดลอกแค่ไฟล์ dependency ก่อน ชั้นนี้จะได้ถูก cache ไม่ต้องติดตั้งใหม่ทุกครั้งที่แก้โค้ด
COPY pyproject.toml uv.lock ./
RUN uv sync --frozen --no-install-project

COPY app ./app
COPY db ./db
# เทสต์ติดไปด้วย เพราะ image นี้ใช้ตอน dev จะได้รัน pytest ในคอนเทนเนอร์เพื่อพิสูจน์ว่า wheel ฝั่ง Linux ใช้ได้
COPY tests ./tests
COPY conftest.py ./

# ใส่ venv ลง PATH เพื่อเรียก uvicorn ตรงๆ ได้ ไม่ต้องผ่าน uv run
ENV PATH="/app/.venv/bin:$PATH"

EXPOSE 8000
CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000"]
