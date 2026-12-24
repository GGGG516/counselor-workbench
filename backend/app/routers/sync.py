import io
import json
import uuid
import zipfile
from datetime import datetime
from pathlib import Path
from urllib.parse import quote

from fastapi import APIRouter, File, Form, HTTPException, UploadFile
from fastapi.responses import Response, StreamingResponse
from pydantic import BaseModel

from app.config import BACKUP_DIR, DB_PATH
from app.database import _ensure_sync_columns, clear_tombstone, db_session, record_tombstone
from app.routers.backup import _write_atomic_db_to_zip
from app.routers.talks import _sync_student_risk
from app.services.sync_crypto import decrypt_sync_package, encrypt_sync_package

router = APIRouter(prefix="/api/sync", tags=["sync"])

MOBILE_HTML_PATH = Path(__file__).resolve().parents[1] / "assets" / "mobile_workbench.html"
ANDROID_APK_PATH = Path(__file__).resolve().parents[1] / "assets" / "韩老师工作台_安卓版.apk"


class ExportSyncPayload(BaseModel):
    password: str


def _auto_snapshot_before_merge():
    if not DB_PATH.exists():
        return ""
    BACKUP_DIR.mkdir(parents=True, exist_ok=True)
    snap_name = f"同步合并前快照_{datetime.now().strftime('%Y%m%d_%H%M%S')}.zip"
    snap_path = BACKUP_DIR / snap_name
    with zipfile.ZipFile(snap_path, "w", compression=zipfile.ZIP_DEFLATED) as zf:
        _write_atomic_db_to_zip(zf)
    return snap_name


@router.post("/export")
def export_sync_package(payload: ExportSyncPayload):
    pwd = payload.password.strip()
    if len(pwd) < 4:
        raise HTTPException(status_code=400, detail="同步密码长度至少为 4 位")

    with db_session() as conn:
        _ensure_sync_columns(conn)
        settings_rows = conn.execute(
            """
            SELECT key, value FROM settings
            WHERE key IN ('teacher_name', 'theme', 'risk_days_high', 'risk_days_key', 'risk_days_watch')
            """
        ).fetchall()
        meta = {r["key"]: r["value"] for r in settings_rows}
        meta["exported_at"] = datetime.now().strftime("%Y-%m-%d %H:%M:%S")

        students = [
            dict(r)
            for r in conn.execute("SELECT * FROM students ORDER BY class_name, student_no").fetchall()
        ]
        talks = [
            dict(r)
            for r in conn.execute(
                """
                SELECT t.*, s.student_no, s.name AS student_name, s.class_name
                FROM talks t JOIN students s ON s.id = t.student_id
                ORDER BY t.talk_date DESC, t.id DESC
                """
            ).fetchall()
        ]
        reminders = [
            dict(r)
            for r in conn.execute("SELECT * FROM reminders ORDER BY is_done ASC, remind_at ASC").fetchall()
        ]
        employment = [
            dict(r)
            for r in conn.execute("SELECT * FROM employment ORDER BY class_name, student_no").fetchall()
        ]
        links = [
            dict(r)
            for r in conn.execute("SELECT * FROM quick_links ORDER BY sort_order ASC, id ASC").fetchall()
        ]

        # 最近 20 条热点与思政，供手机离线阅读
        news = [
            dict(r)
            for r in conn.execute(
                "SELECT push_date, news_type, title, summary, counselor_angle, source_name, source_url "
                "FROM daily_news ORDER BY push_date DESC, id ASC LIMIT 20"
            ).fetchall()
        ]

        # 最新一套素能大赛每日题库，供手机通勤离线刷题
        quiz_row = conn.execute(
            "SELECT quiz_date, title, payload_json, user_answers_json, score "
            "FROM daily_quizzes ORDER BY quiz_date DESC LIMIT 1"
        ).fetchone()
        latest_quiz = None
        if quiz_row:
            latest_quiz = {
                "quiz_date": quiz_row["quiz_date"],
                "title": quiz_row["title"],
                "payload": json.loads(quiz_row["payload_json"]),
                "user_answers": json.loads(quiz_row["user_answers_json"] or "{}"),
                "score": quiz_row["score"],
            }

        deleted_students = [
            {"student_no": r["entity_key"], "deleted_at": r["deleted_at"]}
            for r in conn.execute(
                "SELECT entity_key, deleted_at FROM sync_tombstones WHERE entity_type = 'student'"
            ).fetchall()
        ]
        deleted_talks = [
            {"sync_uid": r["entity_key"], "deleted_at": r["deleted_at"]}
            for r in conn.execute(
                "SELECT entity_key, deleted_at FROM sync_tombstones WHERE entity_type = 'talk'"
            ).fetchall()
        ]
        deleted_reminders = [
            {"sync_uid": r["entity_key"], "deleted_at": r["deleted_at"]}
            for r in conn.execute(
                "SELECT entity_key, deleted_at FROM sync_tombstones WHERE entity_type = 'reminder'"
            ).fetchall()
        ]
        deleted_employment = [
            {"sync_uid": r["entity_key"], "deleted_at": r["deleted_at"]}
            for r in conn.execute(
                "SELECT entity_key, deleted_at FROM sync_tombstones WHERE entity_type = 'employment'"
            ).fetchall()
        ]

    sync_data = {
        "schema_version": 1,
        "meta": meta,
        "students": students,
        "deleted_students": deleted_students,
        "deleted_talks": deleted_talks,
        "deleted_reminders": deleted_reminders,
        "deleted_employment": deleted_employment,
        "talks": talks,
        "reminders": reminders,
        "employment": employment,
        "links": links,
        "daily_news": news,
        "latest_quiz": latest_quiz,
    }

    encrypted_bytes = encrypt_sync_package(sync_data, pwd, source="desktop")
    teacher = meta.get("teacher_name", "韩老师")
    ts = datetime.now().strftime("%Y%m%d_%H%M%S")
    filename = quote(f"{teacher}同步包_{ts}.wbpkg")

    return StreamingResponse(
        io.BytesIO(encrypted_bytes),
        media_type="application/octet-stream",
        headers={"Content-Disposition": f"attachment; filename*=UTF-8''{filename}"},
    )


