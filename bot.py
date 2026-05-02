import asyncio
import json
from datetime import datetime, timedelta
from aiogram import Bot, Dispatcher, types, F
from aiogram.client.bot import DefaultBotProperties
from aiogram.enums import ParseMode
from aiogram.filters import Command
from aiogram.types import InlineKeyboardMarkup as KB, InlineKeyboardButton as Btn, WebAppInfo, ReplyKeyboardMarkup as RKB, KeyboardButton as KBtn
from aiogram.fsm.context import FSMContext
from aiogram.fsm.state import State, StatesGroup
from config import BOT_TOKEN, ADMIN_ID, PREMIUM_PRICE, PRO_PRICE, FREE_DAILY_LESSON_LIMIT
import db
import gamification
import payment
from i18n import t, get_user_lang
from ai_tutor import ask_ai, review_code, get_recommendations

bot = Bot(token=BOT_TOKEN, default=DefaultBotProperties(parse_mode=ParseMode.MARKDOWN))
dp = Dispatcher()

def _err(e): return "not modified" in str(e).lower() or "query" in str(e).lower()

def _edit(msg, text, kb=None):
    try: return msg.edit_text(text, reply_markup=kb)
    except Exception as e:
        if _err(e): return msg.answer(text+" ", reply_markup=kb)
        return msg.answer(text, reply_markup=kb)

def _ans(cb, text=None, alert=False):
    try: return cb.answer(text, show_alert=alert)
    except: pass

def _lang(user_id):
    return get_user_lang(user_id)

class Reg(StatesGroup):
    name = State(); phone = State()
class Broadcast(StatesGroup):
    msg = State()
class Reminder(StatesGroup):
    lid = State()
class AIChat(StatesGroup):
    question = State()
class CodeReview(StatesGroup):
    code = State()
class NoteState(StatesGroup):
    content = State()
class ReviewState(StatesGroup):
    rating = State(); comment = State()
class DonateState(StatesGroup):
    amount = State()

@dp.message(Command("start"))
async def start(m: types.Message, s: FSMContext):
    await s.clear()
    if db.get_user(m.from_user.id):
        await main_menu(m)
    else:
        lang = _lang(m.from_user.id)
        await m.answer(t("welcome", lang), reply_markup=RKB(keyboard=[[KBtn(text=t("register_btn", lang))]], resize_keyboard=True))

@dp.message(F.text.in_({"📝 Ro'yxatdan o'tish", "📝 Регистрация", "📝 Register"}))
async def reg1(m: types.Message, s: FSMContext):
    lang = _lang(m.from_user.id)
    await m.answer(t("enter_name", lang))
    await s.set_state(Reg.name)

@dp.message(Reg.name)
async def reg2(m: types.Message, s: FSMContext):
    await s.update_data(name=m.text)
    lang = _lang(m.from_user.id)
    await m.answer(t("enter_phone", lang), reply_markup=RKB(keyboard=[[KBtn(text=t("send_phone", lang), request_contact=True)]], resize_keyboard=True))
    await s.set_state(Reg.phone)

@dp.message(Reg.phone)
async def reg3(m: types.Message, s: FSMContext):
    d = await s.get_data()
    phone = m.contact.phone_number if m.contact else m.text
    db.add_user(m.from_user.id, m.from_user.username or "", d.get("name",""), phone)
    await s.clear()
    lang = _lang(m.from_user.id)
    await m.answer(t("reg_done", lang), reply_markup=types.ReplyKeyboardRemove())
    await main_menu(m)

async def main_menu(m):
    uid = m.from_user.id
    lang = _lang(uid)
    xp = gamification.get_user_xp(uid)
    kb = KB(inline_keyboard=[
        [Btn(text=t("all_categories", lang), callback_data="cats")],
        [Btn(text=t("search", lang), callback_data="search"), Btn(text=t("progress", lang), callback_data="progress")],
        [Btn(text=t("ai_tutor", lang), callback_data="ai"), Btn(text=t("leaderboard", lang), callback_data="top")],
        [Btn(text=t("certificates", lang), callback_data="certs"), Btn(text=t("bookmarks", lang), callback_data="bookmarks")],
        [Btn(text=t("my_profile", lang), callback_data="profile"), Btn(text=t("subscribe", lang), callback_data="sub")],
        [Btn(text=t("settings", lang), callback_data="settings")],
    ])
    if uid == ADMIN_ID:
        kb.inline_keyboard.append([Btn(text="🛠 Admin", callback_data="admin")])
    streak_txt = f" 🔥{xp['streak']}d" if xp["streak"] > 0 else ""
    await m.answer(t("main_menu", lang) + f" | ⭐{xp['xp']} XP{streak_txt}", reply_markup=kb)

