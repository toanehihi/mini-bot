import os
from pathlib import Path

from dotenv import load_dotenv

load_dotenv(Path(__file__).resolve().parents[1] / ".env")

ARTICLES_API = os.environ["ARTICLES_API_URL"]
OUT = Path(os.getenv("ARTICLES_OUTPUT_DIR", "articles"))
