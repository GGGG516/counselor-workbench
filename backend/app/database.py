import sqlite3
import uuid
from contextlib import contextmanager
from datetime import datetime
from app.config import DB_PATH

DEFAULT_SETTINGS = {
    "workbench_title": "韩老师的工作台",
    "teacher_name": "韩老师",
    "theme": "academic-blue",
    "ai_provider": "deepseek",
    "ai_base_url": "https://api.deepseek.com/v1",
    "ai_api_key": "",
    "ai_model": "deepseek-chat",
    "ai_vision_provider": "same",
    "ai_vision_base_url": "",
    "ai_vision_api_key": "",
    "ai_vision_model": "",
    "ai_privacy_mask": "1",
    "risk_days_high": "7",
    "risk_days_key": "14",
    "risk_days_watch": "30",
    "daily_push_time": "08:00",
    "privacy_lock_enabled": "0",
    "privacy_password_hash": "",
    "privacy_password_salt": "",
    "privacy_password_hint": "",
    "privacy_auto_lock_minutes": "15",
}

DEFAULT_QUICK_LINKS = [
    ("知识库与AI", "ima 知识库", "https://ima.qq.com/", "腾讯 ima 个人知识库与辅导员资料库入口", "Collection", 1),
    ("思政与政策", "学习强国", "https://www.xuexi.cn/", "每日思政政策学习与理论权威平台", "Reading", 2),
    ("思政与政策", "全国高校思政网", "https://www.sizhengwang.cn/", "高校思想政治工作网、素能大赛与典型案例", "School", 3),
    ("思政与政策", "中国大学生在线", "https://dxs.moe.gov.cn/", "教育部主办大学生思政与活动资源平台", "Guide", 4),
    ("自媒体运营", "小红书创作服务平台", "https://creator.xiaohongshu.com/", "小红书图文笔记发布与数据分析后台", "Promotion", 5),
    ("自媒体运营", "微信公众平台", "https://mp.weixin.qq.com/", "微信公众号文章编辑与运营后台", "ChatDotSquare", 6),
    ("效率与技能", "教育部大学生就业服务平台", "https://www.ncss.cn/", "国家 24365 大学生就业服务与政策", "Briefcase", 7),
]


def get_connection() -> sqlite3.Connection:
    conn = sqlite3.connect(str(DB_PATH), check_same_thread=False)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON;")
    return conn


@contextmanager
def db_session():
    conn = get_connection()
    try:
        yield conn
        conn.commit()
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()