@dp.callback_query(F.data == "cats")
async def cats(cb: types.CallbackQuery):
    lang = _lang(cb.from_user.id)
    items = db.get_categories()
    kb = KB(inline_keyboard=[])
    for i in range(0, len(items), 2):
        row = [Btn(text=f"{items[i]['icon']} {items[i]['name']}", callback_data=f"dir_{items[i]['id']}")]
        if i+1 < len(items): row.append(Btn(text=f"{items[i+1]['icon']} {items[i+1]['name']}", callback_data=f"dir_{items[i+1]['id']}"))
        kb.inline_keyboard.append(row)
    kb.inline_keyboard.append([Btn(text=t("back", lang), callback_data="back")])
    await _edit(cb.message, t("select_category", lang), kb)
    _ans(cb)

@dp.callback_query(F.data.startswith("dir_"))
async def dirs(cb: types.CallbackQuery):
    lang = _lang(cb.from_user.id)
    cid = int(cb.data.split("_")[1])
    cat = next((c for c in db.get_categories() if c["id"]==cid), None)
    if not cat: return
    dirs = db.get_directions(cid)
    kb = KB(inline_keyboard=[])
    for i in range(0, len(dirs), 2):
        row = [Btn(text=f"{dirs[i]['icon']} {dirs[i]['name']}", callback_data=f"crs_{dirs[i]['id']}")]
        if i+1 < len(dirs): row.append(Btn(text=f"{dirs[i+1]['icon']} {dirs[i+1]['name']}", callback_data=f"crs_{dirs[i+1]['id']}"))
        kb.inline_keyboard.append(row)
    kb.inline_keyboard.append([Btn(text=t("back", lang), callback_data="cats")])
    await _edit(cb.message, f"{cat['icon']} *{cat['name']}*\n\n{t('select_direction', lang)}", kb)
    _ans(cb)

@dp.callback_query(F.data.startswith("crs_"))
async def crs(cb: types.CallbackQuery):
    lang = _lang(cb.from_user.id)
    did = int(cb.data.split("_")[1])
    courses = db.get_courses_by_dir(did)
    if not courses:
        _ans(cb, t("no_courses", lang), alert=True); return
    kb = KB(inline_keyboard=[])
    for c in courses:
        kb.inline_keyboard.append([Btn(text=f"{c['icon']} {c['title']} ({c['lessons_count']})", callback_data=f"les_{c['id']}")])
    kb.inline_keyboard.append([Btn(text=t("back", lang), callback_data="back")])
    await _edit(cb.message, t("select_course", lang), kb)
    _ans(cb)

@dp.callback_query(F.data.startswith("les_"))
async def lessons(cb: types.CallbackQuery):
    lang = _lang(cb.from_user.id)
    cid = int(cb.data.split("_")[1])
    lessons = db.get_lessons(cid)
    pct = db.course_progress(cb.from_user.id, cid)
    done_ids = {p["lesson_id"] for p in db.get_progress(cb.from_user.id) if p["completed"]}
    kb = KB(inline_keyboard=[])
    for l in lessons:
        icon = "✅" if l["id"] in done_ids else "📖"
        kb.inline_keyboard.append([Btn(text=f"{icon} {l['title']}", callback_data=f"dls_{l['id']}")])
    kb.inline_keyboard.append([Btn(text=t("back", lang), callback_data="back")])
    await _edit(cb.message, f"📈 {pct}%\n\n{t('select_lesson', lang)}", kb)
    _ans(cb)

def _find_lesson(lid):
    c = db._get_conn()
    r = c.execute("SELECT id, title, content, video_url, quiz_data, course_id FROM lessons WHERE id=?", (lid,)).fetchone()
    c.close()
    if not r: return None
    return {"id":r[0],"title":r[1],"content":r[2],"video_url":r[3],"quiz_data":r[4],"course_id":r[5]}

@dp.callback_query(F.data.startswith("dls_"))
async def lesson(cb: types.CallbackQuery):
    lang = _lang(cb.from_user.id)
    lid = int(cb.data.split("_")[1])
    lesson = _find_lesson(lid)
    if not lesson:
        _ans(cb, "Not found", alert=True); return
    txt = f"📖 *{lesson['title']}*\n\n{lesson['content']}"
    if lesson.get("video_url"): txt += f"\n\n🎬 [Video]({lesson['video_url']})"
    kb = KB(inline_keyboard=[
        [Btn(text=t("lesson_complete", lang), callback_data=f"done_{lid}"),
         Btn(text=t("lesson_save", lang), callback_data=f"bm_{lid}")],
        [Btn(text=t("lesson_quiz", lang), callback_data=f"quiz_{lid}"),
         Btn(text=t("lesson_ai_help", lang), callback_data=f"aihelp_{lid}")],
        [Btn(text=t("lesson_remind", lang), callback_data=f"rem_{lid}"),
         Btn(text="📝 Note", callback_data=f"note_{lid}")],
        [Btn(text=t("back", lang), callback_data="back")],
    ])
    try: await cb.message.edit_text(txt, reply_markup=kb)
    except: await cb.message.answer(txt, reply_markup=kb)
    _ans(cb)