@router.post("/merge")
async def merge_sync_package(
    password: str = Form(...),
    file: UploadFile = File(...),
):
    raw = await file.read()
    try:
        dec = decrypt_sync_package(raw, password.strip())
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))

    data = dec["payload"]
    snap_name = _auto_snapshot_before_merge()

    stats = {
        "students_added": 0,
        "students_updated": 0,
        "students_deleted": 0,
        "talks_added": 0,
        "talks_updated": 0,
        "talks_deleted": 0,
        "reminders_added": 0,
        "reminders_updated": 0,
        "reminders_deleted": 0,
        "employment_added": 0,
        "employment_updated": 0,
        "employment_deleted": 0,
        "links_added": 0,
        "snapshot": snap_name,
        "source": dec["envelope"].get("source", "mobile"),
        "exported_at": dec["envelope"].get("exported_at", ""),
    }

    affected_student_ids = set()

    with db_session() as conn:
        _ensure_sync_columns(conn)

        # 0. 先同步对方端删除的学生标记（防止删掉的学生回流“复活”）
        for d in data.get("deleted_students") or []:
            sno = str(d.get("student_no", "")).strip()
            del_ts = str(d.get("deleted_at", "")).strip() or datetime.now().strftime("%Y-%m-%d %H:%M:%S")
            if not sno:
                continue
            record_tombstone(conn, "student", sno, del_ts)
            existing = conn.execute(
                "SELECT id, created_at, updated_at FROM students WHERE student_no = ?", (sno,)
            ).fetchone()
            if existing:
                local_ts = str(existing["updated_at"] or existing["created_at"] or "")
                if not local_ts or del_ts >= local_ts:
                    conn.execute("DELETE FROM students WHERE id = ?", (existing["id"],))
                    stats["students_deleted"] += 1

        tombstones = {
            r["entity_key"]: r["deleted_at"]
            for r in conn.execute(
                "SELECT entity_key, deleted_at FROM sync_tombstones WHERE entity_type = 'student'"
            ).fetchall()
        }

        # 0.5 同步对方端删除的谈话 / 待办 / 就业墓碑
        for entity_type, payload_key, table_name, stat_key in [
            ("talk", "deleted_talks", "talks", "talks_deleted"),
            ("reminder", "deleted_reminders", "reminders", "reminders_deleted"),
            ("employment", "deleted_employment", "employment", "employment_deleted"),
        ]:
            for d in data.get(payload_key) or []:
                uid_key = str(d.get("sync_uid", "")).strip()
                del_ts = str(d.get("deleted_at", "")).strip() or datetime.now().strftime("%Y-%m-%d %H:%M:%S")
                if not uid_key:
                    continue
                record_tombstone(conn, entity_type, uid_key, del_ts)
                if table_name == "talks":
                    row = conn.execute(
                        "SELECT id, student_id, created_at, updated_at FROM talks WHERE sync_uid = ?",
                        (uid_key,),
                    ).fetchone()
                elif table_name == "reminders":
                    row = conn.execute(
                        "SELECT id, created_at, updated_at FROM reminders WHERE sync_uid = ?",
                        (uid_key,),
                    ).fetchone()
                else:
                    row = conn.execute(
                        "SELECT id, updated_at FROM employment WHERE sync_uid = ?",
                        (uid_key,),
                    ).fetchone()
                if row:
                    local_ts = str((row["updated_at"] if "updated_at" in row.keys() else "") or (row["created_at"] if "created_at" in row.keys() else "") or "")
                    if not local_ts or del_ts >= local_ts:
                        conn.execute(f"DELETE FROM {table_name} WHERE id = ?", (row["id"],))
                        stats[stat_key] += 1
                        if table_name == "talks":
                            affected_student_ids.add(row["student_id"])

        talk_tombstones = {
            r["entity_key"]: r["deleted_at"]
            for r in conn.execute(
                "SELECT entity_key, deleted_at FROM sync_tombstones WHERE entity_type = 'talk'"
            ).fetchall()
        }
        reminder_tombstones = {
            r["entity_key"]: r["deleted_at"]
            for r in conn.execute(
                "SELECT entity_key, deleted_at FROM sync_tombstones WHERE entity_type = 'reminder'"
            ).fetchall()
        }
        employment_tombstones = {
            r["entity_key"]: r["deleted_at"]
            for r in conn.execute(
                "SELECT entity_key, deleted_at FROM sync_tombstones WHERE entity_type = 'employment'"
            ).fetchall()
        }

        # 1. 智能合并学生表（按 student_no）
        for s in data.get("students") or []:
            sno = str(s.get("student_no", "")).strip()
            name = str(s.get("name", "")).strip()
            if not sno or not name:
                continue
            incoming_ts = str(s.get("updated_at") or s.get("created_at") or "")
            tomb_ts = tombstones.get(sno)
            if tomb_ts and (not incoming_ts or incoming_ts <= tomb_ts):
                continue
            if tomb_ts and incoming_ts > tomb_ts:
                clear_tombstone(conn, "student", sno)
                tombstones.pop(sno, None)
            existing = conn.execute(
                "SELECT * FROM students WHERE student_no = ?", (sno,)
            ).fetchone()

            if not existing:
                conn.execute(
                    """
                    INSERT INTO students (
                        student_no, name, gender, grade, major, class_name, dorm, phone,
                        hometown, political_status, parent_name, parent_phone,
                        hobbies, specialties, risk_level, special_tags, notes, updated_at
                    ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                    """,
                    (
                        sno, name, s.get("gender", ""), s.get("grade", ""), s.get("major", ""),
                        s.get("class_name", ""), s.get("dorm", ""), s.get("phone", ""),
                        s.get("hometown", ""), s.get("political_status", ""),
                        s.get("parent_name", ""), s.get("parent_phone", ""),
                        s.get("hobbies", ""), s.get("specialties", ""),
                        s.get("risk_level", "normal") or "normal",
                        s.get("special_tags", ""), s.get("notes", ""),
                        incoming_ts or datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
                    ),
                )
                stats["students_added"] += 1
            else:
                local_ts = str(existing["updated_at"] or existing["created_at"] or "")
                if incoming_ts and incoming_ts > local_ts:
                    # 仅在对方更新时间更晚时合并，且不把已有非空字段覆盖成空
                    def pick(field: str):
                        nv = s.get(field)
                        if nv is not None and str(nv).strip() != "":
                            return str(nv).strip()
                        return existing[field]

                    conn.execute(
                        """
                        UPDATE students SET
                            name=?, gender=?, grade=?, major=?, class_name=?, dorm=?, phone=?,
                            hometown=?, political_status=?, parent_name=?, parent_phone=?,
                            hobbies=?, specialties=?, risk_level=?, special_tags=?, notes=?, updated_at=?
                        WHERE id=?
                        """,
                        (
                            pick("name"), pick("gender"), pick("grade"), pick("major"),
                            pick("class_name"), pick("dorm"), pick("phone"), pick("hometown"),
                            pick("political_status"), pick("parent_name"), pick("parent_phone"),
                            pick("hobbies"), pick("specialties"), pick("risk_level"),
                            pick("special_tags"), pick("notes"), incoming_ts, existing["id"],
                        ),
                    )
                    stats["students_updated"] += 1

        # 2. 智能合并谈心谈话表（按 sync_uid + student_no 挂接）
        for t in data.get("talks") or []:
            sno = str(t.get("student_no", "")).strip()
            topic = str(t.get("topic", "")).strip()
            talk_date = str(t.get("talk_date", "")).strip()
            if not sno or not topic or not talk_date:
                continue

            stu_row = conn.execute("SELECT id FROM students WHERE student_no = ?", (sno,)).fetchone()
            if not stu_row:
                tomb_ts = tombstones.get(sno)
                talk_ts = str(t.get("updated_at") or t.get("created_at") or "")
                if tomb_ts and (not talk_ts or talk_ts <= tomb_ts):
                    continue
                # 兜底自动建档，防止丢失移动端谈话记录
                cur = conn.execute(
                    "INSERT INTO students (student_no, name, class_name, risk_level) VALUES (?, ?, ?, ?)",
                    (sno, t.get("student_name") or sno, t.get("class_name") or "", t.get("risk_level") or "normal"),
                )
                student_id = cur.lastrowid
                stats["students_added"] += 1
            else:
                student_id = stu_row["id"]

            uid = str(t.get("sync_uid") or "").strip() or uuid.uuid4().hex
            incoming_ts = str(t.get("updated_at") or t.get("created_at") or "")
            t_tomb = talk_tombstones.get(uid)
            if t_tomb and (not incoming_ts or incoming_ts <= t_tomb):
                continue
            if t_tomb and incoming_ts > t_tomb:
                clear_tombstone(conn, "talk", uid)
                talk_tombstones.pop(uid, None)
            existing = conn.execute("SELECT * FROM talks WHERE sync_uid = ?", (uid,)).fetchone()
            if not existing:
                # 兼容无 uid 的内容去重
                existing = conn.execute(
                    "SELECT * FROM talks WHERE student_id = ? AND talk_date = ? AND topic = ? AND content = ?",
                    (student_id, talk_date, topic, t.get("content", "")),
                ).fetchone()

            if not existing:
                conn.execute(
                    """
                    INSERT INTO talks (
                        student_id, talk_date, method, topic, content, follow_up,
                        risk_level, next_talk_date, sync_uid, updated_at
                    ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                    """,
                    (
                        student_id, talk_date, t.get("method", "面谈"), topic,
                        t.get("content", ""), t.get("follow_up", ""),
                        t.get("risk_level", "normal") or "normal",
                        t.get("next_talk_date", ""), uid,
                        incoming_ts or datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
                    ),
                )
                stats["talks_added"] += 1
                affected_student_ids.add(student_id)
            else:
                local_ts = str(existing["updated_at"] or existing["created_at"] or "")
                if incoming_ts and incoming_ts > local_ts:
                    conn.execute(
                        """
                        UPDATE talks SET
                            talk_date=?, method=?, topic=?, content=?, follow_up=?,
                            risk_level=?, next_talk_date=?, updated_at=?
                        WHERE id=?
                        """,
                        (
                            talk_date, t.get("method", existing["method"]), topic,
                            t.get("content", existing["content"]),
                            t.get("follow_up", existing["follow_up"]),
                            t.get("risk_level", existing["risk_level"]),
                            t.get("next_talk_date", existing["next_talk_date"]),
                            incoming_ts, existing["id"],
                        ),
                    )
                    stats["talks_updated"] += 1
                    affected_student_ids.add(student_id)

        for sid in affected_student_ids:
            _sync_student_risk(conn, sid)

        # 3. 智能合并待办提醒
        for r in data.get("reminders") or []:
            title = str(r.get("title", "")).strip()
            remind_at = str(r.get("remind_at", "")).strip()
            if not title or not remind_at:
                continue
            uid = str(r.get("sync_uid") or "").strip() or uuid.uuid4().hex
            incoming_ts = str(r.get("updated_at") or r.get("created_at") or "")
            r_tomb = reminder_tombstones.get(uid)
            if r_tomb and (not incoming_ts or incoming_ts <= r_tomb):
                continue
            if r_tomb and incoming_ts > r_tomb:
                clear_tombstone(conn, "reminder", uid)
                reminder_tombstones.pop(uid, None)
            existing = conn.execute("SELECT * FROM reminders WHERE sync_uid = ?", (uid,)).fetchone()
            if not existing:
                existing = conn.execute(
                    "SELECT * FROM reminders WHERE title = ? AND remind_at = ?",
                    (title, remind_at),
                ).fetchone()

            if not existing:
                conn.execute(
                    """
                    INSERT INTO reminders (title, content, remind_at, repeat_type, priority, is_done, sync_uid, updated_at)
                    VALUES (?, ?, ?, ?, ?, ?, ?, ?)
                    """,
                    (
                        title, r.get("content", ""), remind_at,
                        r.get("repeat_type", "once"), r.get("priority", "normal"),
                        int(r.get("is_done", 0)), uid,
                        incoming_ts or datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
                    ),
                )
                stats["reminders_added"] += 1
            else:
                local_ts = str(existing["updated_at"] or existing["created_at"] or "")
                new_done = int(r.get("is_done", existing["is_done"]))
                if (incoming_ts and incoming_ts > local_ts) or (new_done == 1 and existing["is_done"] == 0):
                    conn.execute(
                        """
                        UPDATE reminders SET title=?, content=?, remind_at=?, repeat_type=?, priority=?, is_done=?, updated_at=?
                        WHERE id=?
                        """,
                        (
                            title, r.get("content", existing["content"]), remind_at,
                            r.get("repeat_type", existing["repeat_type"]),
                            r.get("priority", existing["priority"]),
                            new_done, incoming_ts or datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
                            existing["id"],
                        ),
                    )
                    stats["reminders_updated"] += 1

        # 4. 智能合并毕业就业数据
        for e in data.get("employment") or []:
            name = str(e.get("name", "")).strip()
            if not name:
                continue
            sno = str(e.get("student_no", "")).strip()
            uid = str(e.get("sync_uid") or "").strip() or uuid.uuid4().hex
            incoming_ts = str(e.get("updated_at") or "")
            e_tomb = employment_tombstones.get(uid)
            if e_tomb and (not incoming_ts or incoming_ts <= e_tomb):
                continue
            if e_tomb and incoming_ts > e_tomb:
                clear_tombstone(conn, "employment", uid)
                employment_tombstones.pop(uid, None)
            existing = conn.execute("SELECT * FROM employment WHERE sync_uid = ?", (uid,)).fetchone()
            if not existing and sno:
                existing = conn.execute("SELECT * FROM employment WHERE student_no = ?", (sno,)).fetchone()
            if not existing:
                conn.execute(
                    """
                    INSERT INTO employment (
                        student_no, name, class_name, major, status, employer,
                        industry, city, salary, contact, notes, sync_uid, updated_at
                    ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                    """,
                    (
                        sno, name, e.get("class_name", ""), e.get("major", ""),
                        e.get("status", "待就业"), e.get("employer", ""), e.get("industry", ""),
                        e.get("city", ""), float(e.get("salary") or 0), e.get("contact", ""),
                        e.get("notes", ""), uid, incoming_ts or datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
                    ),
                )
                stats["employment_added"] += 1
            else:
                local_ts = str(existing["updated_at"] or "")
                if incoming_ts and incoming_ts > local_ts:
                    conn.execute(
                        """
                        UPDATE employment SET
                            name=?, class_name=?, major=?, status=?, employer=?, industry=?,
                            city=?, salary=?, contact=?, notes=?, updated_at=?
                        WHERE id=?
                        """,
                        (
                            name, e.get("class_name", existing["class_name"]),
                            e.get("major", existing["major"]), e.get("status", existing["status"]),
                            e.get("employer", existing["employer"]), e.get("industry", existing["industry"]),
                            e.get("city", existing["city"]), float(e.get("salary") or existing["salary"] or 0),
                            e.get("contact", existing["contact"]), e.get("notes", existing["notes"]),
                            incoming_ts, existing["id"],
                        ),
                    )
                    stats["employment_updated"] += 1

        # 5. 补充合并常用链接
        for lk in data.get("links") or []:
            url = str(lk.get("url", "")).strip()
            title = str(lk.get("title", "")).strip()
            if not url or not title:
                continue
            exists = conn.execute("SELECT id FROM quick_links WHERE url = ?", (url,)).fetchone()
            if not exists:
                conn.execute(
                    "INSERT INTO quick_links (category, title, url, description, icon, sort_order) VALUES (?, ?, ?, ?, ?, ?)",
                    (lk.get("category", "常用工具"), title, url, lk.get("description", ""), lk.get("icon", "Link"), int(lk.get("sort_order", 100))),
                )
                stats["links_added"] += 1

    return {"ok": True, "stats": stats}