def init_db():
    with db_session() as conn:
        # 1. 系统配置表
        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS settings (
                key TEXT PRIMARY KEY,
                value TEXT NOT NULL
            )
            """
        )
        for k, v in DEFAULT_SETTINGS.items():
            conn.execute(
                "INSERT OR IGNORE INTO settings (key, value) VALUES (?, ?)",
                (k, v),
            )

        # 2. 学生基本信息表
        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS students (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                student_no TEXT UNIQUE NOT NULL,
                name TEXT NOT NULL,
                gender TEXT DEFAULT '',
                grade TEXT DEFAULT '',
                major TEXT DEFAULT '',
                class_name TEXT DEFAULT '',
                dorm TEXT DEFAULT '',
                phone TEXT DEFAULT '',
                hometown TEXT DEFAULT '',
                political_status TEXT DEFAULT '',
                parent_name TEXT DEFAULT '',
                parent_phone TEXT DEFAULT '',
                hobbies TEXT DEFAULT '',
                specialties TEXT DEFAULT '',
                risk_level TEXT DEFAULT 'normal',
                special_tags TEXT DEFAULT '',
                notes TEXT DEFAULT '',
                created_at TEXT DEFAULT (datetime('now', 'localtime')),
                updated_at TEXT DEFAULT (datetime('now', 'localtime'))
            )
            """
        )

        # 3. 谈心谈话记录表
        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS talks (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                student_id INTEGER NOT NULL,
                talk_date TEXT NOT NULL,
                method TEXT DEFAULT '面谈',
                topic TEXT NOT NULL,
                content TEXT DEFAULT '',
                follow_up TEXT DEFAULT '',
                risk_level TEXT DEFAULT 'normal',
                next_talk_date TEXT DEFAULT '',
                created_at TEXT DEFAULT (datetime('now', 'localtime')),
                FOREIGN KEY (student_id) REFERENCES students(id) ON DELETE CASCADE
            )
            """
        )

        # 4. 毕业就业数据表
        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS employment (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                student_no TEXT DEFAULT '',
                name TEXT NOT NULL,
                class_name TEXT DEFAULT '',
                major TEXT DEFAULT '',
                status TEXT DEFAULT '待就业',
                employer TEXT DEFAULT '',
                industry TEXT DEFAULT '',
                city TEXT DEFAULT '',
                salary REAL DEFAULT 0,
                contact TEXT DEFAULT '',
                notes TEXT DEFAULT '',
                updated_at TEXT DEFAULT (datetime('now', 'localtime'))
            )
            """
        )

        # 5. 提醒与日程表
        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS reminders (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                title TEXT NOT NULL,
                content TEXT DEFAULT '',
                remind_at TEXT NOT NULL,
                repeat_type TEXT DEFAULT 'once',
                priority TEXT DEFAULT 'normal',
                is_done INTEGER DEFAULT 0,
                last_notified_at TEXT DEFAULT '',
                created_at TEXT DEFAULT (datetime('now', 'localtime'))
            )
            """
        )

        # 6. 常用链接入口表
        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS quick_links (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                category TEXT DEFAULT '常用工具',
                title TEXT NOT NULL,
                url TEXT NOT NULL,
                description TEXT DEFAULT '',
                icon TEXT DEFAULT 'Link',
                sort_order INTEGER DEFAULT 100,
                created_at TEXT DEFAULT (datetime('now', 'localtime'))
            )
            """
        )
        link_count = conn.execute("SELECT COUNT(*) AS cnt FROM quick_links").fetchone()["cnt"]
        if link_count == 0:
            conn.executemany(
                """
                INSERT INTO quick_links (category, title, url, description, icon, sort_order)
                VALUES (?, ?, ?, ?, ?, ?)
                """,
                DEFAULT_QUICK_LINKS,
            )

        # 7. 每日时政与思政推送表
        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS daily_news (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                push_date TEXT NOT NULL,
                news_type TEXT DEFAULT 'hotspot',
                title TEXT NOT NULL,
                summary TEXT DEFAULT '',
                counselor_angle TEXT DEFAULT '',
                source_name TEXT DEFAULT '',
                source_url TEXT DEFAULT '',
                is_read INTEGER DEFAULT 0,
                created_at TEXT DEFAULT (datetime('now', 'localtime'))
            )
            """
        )

        # 8. 素能大赛每日题库表
        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS daily_quizzes (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                quiz_date TEXT UNIQUE NOT NULL,
                title TEXT NOT NULL,
                source_mode TEXT DEFAULT 'builtin',
                payload_json TEXT NOT NULL,
                user_answers_json TEXT DEFAULT '{}',
                score INTEGER DEFAULT -1,
                submitted_at TEXT DEFAULT '',
                created_at TEXT DEFAULT (datetime('now', 'localtime'))
            )
            """
        )

        # 9. 错题收藏表
        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS wrong_questions (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                quiz_date TEXT DEFAULT '',
                q_type TEXT NOT NULL,
                question TEXT NOT NULL,
                options_json TEXT DEFAULT '[]',
                answer TEXT DEFAULT '',
                analysis TEXT DEFAULT '',
                my_answer TEXT DEFAULT '',
                note TEXT DEFAULT '',
                created_at TEXT DEFAULT (datetime('now', 'localtime'))
            )
            """
        )

        # 10. 小红书与公众号内容管理表
        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS media_contents (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                platform TEXT DEFAULT 'xiaohongshu',
                title TEXT NOT NULL,
                topic_tag TEXT DEFAULT '',
                status TEXT DEFAULT 'idea',
                publish_date TEXT DEFAULT '',
                content_md TEXT DEFAULT '',
                views INTEGER DEFAULT 0,
                likes INTEGER DEFAULT 0,
                collects INTEGER DEFAULT 0,
                comments INTEGER DEFAULT 0,
                fans_gained INTEGER DEFAULT 0,
                notes TEXT DEFAULT '',
                created_at TEXT DEFAULT (datetime('now', 'localtime')),
                updated_at TEXT DEFAULT (datetime('now', 'localtime'))
            )
            """
        )

        # 增量平滑迁移：为支持跨端智能合并补充 sync_uid 与 updated_at
        _ensure_sync_columns(conn)
        _ensure_ai_tables(conn)