@dp.callback_query(F.data.startswith("done_"))
async def done(cb: types.CallbackQuery):
    lang = _lang(cb.from_user.id)
    lid = int(cb.data.split("_")[1])
    can_access, limit = payment.can_access_lesson(cb.from_user.id)
    if not can_access:
        _ans(cb, t("daily_limit_reached", lang, limit=limit), alert=True); return
    existing = db.get_progress(cb.from_user.id)
    if any(p["lesson_id"]==lid and p["completed"] for p in existing):
        _ans(cb, t("already_completed", lang), alert=True); return
    db.mark_complete(cb.from_user.id, lid)
    result = gamification.on_lesson_complete(cb.from_user.id)
    lesson = _find_lesson(lid)
    db.log_study(cb.from_user.id, lesson["course_id"] if lesson else 0, minutes=5, lessons=1)
    cert_txt = ""
    if lesson:
        pct = db.course_progress(cb.from_user.id, lesson["course_id"])
        if pct >= 100:
            code = db.add_certificate(cb.from_user.id, lesson["course_id"])
            cert_txt = f"\n🏆 {t('cert_generated', lang)} `{code}`"
    txt = t("completed_alert", lang) + "\n"
    txt += t("xp_earned", lang, xp=result["xp_earned"]) + "\n"
    txt += t("coins_earned", lang, coins=2) + "\n"
    if result["streak"] > 1:
        txt += t("streak_maintained", lang, days=result["streak"]) + "\n"
    if result["leveled_up"]:
        txt += t("level_up", lang, level=result["level"]) + "\n"
    for badge in result["new_badges"]:
        txt += t("new_badge", lang, name=f"{badge['icon']} {badge['name']}") + "\n"
        db.add_notification(cb.from_user.id, "achievement", "New Badge!", f"{badge['icon']} {badge['name']}")
    txt += cert_txt
    _ans(cb, txt, alert=True)
    await _edit(cb.message, txt)

@dp.callback_query(F.data.startswith("bm_"))
async def bookmark(cb: types.CallbackQuery):
    lang = _lang(cb.from_user.id)
    lid = int(cb.data.split("_")[1])
    c = db._get_conn()
    c.execute("INSERT OR IGNORE INTO bookmarks (user_id, lesson_id, created_at) VALUES (?,?,?)",
              (cb.from_user.id, lid, datetime.now().isoformat()))
    c.commit(); c.close()
    _ans(cb, t("saved_alert", lang), alert=True)

# ─── QUIZ ─────────────────────────────────────────────────
@dp.callback_query(F.data.startswith("quiz_"))
async def quiz_handler(cb: types.CallbackQuery):
    lang = _lang(cb.from_user.id)
    lid = int(cb.data.split("_")[1])
    lesson = _find_lesson(lid)
    if not lesson or not lesson.get("quiz_data"):
        _ans(cb, "Quiz yo'q", alert=True); return
    try: quizzes = json.loads(lesson["quiz_data"])
    except: _ans(cb, "Quiz error", alert=True); return
    if not quizzes: _ans(cb, "Quiz yo'q", alert=True); return
    q = quizzes[0]
    kb = KB(inline_keyboard=[])
    for i, opt in enumerate(q.get("o", [])):
        kb.inline_keyboard.append([Btn(text=opt, callback_data=f"qa_{lid}_{i}_{q.get('a',0)}")])
    kb.inline_keyboard.append([Btn(text=t("back", lang), callback_data=f"dls_{lid}")])
    await _edit(cb.message, f"❓ {q.get('q','')}", kb)
    _ans(cb)

@dp.callback_query(F.data.startswith("qa_"))
async def quiz_answer(cb: types.CallbackQuery):
    lang = _lang(cb.from_user.id)
    parts = cb.data.split("_")
    lid, chosen, correct = int(parts[1]), int(parts[2]), int(parts[3])
    if chosen == correct:
        result = gamification.on_quiz_complete(cb.from_user.id, 1, 1)
        _ans(cb, t("quiz_correct", lang) + " " + t("xp_earned", lang, xp=result["xp_earned"]), alert=True)
    else:
        result = gamification.on_quiz_complete(cb.from_user.id, 0, 1)
        _ans(cb, t("quiz_wrong", lang), alert=True)

# ─── REMINDER ─────────────────────────────────────────────
@dp.callback_query(F.data.startswith("rem_"))
async def remind(cb: types.CallbackQuery, s: FSMContext):
    lang = _lang(cb.from_user.id)
    lid = int(cb.data.split("_")[1])
    await s.update_data(lesson_id=lid)
    kb = KB(inline_keyboard=[
        [Btn(text=t("rem_1h", lang), callback_data="rt_1h"), Btn(text=t("rem_6h", lang), callback_data="rt_6h")],
        [Btn(text=t("rem_1d", lang), callback_data="rt_1d"), Btn(text=t("rem_3d", lang), callback_data="rt_3d")],
        [Btn(text=t("back", lang), callback_data="back")],
    ])
    await _edit(cb.message, t("reminder_when", lang), kb)
    _ans(cb)

