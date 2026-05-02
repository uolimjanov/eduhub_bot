import os
from dotenv import load_dotenv

load_dotenv()

BOT_TOKEN = os.getenv("BOT_TOKEN", "")
ADMIN_ID = int(os.getenv("ADMIN_ID", "0"))
ENCRYPTION_KEY = os.getenv("ENCRYPTION_KEY", "default-32-byte-key-change-me!!")
DB_PATH = os.getenv("DB_PATH", "eduhub.db")
MINI_APP_URL = os.getenv("MINI_APP_URL", "https://example.com")

# AI Tutor
OPENAI_API_KEY = os.getenv("OPENAI_API_KEY", "")
AI_MODEL = os.getenv("AI_MODEL", "gpt-4o-mini")
AI_MAX_TOKENS = int(os.getenv("AI_MAX_TOKENS", "500"))
AI_TUTOR_FREE_LIMIT = int(os.getenv("AI_TUTOR_FREE_LIMIT", "5"))
AI_TUTOR_PREMIUM_LIMIT = int(os.getenv("AI_TUTOR_PREMIUM_LIMIT", "100"))

# Monetization
FREE_DAILY_LESSON_LIMIT = int(os.getenv("FREE_DAILY_LESSON_LIMIT", "5"))
PREMIUM_PRICE = int(os.getenv("PREMIUM_PRICE", "50000"))
PRO_PRICE = int(os.getenv("PRO_PRICE", "100000"))
PAYMENT_PROVIDER = os.getenv("PAYMENT_PROVIDER", "click")
CLICK_API_KEY = os.getenv("CLICK_API_KEY", "")
PAYME_API_KEY = os.getenv("PAYME_API_KEY", "")

# Gamification
XP_PER_LESSON = int(os.getenv("XP_PER_LESSON", "10"))
XP_PER_QUIZ = int(os.getenv("XP_PER_QUIZ", "5"))
XP_STREAK_BONUS = int(os.getenv("XP_STREAK_BONUS", "5"))
COINS_PER_LESSON = int(os.getenv("COINS_PER_LESSON", "2"))

# Multilingual
DEFAULT_LANGUAGE = os.getenv("DEFAULT_LANGUAGE", "uz")
SUPPORTED_LANGUAGES = ["uz", "ru", "en"]
