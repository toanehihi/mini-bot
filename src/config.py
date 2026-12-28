import os
from pathlib import Path

from dotenv import load_dotenv

load_dotenv(Path(__file__).resolve().parents[1] / ".env")

ARTICLES_API = os.environ["ARTICLES_API_URL"]
OUT = Path("articles")

STORE_DISPLAY_NAME = "kb-docs"
MAX_TOKENS = 500
OVERLAP = 100
UPLOAD_POLL_INTERVAL = 3
UPLOAD_LIMIT = 0  # Process all files.
ASK_TIMEOUT_SECONDS = 60


def get_api_key():
    key = os.getenv("GEMINI_API_KEY")
    if not key:
        raise ValueError("Set GEMINI_API_KEY in .env before uploading articles.")
    return key