@dp.callback_query(F.data.startswith("rt_"))
async def rt(cb: types.CallbackQuery, s: FSMContext):
    lang = _lang(cb.from_user.id)
    d = await s.get_data()
    lid = d.get("lesson_id")
    if not lid: return
    delta = {"1h":1,"6h":6,"1d":24,"3d":72}
    k = cb.data.split("_")[1]
    db.add_schedule(cb.from_user.id, lid, (datetime.now()+timedelta(hours=delta.get(k,1))).isoformat())
    _ans(cb, t("reminder_set", lang), alert=True)
    await _edit(cb.message, t("reminder_set", lang))

# ─── AI TUTOR ─────────────────────────────────────────────
@dp.callback_query(F.data == "ai")
async def ai_menu(cb: types.CallbackQuery):
    lang = _lang(cb.from_user.id)
    kb = KB(inline_keyboard=[
        [Btn(text=t("ai_ask", lang), callback_data="aiask"),
         Btn(text=t("ai_code_review", lang), callback_data="aicode")],
        [Btn(text=t("ai_recommend", lang), callback_data="airec")],
        [Btn(text=t("back", lang), callback_data="back")],
    ])
    await _edit(cb.message, t("ai_welcome", lang), kb)
    _ans(cb)

@dp.callback_query(F.data == "aiask")
async def ai_ask_start(cb: types.CallbackQuery, s: FSMContext):
    lang = _lang(cb.from_user.id)
    can, limit = payment.can_use_ai(cb.from_user.id)
    if not can:
        _ans(cb, t("ai_limit_reached", lang, limit=limit), alert=True); return
    await _edit(cb.message, "💬 Savolingizni yozing:")
    await s.set_state(AIChat.question)
    _ans(cb)

@dp.message(AIChat.question)
async def ai_ask_do(m: types.Message, s: FSMContext):
    lang = _lang(m.from_user.id)
    can, limit = payment.can_use_ai(m.from_user.id)
    if not can:
        await m.answer(t("ai_limit_reached", lang, limit=limit))
        await s.clear(); return
    await m.answer("🤖 " + t("ai_thinking", lang))
    answer = await ask_ai(m.from_user.id, m.text, lang)
    kb = KB(inline_keyboard=[[Btn(text="💬 Yana savol", callback_data="aiask"), Btn(text=t("back", lang), callback_data="back")]])
    await m.answer(f"🤖 {answer}", reply_markup=kb)
    await s.clear()

@dp.callback_query(F.data == "aicode")
async def ai_code_start(cb: types.CallbackQuery, s: FSMContext):
    lang = _lang(cb.from_user.id)
    can, limit = payment.can_use_ai(cb.from_user.id)
    if not can:
        _ans(cb, t("ai_limit_reached", lang, limit=limit), alert=True); return
    await _edit(cb.message, t("ai_enter_code", lang))
    await s.set_state(CodeReview.code)
    _ans(cb)

@dp.message(CodeReview.code)
async def ai_code_do(m: types.Message, s: FSMContext):
    lang = _lang(m.from_user.id)
    await m.answer("🤖 " + t("ai_thinking", lang))
    answer = await review_code(m.from_user.id, m.text, lang)
    kb = KB(inline_keyboard=[[Btn(text="📝 Yana kod", callback_data="aicode"), Btn(text=t("back", lang), callback_data="back")]])
    await m.answer(f"🤖 {answer}", reply_markup=kb)
    await s.clear()

@dp.callback_query(F.data == "airec")
async def ai_rec(cb: types.CallbackQuery):
    lang = _lang(cb.from_user.id)
    recs = get_recommendations(cb.from_user.id)
    if not recs:
        _ans(cb, "No recommendations yet", alert=True); return
    txt = t("ai_recommendations", lang) + "\n\n"
    for r in recs:
        txt += f"{r['icon']} {r['title']} ({r['level']})\n"
    kb = KB(inline_keyboard=[])
    for r in recs[:5]:
        kb.inline_keyboard.append([Btn(text=f"{r['icon']} {r['title']}", callback_data=f"les_{r['id']}")])
    kb.inline_keyboard.append([Btn(text=t("back", lang), callback_data="back")])
    await _edit(cb.message, txt, kb)
    _ans(cb)

@dp.callback_query(F.data.startswith("aihelp_"))
async def ai_help_lesson(cb: types.CallbackQuery, s: FSMContext):
    lang = _lang(cb.from_user.id)
    lid = int(cb.data.split("_")[1])
    lesson = _find_lesson(lid)
    if not lesson: return
    can, limit = payment.can_use_ai(cb.from_user.id)
    if not can:
        _ans(cb, t("ai_limit_reached", lang, limit=limit), alert=True); return
    await _edit(cb.message, "🤖 " + t("ai_thinking", lang))
    answer = await ask_ai(cb.from_user.id, f"Bu dars haqida tushuntiring: {lesson['title']}. {lesson['content']}", lang)
    kb = KB(inline_keyboard=[[Btn(text="💬 Yana", callback_data="aiask"), Btn(text=t("back", lang), callback_data=f"dls_{lid}")]])
    await _edit(cb.message, f"🤖 {answer}", kb)

