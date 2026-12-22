from pathlib import Path

# 项目根目录：e:\辅导员工作台制作
BASE_DIR = Path(__file__).resolve().parents[2]
DATA_DIR = BASE_DIR / "data"
ARCHIVE_DIR = BASE_DIR / "归档资料"
BACKUP_DIR = BASE_DIR / "备份"
STATIC_DIR = BASE_DIR / "backend" / "static"
DB_PATH = DATA_DIR / "workbench.db"

# 确保必要目录存在
DATA_DIR.mkdir(parents=True, exist_ok=True)
ARCHIVE_DIR.mkdir(parents=True, exist_ok=True)
BACKUP_DIR.mkdir(parents=True, exist_ok=True)