def _ensure_ai_tables(conn: sqlite3.Connection):
    conn.execute(
        """
        CREATE TABLE IF NOT EXISTS ai_sessions (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            title TEXT NOT NULL DEFAULT '新对话',
            created_at TEXT DEFAULT (datetime('now', 'localtime')),
            updated_at TEXT DEFAULT (datetime('now', 'localtime'))
        )
        """
    )
    conn.execute(
        """
        CREATE TABLE IF NOT EXISTS ai_messages (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            session_id INTEGER NOT NULL,
            role TEXT NOT NULL,
            content TEXT DEFAULT '',
            images_json TEXT DEFAULT '[]',
            files_json TEXT DEFAULT '[]',
            actions_json TEXT DEFAULT '[]',
            masked_notice TEXT DEFAULT '',
            created_at TEXT DEFAULT (datetime('now', 'localtime')),
            FOREIGN KEY (session_id) REFERENCES ai_sessions(id) ON DELETE CASCADE
        )
        """
    )
    msg_cols = {r["name"] for r in conn.execute("PRAGMA table_info(ai_messages)").fetchall()}
    if "files_json" not in msg_cols:
        conn.execute("ALTER TABLE ai_messages ADD COLUMN files_json TEXT DEFAULT '[]'")
    conn.execute(
        """
        CREATE TABLE IF NOT EXISTS ai_uploaded_files (
            file_id TEXT PRIMARY KEY,
            filename TEXT NOT NULL,
            file_kind TEXT NOT NULL,
            file_size INTEGER DEFAULT 0,
            sheet_name TEXT DEFAULT '',
            sheet_names_json TEXT DEFAULT '[]',
            header_row_idx INTEGER DEFAULT 0,
            headers_json TEXT DEFAULT '[]',
            rows_json TEXT DEFAULT '[]',
            row_count INTEGER DEFAULT 0,
            text_content TEXT DEFAULT '',
            created_at TEXT DEFAULT (datetime('now', 'localtime'))
        )
        """
    )


def _ensure_sync_columns(conn: sqlite3.Connection):
    migrations = [
        ("talks", "sync_uid", "TEXT DEFAULT ''"),
        ("talks", "updated_at", "TEXT DEFAULT ''"),
        ("reminders", "sync_uid", "TEXT DEFAULT ''"),
        ("reminders", "updated_at", "TEXT DEFAULT ''"),
        ("employment", "sync_uid", "TEXT DEFAULT ''"),
        ("media_contents", "sync_uid", "TEXT DEFAULT ''"),
    ]
    for table, col, col_def in migrations:
        cols = {r["name"] for r in conn.execute(f"PRAGMA table_info({table})").fetchall()}
        if col not in cols:
            conn.execute(f"ALTER TABLE {table} ADD COLUMN {col} {col_def}")

    for table in ("talks", "reminders", "employment", "media_contents"):
        rows = conn.execute(
            f"SELECT id FROM {table} WHERE sync_uid IS NULL OR sync_uid = ''"
        ).fetchall()
        for r in rows:
            conn.execute(
                f"UPDATE {table} SET sync_uid = ? WHERE id = ?",
                (uuid.uuid4().hex, r["id"]),
            )

    for table in ("talks", "reminders"):
        conn.execute(
            f"UPDATE {table} SET updated_at = created_at WHERE (updated_at IS NULL OR updated_at = '') AND created_at != ''"
        )

    conn.execute(
        """
        CREATE TABLE IF NOT EXISTS sync_tombstones (
            entity_type TEXT NOT NULL,
            entity_key TEXT NOT NULL,
            deleted_at TEXT NOT NULL,
            PRIMARY KEY (entity_type, entity_key)
        )
        """
    )


def _ensure_tombstone_table(conn: sqlite3.Connection):
    conn.execute(
        """
        CREATE TABLE IF NOT EXISTS sync_tombstones (
            entity_type TEXT NOT NULL,
            entity_key TEXT NOT NULL,
            deleted_at TEXT NOT NULL,
            PRIMARY KEY (entity_type, entity_key)
        )
        """
    )


def record_tombstone(conn: sqlite3.Connection, entity_type: str, entity_key: str, deleted_at: str = ""):
    key = str(entity_key or "").strip()
    if not key:
        return
    _ensure_tombstone_table(conn)
    ts = deleted_at.strip() if deleted_at else datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    conn.execute(
        """
        INSERT INTO sync_tombstones (entity_type, entity_key, deleted_at)
        VALUES (?, ?, ?)
        ON CONFLICT(entity_type, entity_key)
        DO UPDATE SET deleted_at = CASE WHEN excluded.deleted_at > sync_tombstones.deleted_at THEN excluded.deleted_at ELSE sync_tombstones.deleted_at END
        """,
        (entity_type, key, ts),
    )


def clear_tombstone(conn: sqlite3.Connection, entity_type: str, entity_key: str):
    key = str(entity_key or "").strip()
    if not key:
        return
    _ensure_tombstone_table(conn)
    conn.execute(
        "DELETE FROM sync_tombstones WHERE entity_type = ? AND entity_key = ?",
        (entity_type, key),
    )
