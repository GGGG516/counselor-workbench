import json
import re
from datetime import date, datetime
from typing import Any, Dict, List

from fastapi import APIRouter, HTTPException, Query
from pydantic import BaseModel

from app.database import db_session
from app.services.ai_client import has_ai_key
from app.services.content_generator import generate_daily_quiz

router = APIRouter(prefix="/api/quiz", tags=["quiz"])


class GeneratePayload(BaseModel):
    quiz_date: str = ""
    force: bool = True


def _norm_fill(s: str) -> str:
    return re.sub(r"[\s,，、；;。.“”\"'（）()【】\[\]—\-]+", "", str(s or "").strip()).lower()


def _is_fill_match(user_raw: str, std_raw: str) -> bool:
    u = _norm_fill(user_raw)
    s = _norm_fill(std_raw)
    if not u or not s:
        return False
    if u == s:
        return True
    # 仅对 2 字及以上非纯数字标准答案允许带少量前后缀（如“校长办公”匹配“校长办公会议”），防止单字或数字误判
    if len(s) >= 2 and not s.isdigit() and s in u and len(u) <= len(s) + 4:
        return True
    return False


class SubmitPayload(BaseModel):
    quiz_date: str
    answers: Dict[str, Any]


class WrongQuestionPayload(BaseModel):
    quiz_date: str = ""
    q_type: str
    question: str
    options: List[str] = []
    answer: str = ""
    analysis: str = ""
    my_answer: str = ""
    note: str = ""


@router.get("")
def get_quiz(quiz_date: str = Query(default="")):
    target = quiz_date or date.today().strftime("%Y-%m-%d")
    with db_session() as conn:
        row = conn.execute(
            "SELECT * FROM daily_quizzes WHERE quiz_date = ?", (target,)
        ).fetchone()
        history = [
            {
                "quiz_date": r["quiz_date"],
                "title": r["title"],
                "source_mode": r["source_mode"],
                "score": r["score"],
                "submitted_at": r["submitted_at"],
            }
            for r in conn.execute(
                "SELECT quiz_date, title, source_mode, score, submitted_at FROM daily_quizzes ORDER BY quiz_date DESC LIMIT 30"
            ).fetchall()
        ]

    if not row:
        return {
            "quiz": None,
            "quiz_date": target,
            "history": history,
            "has_ai_key": has_ai_key(),
        }

    item = dict(row)
    item["payload"] = json.loads(item["payload_json"])
    item["user_answers"] = json.loads(item["user_answers_json"] or "{}")
    return {
        "quiz": item,
        "quiz_date": target,
        "history": history,
        "has_ai_key": has_ai_key(),
    }


@router.post("/generate")
def trigger_generate_quiz(payload: GeneratePayload):
    target = payload.quiz_date or date.today().strftime("%Y-%m-%d")
    return generate_daily_quiz(target, force=payload.force)


@router.post("/submit")
def submit_quiz(payload: SubmitPayload):
    with db_session() as conn:
        row = conn.execute(
            "SELECT * FROM daily_quizzes WHERE quiz_date = ?", (payload.quiz_date,)
        ).fetchone()
        if not row:
            raise HTTPException(status_code=404, detail="当日题库不存在")

        quiz_data = json.loads(row["payload_json"])
        single_list = quiz_data.get("single_choice", [])
        fill_list = quiz_data.get("fill_blank", [])

        single_ans = payload.answers.get("single_choice", {})
        fill_ans = payload.answers.get("fill_blank", {})

        correct = 0
        total_obj = len(single_list) + len(fill_list)

        for idx, q in enumerate(single_list):
            user_val = str(single_ans.get(str(idx), "")).strip().upper()[:1]
            std_val = str(q.get("answer", "")).strip().upper()[:1]
            if user_val and user_val == std_val:
                correct += 1

        for idx, q in enumerate(fill_list):
            user_val = str(fill_ans.get(str(idx), ""))
            std_val = str(q.get("answer", ""))
            if _is_fill_match(user_val, std_val):
                correct += 1

        score = round((correct / total_obj) * 100) if total_obj > 0 else 100
        now_str = datetime.now().strftime("%Y-%m-%d %H:%M")

        conn.execute(
            """
            UPDATE daily_quizzes
            SET user_answers_json = ?, score = ?, submitted_at = ?
            WHERE quiz_date = ?
            """,
            (json.dumps(payload.answers, ensure_ascii=False), score, now_str, payload.quiz_date),
        )

    return {
        "ok": True,
        "score": score,
        "correct": correct,
        "total_obj": total_obj,
        "submitted_at": now_str,
    }


@router.get("/wrong-book")
def list_wrong_questions():
    with db_session() as conn:
        rows = [
            dict(r)
            for r in conn.execute(
                "SELECT * FROM wrong_questions ORDER BY id DESC"
            ).fetchall()
        ]
    for r in rows:
        try:
            r["options"] = json.loads(r["options_json"] or "[]")
        except Exception:
            r["options"] = []
    return {"items": rows}


@router.post("/wrong-book")
def add_wrong_question(payload: WrongQuestionPayload):
    with db_session() as conn:
        exists = conn.execute(
            "SELECT id FROM wrong_questions WHERE question = ?", (payload.question,)
        ).fetchone()
        if exists:
            return {"ok": True, "id": exists["id"], "duplicated": True}
        cur = conn.execute(
            """
            INSERT INTO wrong_questions (quiz_date, q_type, question, options_json, answer, analysis, my_answer, note)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                payload.quiz_date,
                payload.q_type,
                payload.question,
                json.dumps(payload.options, ensure_ascii=False),
                payload.answer,
                payload.analysis,
                payload.my_answer,
                payload.note,
            ),
        )
        new_id = cur.lastrowid
    return {"ok": True, "id": new_id}


@router.delete("/wrong-book/{item_id}")
def remove_wrong_question(item_id: int):
    with db_session() as conn:
        conn.execute("DELETE FROM wrong_questions WHERE id = ?", (item_id,))
    return {"ok": True}
