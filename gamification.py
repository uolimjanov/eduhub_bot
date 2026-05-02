from datetime import datetime, date
from config import XP_PER_LESSON, XP_PER_QUIZ, XP_STREAK_BONUS, COINS_PER_LESSON
import db

LEVELS = [
    (0, 1, "level_1"),
    (100, 2, "level_2"),
    (500, 3, "level_3"),
    (1000, 4, "level_4"),
    (2000, 5, "level_5"),
    (5000, 6, "level_6"),
]

BADGE_DEFINITIONS = [
    ("first_lesson", "🥇", "Birinchi dars", "lessons_completed", 1, "common"),
    ("ten_lessons", "📚", "10 dars", "lessons_completed", 10, "common"),
    ("fifty_lessons", "📖", "50 dars", "lessons_completed", 50, "rare"),
    ("hundred_lessons", "💯", "100 dars", "lessons_completed", 100, "epic"),
    ("first_quiz", "🎯", "Birinchi quiz", "quizzes_completed", 1, "common"),
    ("perfect_quiz", "🌟", "100% Quiz", "perfect_quizzes", 1, "rare"),
    ("streak_3", "🔥", "3 kun streak", "streak_days", 3, "common"),
    ("streak_7", "⚡", "7 kun streak", "streak_days", 7, "rare"),
    ("streak_30", "🚀", "30 kun streak", "streak_days", 30, "epic"),
    ("streak_100", "👑", "100 kun streak", "streak_days", 100, "legendary"),
    ("first_cert", "📜", "Birinchi sertifikat", "certificates_earned", 1, "common"),
    ("five_certs", "🏆", "5 sertifikat", "certificates_earned", 5, "rare"),
    ("level_3", "🥈", "Professional", "level_reached", 3, "rare"),
    ("level_5", "🥇", "Master", "level_reached", 5, "epic"),
    ("level_6", "👑", "Legend", "level_reached", 6, "legendary"),
    ("donor", "🎁", "Donor", "donations_made", 1, "rare"),
    ("premium_user", "⭐", "Premium", "subscription_type", 1, "rare"),
    ("pro_user", "💎", "Pro User", "subscription_type", 2, "epic"),
    ("early_adopter", "🐣", "Early Adopter", "is_early_adopter", 1, "legendary"),
    ("ai_user", "🤖", "AI Foydalanuvchi", "ai_questions_asked", 10, "common"),
    ("social_learner", "🤝", "Ijtimoiy", "notes_shared", 5, "rare"),
    ("reviewer", "⭐", "Sharhlovchi", "reviews_written", 5, "common"),
    ("python_master", "🐍", "Python Master", "courses_completed_category", 5, "epic"),
    ("design_guru", "🎨", "Dizayn Guru", "courses_completed_category", 5, "epic"),
    ("fast_learner", "⚡", "Tezkor", "lessons_in_one_day", 10, "rare"),
]


def get_level(xp: int) -> tuple:
    current = LEVELS[0]
    for threshold, lvl, name in LEVELS:
        if xp >= threshold:
            current = (threshold, lvl, name)
    return current


def get_level_name(level_num: int) -> str:
    for _, lvl, name in LEVELS:
        if lvl == level_num:
            return name
    return "level_1"


def add_xp(user_id: int, amount: int, reason: str = "lesson") -> dict:
    c = db._get_conn()
    existing = c.execute("SELECT id, total_xp, current_level, coins FROM user_xp WHERE user_id=?", (user_id,)).fetchone()
    if existing:
        new_xp = existing[1] + amount
        old_level = existing[2]
        coins = existing[3]
        _, new_level, _ = get_level(new_xp)
        c.execute("UPDATE user_xp SET total_xp=?, current_level=?, updated_at=? WHERE user_id=?",
                  (new_xp, new_level, datetime.now().isoformat(), user_id))
        c.commit()
        c.close()
        leveled_up = new_level > old_level
        return {"xp": new_xp, "level": new_level, "leveled_up": leveled_up, "old_level": old_level, "coins": coins}
    else:
        _, level, _ = get_level(amount)
        c.execute("INSERT INTO user_xp (user_id, total_xp, current_level, coins, updated_at) VALUES (?,?,?,?,?)",
                  (user_id, amount, level, 0, datetime.now().isoformat()))
        c.commit()
        c.close()
        return {"xp": amount, "level": level, "leveled_up": False, "old_level": 1, "coins": 0}