@router.get("/mobile-app/download")
def download_mobile_app():
    if not MOBILE_HTML_PATH.exists():
        raise HTTPException(status_code=404, detail="手机离线随身版文件尚未生成")
    with db_session() as conn:
        row = conn.execute("SELECT value FROM settings WHERE key = 'teacher_name'").fetchone()
    teacher = row["value"] if row and row["value"] else "韩老师"
    html_text = MOBILE_HTML_PATH.read_text(encoding="utf-8")
    filename = quote(f"{teacher}手机随身工作台.html")
    return Response(
        content=html_text.encode("utf-8"),
        media_type="text/html; charset=utf-8",
        headers={"Content-Disposition": f"attachment; filename*=UTF-8''{filename}"},
    )


@router.get("/android-apk/download")
def download_android_apk():
    if not ANDROID_APK_PATH.exists():
        raise HTTPException(status_code=404, detail="安卓安装包尚未生成")
    with db_session() as conn:
        row = conn.execute("SELECT value FROM settings WHERE key = 'teacher_name'").fetchone()
    teacher = row["value"] if row and row["value"] else "韩老师"
    apk_bytes = ANDROID_APK_PATH.read_bytes()
    filename = quote(f"{teacher}工作台_安卓版.apk")
    return Response(
        content=apk_bytes,
        media_type="application/vnd.android.package-archive",
        headers={"Content-Disposition": f"attachment; filename*=UTF-8''{filename}"},
    )