# ─── PROFILE & GAMIFICATION ──────────────────────────────
@dp.callback_query(F.data == "profile")
async def profile(cb: types.CallbackQuery):
    lang = _lang(cb.from_user.id)
    xp = gamification.get_user_xp(cb.from_user.id)
    badges = gamification.get_user_badges(cb.from_user.id)
    user = db.get_user(cb.from_user.id)
    plan = user.get("plan_type", "free") if user else "free"
    _, level, level_key = gamification.get_level(xp["xp"])
    level_name = t(level_key, lang)
    txt = t("profile_title", lang)
    txt += t("profile_xp", lang, xp=xp["xp"])
    txt += t("profile_level", lang, level=level, name=level_name)
    txt += t("profile_coins", lang, coins=xp["coins"])
    txt += t("profile_streak", lang, days=xp["streak"])
    txt += t("profile_badges", lang, count=len(badges))
    txt += t("profile_plan", lang, plan=plan.upper())
    if badges:
        txt += "\n🏅 " + " ".join(b["icon"] for b in badges[:10])
    kb = KB(inline_keyboard=[
        [Btn(text="🏆 Leaderboard", callback_data="top"), Btn(text="🏅 Badges", callback_data="badges")],
        [Btn(text=t("back", lang), callback_data="back")],
    ])
    await _edit(cb.message, txt, kb)
    _ans(cb)

@dp.callback_query(F.data == "badges")
async def badges_view(cb: types.CallbackQuery):
    lang = _lang(cb.from_user.id)
    badges = gamification.get_user_badges(cb.from_user.id)
    if not badges:
        txt = "🏅 Hali badge yo'q. Darslarni tugating!"
    else:
        txt = "🏅 *Badges:*\n\n"
        for b in badges:
            rarity_icon = {"common":"⚪","rare":"🔵","epic":"🟣","legendary":"🟡"}.get(b["rarity"],"⚪")
            txt += f"{b['icon']} {b['name']} {rarity_icon}\n"
    kb = KB(inline_keyboard=[[Btn(text=t("back", lang), callback_data="profile")]])
    await _edit(cb.message, txt, kb)
    _ans(cb)

@dp.callback_query(F.data == "top")
async def top_menu(cb: types.CallbackQuery):
    lang = _lang(cb.from_user.id)
    lb = gamification.get_leaderboard("all_time", limit=10)
    txt = t("leaderboard_title", lang) + " 🌍\n\n"
    for u in lb:
        medal = {1:"🥇",2:"🥈",3:"🥉"}.get(u["rank"], f"{u['rank']}.")
        txt += f"{medal} {u['name']} — {u['xp']} XP (Lv{u['level']})\n"
    kb = KB(inline_keyboard=[
        [Btn(text=t("leaderboard_weekly", lang), callback_data="top_w"),
         Btn(text=t("leaderboard_monthly", lang), callback_data="top_m")],
        [Btn(text=t("back", lang), callback_data="back")],
    ])
    await _edit(cb.message, txt, kb)
    _ans(cb)

@dp.callback_query(F.data.in_({"top_w", "top_m"}))
async def top_period(cb: types.CallbackQuery):
    lang = _lang(cb.from_user.id)
    period = "weekly" if cb.data == "top_w" else "monthly"
    lb = gamification.get_leaderboard(period, limit=10)
    period_name = t("leaderboard_weekly", lang) if period=="weekly" else t("leaderboard_monthly", lang)
    txt = t("leaderboard_title", lang) + f" {period_name}\n\n"
    for u in lb:
        medal = {1:"🥇",2:"🥈",3:"🥉"}.get(u["rank"], f"{u['rank']}.")
        txt += f"{medal} {u['name']} — {u['xp']} XP\n"
    kb = KB(inline_keyboard=[[Btn(text=t("back", lang), callback_data="top")]])
    await _edit(cb.message, txt, kb)
    _ans(cb)