def add_coins(user_id: int, amount: int) -> int:
    c = db._get_conn()
    existing = c.execute("SELECT coins FROM user_xp WHERE user_id=?", (user_id,)).fetchone()
    if existing:
        new_coins = existing[0] + amount
        c.execute("UPDATE user_xp SET coins=? WHERE user_id=?", (new_coins, user_id))
    else:
        new_coins = amount
        c.execute("INSERT INTO user_xp (user_id, total_xp, current_level, coins) VALUES (?,?,?,?)",
                  (user_id, 0, 1, amount))
    c.commit()
    c.close()
    return new_coins


def spend_coins(user_id: int, amount: int) -> bool:
    c = db._get_conn()
    existing = c.execute("SELECT coins FROM user_xp WHERE user_id=?", (user_id,)).fetchone()
    if existing and existing[0] >= amount:
        c.execute("UPDATE user_xp SET coins=? WHERE user_id=?", (existing[0] - amount, user_id))
        c.commit()
        c.close()
        return True
    c.close()
    return False


def update_streak(user_id: int) -> dict:
    c = db._get_conn()
    today = date.today().isoformat()
    existing = c.execute("SELECT streak_days, longest_streak, last_study_date FROM user_xp WHERE user_id=?", (user_id,)).fetchone()
    if not existing:
        c.execute("INSERT INTO user_xp (user_id, total_xp, current_level, coins, streak_days, longest_streak, last_study_date) VALUES (?,?,?,?,?,?,?)",
                  (user_id, 0, 1, 0, 1, 1, today))
        c.commit()
        c.close()
        return {"streak": 1, "is_new": True, "broken": False}

    streak, longest, last_date = existing
    if last_date == today:
        c.close()
        return {"streak": streak, "is_new": False, "broken": False}

    yesterday = date.fromisoformat(today) - __import__("datetime").timedelta(days=1)
    if last_date == yesterday.isoformat():
        new_streak = streak + 1
    else:
        new_streak = 1

    new_longest = max(longest, new_streak)
    c.execute("UPDATE user_xp SET streak_days=?, longest_streak=?, last_study_date=? WHERE user_id=?",
              (new_streak, new_longest, today, user_id))
    c.commit()
    c.close()
    return {"streak": new_streak, "is_new": True, "broken": new_streak == 1}


