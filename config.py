from pathlib import Path

import pymysql

from utils.ssl_util import get_ssl_context

# 项目根目录
BASE_DIR = Path(__file__).resolve().parent

# Excel接口测试用例
EXCEL_PATH = (BASE_DIR / "data" / "AI智能作业批改系统-接口自动化测试用例.xlsx")
BASE_URL = "http://localhost:8000"
ADMIN = "admin"
ADMIN_PASSWORD = "admin123"
TEACHER = "teacher"
TEACHER_PASSWORD = "123456789"
DB_CONFIG = {
    "host": "127.0.0.1",
    "port": 3307,
    "user": "root",
    "password": "MyStrongPwd_2026!",
    "database": "ai_smart_review",
    "charset": "utf8mb4",
    "cursorclass": pymysql.cursors.DictCursor,
    "ssl": get_ssl_context(),
}