# ─── PROGRESS ─────────────────────────────────────────────
@dp.callback_query(F.data == "progress")
async def progress(cb: types.CallbackQuery):
    lang = _lang(cb.from_user.id)
    items = db.get_all_course_progress(cb.from_user.id)
    active = [c for c in items if c["progress"] > 0][:10]
    if not active:
        txt = t("progress_title", lang) + "\n" + t("no_progress", lang)
    else:
        txt = t("progress_title", lang) + "\n"
        for c in active:
            bar = "█"*(c["progress"]//10) + "░"*(10-c["progress"]//10)
            txt += f"\n{c['icon']} {c['title']}: `{bar}` {c['progress']}%"
    kb = KB(inline_keyboard=[[Btn(text=t("back", lang), callback_data="back")]])
    await _edit(cb.message, txt, kb)
    _ans(cb)

# ─── CERTIFICATES ─────────────────────────────────────────
@dp.callback_query(F.data == "certs")
async def certs(cb: types.CallbackQuery):
    lang = _lang(cb.from_user.id)
    items = db.get_certificates(cb.from_user.id)
    if not items:
        txt = t("certs_title", lang) + "\n" + t("no_certs", lang)
    else:
        txt = t("certs_title", lang) + "\n"
        for c in items:
            txt += f"\n📜 {c['course_title']}\n   `{c['code']}` — {c['issued_at'][:10]}"
    kb = KB(inline_keyboard=[[Btn(text=t("back", lang), callback_data="back")]])
    await _edit(cb.message, txt, kb)
    _ans(cb)

# ─── BOOKMARKS ────────────────────────────────────────────
@dp.callback_query(F.data == "bookmarks")
async def bookmarks(cb: types.CallbackQuery):
    lang = _lang(cb.from_user.id)
    c = db._get_conn()
    rows = c.execute("SELECT l.id, l.title FROM bookmarks b JOIN lessons l ON b.lesson_id=l.id WHERE b.user_id=?", (cb.from_user.id,)).fetchall()
    c.close()
    if not rows:
        txt = t("bookmarks_title", lang) + "\n" + t("no_bookmarks", lang)
    else:
        txt = t("bookmarks_title", lang) + "\n"
        for r in rows[:10]:
            txt += f"\n📖 {r[1]}"
    kb = KB(inline_keyboard=[[Btn(text=t("back", lang), callback_data="back")]])
    await _edit(cb.message, txt, kb)
    _ans(cb)

# ─── SEARCH ───────────────────────────────────────────────
class SearchState(StatesGroup):
    query = State()

@dp.callback_query(F.data == "search")
async def search_start(cb: types.CallbackQuery, s: FSMContext):
    lang = _lang(cb.from_user.id)
    await _edit(cb.message, t("search_prompt", lang))
    await s.set_state(SearchState.query)
    _ans(cb)

@dp.message(SearchState.query)
async def search_do(m: types.Message, s: FSMContext):
    lang = _lang(m.from_user.id)
    q = m.text.strip()
    results = db.search_courses(q)
    if not results:
        txt = t("search_no_results", lang, query=q)
    else:
        txt = t("search_results", lang, query=q, count=len(results)) + "\n"
        for r in results[:10]:
            txt += f"\n{r['icon']} {r['title']}"
    kb = KB(inline_keyboard=[])
    for r in results[:9]:
        kb.inline_keyboard.append([Btn(text=f"{r['icon']} {r['title']}", callback_data=f"les_{r['id']}")])
    kb.inline_keyboard.append([Btn(text=t("back", lang), callback_data="back")])
    await m.answer(txt, reply_markup=kb)
    await s.clear()

# ─── MONETIZATION / SUBSCRIBE ─────────────────────────────
@dp.callback_query(F.data == "sub")
async def sub_menu(cb: types.CallbackQuery):
    lang = _lang(cb.from_user.id)
    txt = t("subscribe_title", lang, limit=FREE_DAILY_LESSON_LIMIT, price=PREMIUM_PRICE, pro_price=PRO_PRICE)
    kb = KB(inline_keyboard=[
        [Btn(text=t("premium_plan", lang), callback_data="pay_premium"),
         Btn(text=t("pro_plan", lang), callback_data="pay_pro")],
        [Btn(text=t("donate_btn", lang), callback_data="donate")],
        [Btn(text=t("back", lang), callback_data="back")],
    ])
    await _edit(cb.message, txt, kb)
    _ans(cb)

@dp.callback_query(F.data.in_({"pay_premium", "pay_pro"}))
async def pay_select(cb: types.CallbackQuery):
    lang = _lang(cb.from_user.id)
    plan = "premium" if cb.data == "pay_premium" else "pro"
    kb = KB(inline_keyboard=[
        [Btn(text="💳 Click", callback_data=f"paynow_{plan}_click"),
         Btn(text="💳 Payme", callback_data=f"paynow_{plan}_payme")],
        [Btn(text="🪙 Crypto", callback_data=f"paynow_{plan}_crypto")],
        [Btn(text=t("back", lang), callback_data="sub")],
    ])
    await _edit(cb.message, t("payment_select", lang), kb)
    _ans(cb)

@dp.callback_query(F.data.startswith("paynow_"))
async def pay_now(cb: types.CallbackQuery):
    lang = _lang(cb.from_user.id)
    parts = cb.data.split("_")
    plan, provider = parts[1], parts[2]
    price = PREMIUM_PRICE if plan == "premium" else PRO_PRICE
    sub = payment.create_subscription(cb.from_user.id, plan, provider)
    pay = payment.create_payment(cb.from_user.id, price, provider, sub.get("subscription_id"))
    payment.confirm_payment(pay["payment_id"])
    _ans(cb, t("payment_success", lang), alert=True)
    await _edit(cb.message, t("payment_success", lang) + f"\n\n⭐ Plan: {plan.upper()}")
    db.add_notification(cb.from_user.id, "system", "Subscription", f"You upgraded to {plan}!")

# ─── DONATE ────────────────────────────────────────────────
@dp.callback_query(F.data == "donate")
async def donate_menu(cb: types.CallbackQuery):
    lang = _lang(cb.from_user.id)
    kb = KB(inline_keyboard=[
        [Btn(text="1,000 UZS", callback_data="don_1000"), Btn(text="5,000 UZS", callback_data="don_5000")],
        [Btn(text="10,000 UZS", callback_data="don_10000"), Btn(text=t("donate_custom", lang), callback_data="don_custom")],
        [Btn(text=t("back", lang), callback_data="sub")],
    ])
    await _edit(cb.message, t("donate_title", lang), kb)
    _ans(cb)

@dp.callback_query(F.data.startswith("don_"))
async def donate_amount(cb: types.CallbackQuery, s: FSMContext):
    lang = _lang(cb.from_user.id)
    val = cb.data.split("_")[1]
    if val == "custom":
        await _edit(cb.message, t("enter_donate_amount", lang))
        await s.set_state(DonateState.amount)
        _ans(cb); return
    amount = int(val)
    payment.add_donation(cb.from_user.id, amount)
    _ans(cb, t("donate_thanks", lang), alert=True)
    await _edit(cb.message, t("donate_thanks", lang))

@dp.message(DonateState.amount)
async def donate_custom(m: types.Message, s: FSMContext):
    lang = _lang(m.from_user.id)
    try:
        amount = int(m.text.strip())
        if amount < 100: raise ValueError
    except ValueError:
        await m.answer("❌ Noto'g'ri summa"); return
    payment.add_donation(m.from_user.id, amount)
    await m.answer(t("donate_thanks", lang))
    await s.clear()

# ─── NOTES (Social Learning) ──────────────────────────────
@dp.callback_query(F.data.startswith("note_"))
async def note_start(cb: types.CallbackQuery, s: FSMContext):
    lang = _lang(cb.from_user.id)
    lid = int(cb.data.split("_")[1])
    await s.update_data(lesson_id=lid)
    await _edit(cb.message, t("enter_note", lang))
    await s.set_state(NoteState.content)
    _ans(cb)

@dp.message(NoteState.content)
async def note_save(m: types.Message, s: FSMContext):
    lang = _lang(m.from_user.id)
    d = await s.get_data()
    lid = d.get("lesson_id", 0)
    db.add_note(m.from_user.id, lid, m.text, is_public=1)
    await m.answer(t("note_saved", lang))
    await s.clear()

# ─── SETTINGS ─────────────────────────────────────────────
@dp.callback_query(F.data == "settings")
async def settings_menu(cb: types.CallbackQuery):
    lang = _lang(cb.from_user.id)
    user = db.get_user(cb.from_user.id)
    cur_lang = user.get("language", "uz") if user else "uz"
    kb = KB(inline_keyboard=[
        [Btn(text=f"🌍 {cur_lang.upper()}", callback_data="setlang")],
        [Btn(text="🔔 Notifications", callback_data="notif")],
        [Btn(text=t("back", lang), callback_data="back")],
    ])
    await _edit(cb.message, t("settings_title", lang), kb)
    _ans(cb)

@dp.callback_query(F.data == "setlang")
async def set_lang(cb: types.CallbackQuery):
    lang = _lang(cb.from_user.id)
    kb = KB(inline_keyboard=[
        [Btn(text="🇺🇿 O'zbek", callback_data="lang_uz"), Btn(text="🇷🇺 Русский", callback_data="lang_ru")],
        [Btn(text="🇬🇧 English", callback_data="lang_en")],
        [Btn(text=t("back", lang), callback_data="settings")],
    ])
    await _edit(cb.message, "🌍 Tilni tanlang / Select language:", kb)
    _ans(cb)

@dp.callback_query(F.data.startswith("lang_"))
async def lang_set(cb: types.CallbackQuery):
    lang = cb.data.split("_")[1]
    db.update_user_language(cb.from_user.id, lang)
    _ans(cb, t("lang_changed", lang), alert=True)
    await main_menu(cb.message)

@dp.callback_query(F.data == "notif")
async def notif_view(cb: types.CallbackQuery):
    lang = _lang(cb.from_user.id)
    notifs = db.get_unread_notifications(cb.from_user.id)
    if not notifs:
        txt = "🔔 No new notifications"
    else:
        txt = "🔔 *Notifications:*\n\n"
        for n in notifs:
            txt += f"**{n['title']}**\n{n['message']}\n\n"
        db.mark_notifications_read(cb.from_user.id)
    kb = KB(inline_keyboard=[[Btn(text=t("back", lang), callback_data="settings")]])
    await _edit(cb.message, txt, kb)
    _ans(cb)

# ─── ADMIN ────────────────────────────────────────────────
@dp.callback_query(F.data == "admin")
async def admin(cb: types.CallbackQuery):
    if cb.from_user.id != ADMIN_ID: _ans(cb, "⛔", alert=True); return
    lang = _lang(cb.from_user.id)
    stats = db.get_analytics_summary()
    rev = payment.get_revenue_stats()
    txt = t("admin_title", lang)
    txt += f"\n👥 Users: {stats['total_users']}"
    txt += f"\n🟢 Active today: {stats['active_today']}"
    txt += f"\n🆕 New today: {stats['new_today']}"
    txt += f"\n⭐ Premium: {stats['premium']}"
    txt += f"\n🔴 Pro: {stats['pro']}"
    txt += f"\n💰 Revenue: {rev.get('total_revenue', 0):,.0f} UZS"
    txt += f"\n📚 Lessons done: {stats['lessons_completed']}"
    kb = KB(inline_keyboard=[
        [Btn(text="📢 Broadcast", callback_data="bc"), Btn(text="📊 Analytics", callback_data="analytics")],
        [Btn(text="💰 Revenue", callback_data="adminrev")],
        [Btn(text=t("back", lang), callback_data="back")],
    ])
    await _edit(cb.message, txt, kb)
    _ans(cb)

@dp.callback_query(F.data == "analytics")
async def analytics(cb: types.CallbackQuery):
    if cb.from_user.id != ADMIN_ID: return
    stats = db.get_analytics_summary()
    txt = "📊 *Analytics Dashboard*\n\n"
    txt += f"👥 Total users: {stats['total_users']}\n"
    txt += f"🟢 Active today: {stats['active_today']}\n"
    txt += f"🆕 New today: {stats['new_today']}\n"
    txt += f"📚 Lessons completed: {stats['lessons_completed']}\n"
    txt += f"⭐ Premium: {stats['premium']}\n"
    txt += f"🔴 Pro: {stats['pro']}\n"
    # Top categories
    c = db._get_conn()
    top_cats = c.execute("""
        SELECT cat.name, COUNT(DISTINCT p.user_id) as cnt
        FROM progress p JOIN lessons l ON p.lesson_id=l.id
        JOIN courses cr ON l.course_id=cr.id
        JOIN directions d ON cr.dir_id=d.id
        JOIN categories cat ON d.cat_id=cat.id
        WHERE p.completed=1
        GROUP BY cat.id ORDER BY cnt DESC LIMIT 5
    """).fetchall()
    c.close()
    if top_cats:
        txt += "\n📈 Top categories:\n"
        for r in top_cats:
            txt += f"  {r[0]}: {r[1]} users\n"
    kb = KB(inline_keyboard=[[Btn(text="⬅️ Back", callback_data="admin")]])
    await _edit(cb.message, txt, kb)
    _ans(cb)

@dp.callback_query(F.data == "adminrev")
async def admin_revenue(cb: types.CallbackQuery):
    if cb.from_user.id != ADMIN_ID: return
    rev = payment.get_revenue_stats()
    txt = "💰 *Revenue Report*\n\n"
    txt += f"Total revenue: {rev.get('total_revenue',0):,.0f} UZS\n"
    txt += f"Today: {rev.get('today_revenue',0):,.0f} UZS\n"
    txt += f"Premium subs: {rev.get('premium_count',0)}\n"
    txt += f"Pro subs: {rev.get('pro_count',0)}\n"
    txt += f"Donations: {rev.get('donations_total',0):,.0f} UZS\n"
    kb = KB(inline_keyboard=[[Btn(text="⬅️ Back", callback_data="admin")]])
    await _edit(cb.message, txt, kb)
    _ans(cb)

@dp.callback_query(F.data == "bc")
async def bc_start(cb: types.CallbackQuery, s: FSMContext):
    if cb.from_user.id != ADMIN_ID: return
    await _edit(cb.message, "📢 Xabarni yozing:")
    await s.set_state(Broadcast.msg)
    _ans(cb)

@dp.message(Broadcast.msg)
async def bc_do(m: types.Message, s: FSMContext):
    if m.from_user.id != ADMIN_ID: return
    users = db.get_all_users()
    n = 0
    for u in users:
        try: await bot.send_message(u["id"], m.text); n += 1
        except: pass
    await m.answer(f"📢 {n}/{len(users)} yuborildi")
    await s.clear()

# ─── BACK & HELP ──────────────────────────────────────────
@dp.callback_query(F.data == "back")
async def back(cb: types.CallbackQuery):
    await main_menu(cb.message)
    _ans(cb)

@dp.message(Command("help"))
async def help_cmd(m: types.Message):
    lang = _lang(m.from_user.id)
    await m.answer(t("help_text", lang))

# ─── BACKGROUND TASKS ──────────────────────────────────────
async def check_reminders():
    while True:
        for d in db.get_due_schedules():
            try: await bot.send_message(d["user_id"], "⏰ Darsingizni davom etiring!")
            except: pass
        # Check expired subscriptions
        payment.check_expired_subscriptions()
        await asyncio.sleep(60)

async def on_startup():
    db.init_db()
    asyncio.create_task(check_reminders())

async def main():
    dp.startup.register(on_startup)
    await dp.start_polling(bot)