def on_lesson_complete(user_id: int) -> dict:
    streak_info = update_streak(user_id)
    xp_result = add_xp(user_id, XP_PER_LESSON, "lesson")
    add_coins(user_id, COINS_PER_LESSON)
    bonus_xp = 0
    if streak_info["streak"] > 1:
        bonus_xp = min(XP_STREAK_BONUS * (streak_info["streak"] // 7), 50)
        if bonus_xp > 0:
            add_xp(user_id, bonus_xp, "streak_bonus")
    new_badges = check_and_award_badges(user_id)
    return {
        "xp": xp_result["xp"],
        "xp_earned": XP_PER_LESSON + bonus_xp,
        "level": xp_result["level"],
        "leveled_up": xp_result["leveled_up"],
        "streak": streak_info["streak"],
        "streak_broken": streak_info["broken"],
        "new_badges": new_badges,
    }


def on_quiz_complete(user_id: int, score: int, total: int) -> dict:
    xp_amount = XP_PER_QUIZ + (score * 2 if score == total else 0)
    xp_result = add_xp(user_id, xp_amount, "quiz")
    new_badges = check_and_award_badges(user_id)
    return {
        "xp": xp_result["xp"],
        "xp_earned": xp_amount,
        "level": xp_result["level"],
        "leveled_up": xp_result["leveled_up"],
        "perfect": score == total,
        "new_badges": new_badges,
    }


def check_and_award_badges(user_id: int) -> list:
    c = db._get_conn()
    earned = []
    xp_data = c.execute("SELECT total_xp, current_level, coins, streak_days, longest_streak FROM user_xp WHERE user_id=?", (user_id,)).fetchone()
    lessons_done = c.execute("SELECT COUNT(*) FROM progress WHERE user_id=? AND completed=1", (user_id,)).fetchone()[0]
    certs_count = c.execute("SELECT COUNT(*) FROM certificates WHERE user_id=?", (user_id,)).fetchone()[0]
    quizzes_done = c.execute("SELECT COUNT(*) FROM progress WHERE user_id=? AND quiz_score>0", (user_id,)).fetchone()[0]
    existing_badges = {r[0] for r in c.execute("SELECT badge_id FROM user_badges WHERE user_id=?", (user_id,)).fetchall()}

    for i, (code, icon, name, cond_type, cond_val, rarity) in enumerate(BADGE_DEFINITIONS):
        badge_id = i + 1
        if badge_id in existing_badges:
            continue
        earned_flag = False
        if cond_type == "lessons_completed" and lessons_done >= cond_val:
            earned_flag = True
        elif cond_type == "certificates_earned" and certs_count >= cond_val:
            earned_flag = True
        elif cond_type == "streak_days" and xp_data and xp_data[3] >= cond_val:
            earned_flag = True
        elif cond_type == "level_reached" and xp_data and xp_data[1] >= cond_val:
            earned_flag = True
        elif cond_type == "quizzes_completed" and quizzes_done >= cond_val:
            earned_flag = True

        if earned_flag:
            c.execute("INSERT INTO user_badges (user_id, badge_id, earned_at) VALUES (?,?,?)",
                      (user_id, badge_id, datetime.now().isoformat()))
            earned.append({"code": code, "icon": icon, "name": name, "rarity": rarity})

    c.commit()
    c.close()
    return earned


def get_user_xp(user_id: int) -> dict:
    c = db._get_conn()
    r = c.execute("SELECT total_xp, current_level, coins, streak_days, longest_streak, last_study_date FROM user_xp WHERE user_id=?", (user_id,)).fetchone()
    c.close()
    if not r:
        return {"xp": 0, "level": 1, "coins": 0, "streak": 0, "longest_streak": 0, "last_study": None}
    return {"xp": r[0], "level": r[1], "coins": r[2], "streak": r[3], "longest_streak": r[4], "last_study": r[5]}


def get_user_badges(user_id: int) -> list:
    c = db._get_conn()
    rows = c.execute(
        "SELECT ub.badge_id, ub.earned_at FROM user_badges ub WHERE ub.user_id=? ORDER BY ub.earned_at DESC",
        (user_id,)).fetchall()
    c.close()
    result = []
    for r in rows:
        bid = r[0] - 1
        if 0 <= bid < len(BADGE_DEFINITIONS):
            code, icon, name, _, _, rarity = BADGE_DEFINITIONS[bid]
            result.append({"icon": icon, "name": name, "rarity": rarity, "earned_at": r[1]})
    return result


def get_leaderboard(period: str = "all_time", category: str = "global", limit: int = 10) -> list:
    c = db._get_conn()
    if period == "weekly":
        rows = c.execute("""
            SELECT u.id, u.name_enc, x.total_xp, x.current_level, x.streak_days
            FROM user_xp x JOIN users u ON x.user_id=u.id
            WHERE x.last_study_date >= date('now', '-7 days')
            ORDER BY x.total_xp DESC LIMIT ?
        """, (limit,)).fetchall()
    elif period == "monthly":
        rows = c.execute("""
            SELECT u.id, u.name_enc, x.total_xp, x.current_level, x.streak_days
            FROM user_xp x JOIN users u ON x.user_id=u.id
            WHERE x.last_study_date >= date('now', '-30 days')
            ORDER BY x.total_xp DESC LIMIT ?
        """, (limit,)).fetchall()
    else:
        rows = c.execute("""
            SELECT u.id, u.name_enc, x.total_xp, x.current_level, x.streak_days
            FROM user_xp x JOIN users u ON x.user_id=u.id
            ORDER BY x.total_xp DESC LIMIT ?
        """, (limit,)).fetchall()
    c.close()
    result = []
    for i, r in enumerate(rows):
        try:
            from crypto import decrypt
            name = decrypt(r[1])
        except:
            name = "User"
        result.append({"rank": i + 1, "id": r[0], "name": name, "xp": r[2], "level": r[3], "streak": r[4]})
    return result
