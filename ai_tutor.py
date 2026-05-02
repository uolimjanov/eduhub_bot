import aiohttp
import json
from config import OPENAI_API_KEY, AI_MODEL, AI_MAX_TOKENS
import db

SYSTEM_PROMPT = """Siz EduHub ta'lim platformasining AI tutorisiz. Siz o'zbek, rus va ingliz tillarida javob berasiz.
Foydalanuvchi savollariga tushunarli va aniq javob bering. Misollar bilan tushuntiring.
Agar kod tekshirish so'ralsa - xatolarni toping, tuzatishni taklif qiling, eng yaxshi amaliyotlarni ko'rsating.
Har dohi rag'batlantiruvchi va ijobiy bo'ling."""

CODE_REVIEW_PROMPT = """Quyidagi kodni tekshiring va:
1. Xatolarni toping (agar bo'lsa)
2. Tuzatishni taklif qiling
3. Eng yaxshi amaliyotlarni ko'rsating
4. Kod sifatini baholang (1-10)
Javobni tushunarli va oddiy tilida yozing."""


async def ask_ai(user_id: int, question: str, lang: str = "uz") -> str:
    if not OPENAI_API_KEY:
        return "⚠️ AI tutor hozircha mavjud emas. Keyinroq urinib ko'ring."

    # Check daily limit
    limit = _get_user_limit(user_id)
    used = _get_daily_usage(user_id)
    if used >= limit:
        return f"⚠️ Kunlik savol limiti ({limit}) tugadi. Premium oling!"

    # Get conversation context
    context = _get_recent_context(user_id)

    lang_instruction = {
        "uz": "Javobni o'zbek tilida yozing.",
        "ru": "Ответьте на русском языке.",
        "en": "Answer in English."
    }.get(lang, "Javobni o'zbek tilida yozing.")

    messages = [
        {"role": "system", "content": SYSTEM_PROMPT + "\n" + lang_instruction},
    ]
    for ctx in context[-4:]:
        messages.append({"role": "user", "content": ctx["message"]})
        messages.append({"role": "assistant", "content": ctx["response"]})
    messages.append({"role": "user", "content": question})

    try:
        async with aiohttp.ClientSession() as session:
            async with session.post(
                "https://api.openai.com/v1/chat/completions",
                headers={
                    "Authorization": f"Bearer {OPENAI_API_KEY}",
                    "Content-Type": "application/json"
                },
                json={
                    "model": AI_MODEL,
                    "messages": messages,
                    "max_tokens": AI_MAX_TOKENS,
                    "temperature": 0.7
                }
            ) as resp:
                if resp.status == 200:
                    data = await resp.json()
                    answer = data["choices"][0]["message"]["content"]
                    tokens = data.get("usage", {}).get("total_tokens", 0)
                    _save_conversation(user_id, question, answer, tokens)
                    return answer
                else:
                    return "⚠️ AI bilan bog'lanishda xatolik. Keyinroq urinib ko'ring."
    except Exception as e:
        return f"⚠️ Xatolik: {str(e)[:100]}"


