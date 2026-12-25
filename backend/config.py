"""Backend configuration loaded from environment variables."""

import os
from pathlib import Path
from dotenv import load_dotenv

ROOT_DIR = Path(__file__).resolve().parent.parent
load_dotenv(ROOT_DIR / ".env")

DATABASE_URL = os.getenv("DATABASE_URL", f"sqlite:///{(ROOT_DIR / 'data' / 'creditpulse.db').as_posix()}")
JWT_SECRET = os.getenv("JWT_SECRET", "dev-only-change-me-in-production-32chars")
JWT_ALGORITHM = "HS256"
JWT_EXPIRE_MINUTES = int(os.getenv("JWT_EXPIRE_MINUTES", "60"))

ALLOW_SIGNUP = os.getenv("ALLOW_SIGNUP", "true").lower() in ("1", "true", "yes")
DEMO_USER_EMAIL = os.getenv("DEMO_USER_EMAIL", "analyst@creditpulse.dev")
DEMO_USER_PASSWORD = os.getenv("DEMO_USER_PASSWORD", "CreditPulseDemo2026!")

LOGIN_RATE_LIMIT_PER_MIN = int(os.getenv("LOGIN_RATE_LIMIT_PER_MIN", "10"))

GEMINI_API_KEY = os.getenv("GEMINI_API_KEY", "")
GEMINI_MODEL = os.getenv("GEMINI_MODEL", "gemini-3.5-flash-lite")
CHAT_RATE_LIMIT_PER_MIN = int(os.getenv("CHAT_RATE_LIMIT_PER_MIN", "10"))
CHAT_RATE_LIMIT_PER_DAY_USER = int(os.getenv("CHAT_RATE_LIMIT_PER_DAY_USER", "50"))
CHAT_RATE_LIMIT_PER_DAY_TOTAL = int(os.getenv("CHAT_RATE_LIMIT_PER_DAY_TOTAL", "500"))
