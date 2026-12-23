import sys

# คอนโซล Windows ใช้ cp874 ทำให้ชื่อเทสต์ภาษาไทยในรายงานออกมาเป็นตัวยึกยือ
for _stream in (sys.stdout, sys.stderr):
    _reconfigure = getattr(_stream, "reconfigure", None)
    if _reconfigure is not None:
        _reconfigure(encoding="utf-8", errors="replace")