async def review_code(user_id: int, code: str, lang: str = "uz") -> str:
    if not OPENAI_API_KEY:
        return "⚠️ AI tutor hozircha mavjud emas."

    limit = _get_user_limit(user_id)
    used = _get_daily_usage(user_id)
    if used >= limit:
        return f"⚠️ Kunlik savol limiti ({limit}) tugadi."

    lang_instruction = {
        "uz": "Javobni o'zbek tilida yozing.",
        "ru": "Ответьте на русском языке.",
        "en": "Answer in English."
    }.get(lang, "Javobni o'zbek tilida yozing.")

    messages = [
        {"role": "system", "content": SYSTEM_PROMPT + "\n" + CODE_REVIEW_PROMPT + "\n" + lang_instruction},
        {"role": "user", "content": f"Quyidagi kodni tekshiring:\n\n```\n{code}\n```"}
    ]

    try:
        async with aiohttp.ClientSession() as session:
            async with session.post(
                "https://api.openai.com/v1/chat/completions",
                headers={
                    "Authorization": f"Bearer {OPENAI_API_KEY}",
                    "Content-Type": "application/json"
                },
                json={
                    "model": AI_MODEL,
                    "messages": messages,
                    "max_tokens": AI_MAX_TOKENS,
                    "temperature": 0.3
                }
            ) as resp:
                if resp.status == 200:
                    data = await resp.json()
                    answer = data["choices"][0]["message"]["content"]
                    tokens = data.get("usage", {}).get("total_tokens", 0)
                    _save_conversation(user_id, f"[Code Review]\n{code[:200]}", answer, tokens)
                    return answer
                else:
                    return "⚠️ AI bilan bog'lanishda xatolik."
    except Exception as e:
        return f"⚠️ Xatolik: {str(e)[:100]}"


def get_recommendations(user_id: int) -> list:
    c = db._get_conn()
    progress = c.execute(
        "SELECT l.course_id FROM progress p JOIN lessons l ON p.lesson_id=l.id WHERE p.user_id=? AND p.completed=1",
        (user_id,)).fetchall()
    completed_courses = set()
    for r in progress:
        course = c.execute("SELECT dir_id FROM courses WHERE id=?", (r[0],)).fetchone()
        if course:
            completed_courses.add(course[0])

    recommended = []
    for dir_id in completed_courses:
        courses = c.execute(
            "SELECT id, title, icon, level, description FROM courses WHERE dir_id=? AND id NOT IN (SELECT DISTINCT l.course_id FROM progress p JOIN lessons l ON p.lesson_id=l.id WHERE p.user_id=? AND p.completed=1) LIMIT 3",
            (dir_id, user_id)).fetchall()
        for cr in courses:
            recommended.append({"id": cr[0], "title": cr[1], "icon": cr[2], "level": cr[3], "description": cr[4]})

    if not recommended:
        courses = c.execute(
            "SELECT id, title, icon, level, description FROM courses ORDER BY RANDOM() LIMIT 5").fetchall()
        for cr in courses:
            recommended.append({"id": cr[0], "title": cr[1], "icon": cr[2], "level": cr[3], "description": cr[4]})

    c.close()
    return recommended[:5]


def _get_user_limit(user_id: int) -> int:
    from config import AI_TUTOR_FREE_LIMIT, AI_TUTOR_PREMIUM_LIMIT
    user = db.get_user(user_id)
    if not user:
        return AI_TUTOR_FREE_LIMIT
    plan = user.get("plan_type", "free")
    if plan == "pro":
        return AI_TUTOR_PREMIUM_LIMIT * 2
    elif plan == "premium":
        return AI_TUTOR_PREMIUM_LIMIT
    return AI_TUTOR_FREE_LIMIT


def _get_daily_usage(user_id: int) -> int:
    c = db._get_conn()
    today = __import__("datetime").date.today().isoformat()
    count = c.execute("SELECT COUNT(*) FROM ai_conversations WHERE user_id=? AND DATE(created_at)=?",
                      (user_id, today)).fetchone()[0]
    c.close()
    return count


def _get_recent_context(user_id: int, limit: int = 4) -> list:
    c = db._get_conn()
    rows = c.execute(
        "SELECT message, response FROM ai_conversations WHERE user_id=? ORDER BY created_at DESC LIMIT ?",
        (user_id, limit)).fetchall()
    c.close()
    return [{"message": r[0], "response": r[1]} for r in reversed(rows)]


def _save_conversation(user_id: int, message: str, response: str, tokens: int):
    c = db._get_conn()
    c.execute("INSERT INTO ai_conversations (user_id, message, response, tokens_used, created_at) VALUES (?,?,?,?,?)",
              (user_id, message, response, tokens, __import__("datetime").datetime.now().isoformat()))
    c.commit()
    c.close()
