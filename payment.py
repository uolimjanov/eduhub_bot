from datetime import datetime
from config import PREMIUM_PRICE, PRO_PRICE, FREE_DAILY_LESSON_LIMIT
import db

PLAN_NAMES = {"free": "🆓 Free", "premium": "⭐ Premium", "pro": "💎 Pro", "corporate": "🏢 Corporate"}
PLAN_PRICES = {"free": 0, "premium": PREMIUM_PRICE, "pro": PRO_PRICE}


def get_user_plan(user_id: int) -> str:
    user = db.get_user(user_id)
    if not user:
        return "free"
    return user.get("plan_type", "free")


def can_access_lesson(user_id: int) -> tuple:
    plan = get_user_plan(user_id)
    if plan in ("premium", "pro", "corporate"):
        return True, None

    today = datetime.now().strftime("%Y-%m-%d")
    c = db._get_conn()
    count = c.execute(
        "SELECT COUNT(*) FROM progress WHERE user_id=? AND completed=1 AND DATE(completed_at)=?",
        (user_id, today)).fetchone()[0]
    c.close()

    if count >= FREE_DAILY_LESSON_LIMIT:
        return False, FREE_DAILY_LESSON_LIMIT
    return True, None


def can_use_ai(user_id: int) -> tuple:
    plan = get_user_plan(user_id)
    if plan in ("premium", "pro", "corporate"):
        return True, None
    from ai_tutor import _get_daily_usage, _get_user_limit
    usage = _get_daily_usage(user_id)
    limit = _get_user_limit(user_id)
    if usage >= limit:
        return False, limit
    return True, None


def create_subscription(user_id: int, plan_type: str, payment_method: str = "click") -> dict:
    if plan_type not in PLAN_PRICES:
        return {"success": False, "error": "Invalid plan"}

    price = PLAN_PRICES[plan_type]
    now = datetime.now()
    expires = now.replace(month=now.month + 1) if now.month < 12 else now.replace(year=now.year + 1, month=1)

    c = db._get_conn()
    # Cancel existing active subscription
    c.execute("UPDATE subscriptions SET status='cancelled' WHERE user_id=? AND status='active'", (user_id,))

    c.execute(
        "INSERT INTO subscriptions (user_id, plan_type, status, started_at, expires_at, payment_method, amount, currency) VALUES (?,?,?,?,?,?,?,?)",
        (user_id, plan_type, "active", now.isoformat(), expires.isoformat(), payment_method, price, "UZS")
    )
    sub_id = c.execute("SELECT last_insert_rowid()").fetchone()[0]

    # Update user plan
    c.execute("UPDATE users SET plan_type=? WHERE id=?", (plan_type, user_id))

    c.commit()
    c.close()

    return {"success": True, "subscription_id": sub_id, "plan": plan_type, "price": price, "expires": expires.isoformat()}


def create_payment(user_id: int, amount: int, provider: str, subscription_id: int = None) -> dict:
    c = db._get_conn()
    c.execute(
        "INSERT INTO payments (user_id, subscription_id, amount, currency, status, provider, created_at) VALUES (?,?,?,?,?,?,?)",
        (user_id, subscription_id, amount, "UZS", "pending", provider, datetime.now().isoformat())
    )
    pay_id = c.execute("SELECT last_insert_rowid()").fetchone()[0]
    c.commit()
    c.close()
    return {"payment_id": pay_id, "amount": amount, "provider": provider, "status": "pending"}


def confirm_payment(payment_id: int) -> bool:
    c = db._get_conn()
    payment = c.execute("SELECT user_id, subscription_id, amount, provider FROM payments WHERE id=?", (payment_id,)).fetchone()
    if not payment:
        c.close()
        return False

    c.execute("UPDATE payments SET status='completed' WHERE id=?", (payment_id,))
    if payment[1]:
        c.execute("UPDATE subscriptions SET status='active' WHERE id=?", (payment[1],))
        sub = c.execute("SELECT plan_type FROM subscriptions WHERE id=?", (payment[1],)).fetchone()
        if sub:
            c.execute("UPDATE users SET plan_type=? WHERE id=?", (sub[0], payment[0]))
    c.commit()
    c.close()
    return True


def add_donation(user_id: int, amount: int, provider: str = "click") -> dict:
    c = db._get_conn()
    c.execute(
        "INSERT INTO payments (user_id, amount, currency, status, provider, created_at) VALUES (?,?,?,?,?,?)",
        (user_id, amount, "UZS", "completed", provider, datetime.now().isoformat())
    )
    # Award donor badge
    c.execute("INSERT OR IGNORE INTO user_badges (user_id, badge_id, earned_at) VALUES (?,?,?)",
              (user_id, 16, datetime.now().isoformat()))
    c.commit()
    c.close()
    return {"success": True, "amount": amount}


def get_revenue_stats() -> dict:
    c = db._get_conn()
    total_users = c.execute("SELECT COUNT(*) FROM users").fetchone()[0]
    premium_count = c.execute("SELECT COUNT(*) FROM users WHERE plan_type='premium'").fetchone()[0]
    pro_count = c.execute("SELECT COUNT(*) FROM users WHERE plan_type='pro'").fetchone()[0]
    total_revenue = c.execute("SELECT COALESCE(SUM(amount),0) FROM payments WHERE status='completed'").fetchone()[0]
    today_revenue = c.execute(
        "SELECT COALESCE(SUM(amount),0) FROM payments WHERE status='completed' AND DATE(created_at)=DATE('now')"
    ).fetchone()[0]
    c.close()
    return {
        "total_users": total_users,
        "premium": premium_count,
        "pro": pro_count,
        "free": total_users - premium_count - pro_count,
        "total_revenue": total_revenue,
        "today_revenue": today_revenue,
        "monthly_recurring": premium_count * PREMIUM_PRICE + pro_count * PRO_PRICE,
    }


def check_expired_subscriptions():
    c = db._get_conn()
    now = datetime.now().isoformat()
    expired = c.execute("SELECT user_id FROM subscriptions WHERE status='active' AND expires_at<?", (now,)).fetchall()
    for r in expired:
        c.execute("UPDATE subscriptions SET status='expired' WHERE user_id=? AND status='active'", (r[0],))
        c.execute("UPDATE users SET plan_type='free' WHERE id=?", (r[0],))
    c.commit()
    c.close()
