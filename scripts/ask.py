import logging
import sys
from pathlib import Path

# Allow running this script directly from the source checkout.
ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from assistant import ask

logger = logging.getLogger("assistant")


def main():
    log_dir = ROOT / "logs"
    log_dir.mkdir(exist_ok=True)
    formatter = logging.Formatter("%(asctime)s %(levelname)s %(message)s")
    console = logging.StreamHandler()
    file_handler = logging.FileHandler(log_dir / "ask.log", encoding="utf-8")
    handlers = [console, file_handler]
    logger.setLevel(logging.INFO)
    logger.propagate = False
    for handler in handlers:
        handler.setFormatter(formatter)
        logger.addHandler(handler)
    try:
        question = " ".join(sys.argv[1:]) or "How do I add a YouTube video?"
        result = ask(question)
        print(f"Q: {question}\n\n{result['answer']}\n")
        print("Sources used:")
        for url in result["sources"]:
            print(f"- {url}")
    except Exception as exc:
        # SDK exception messages can contain request data; log the type only.
        logger.error("Question request failed (%s)", type(exc).__name__)
        return 1
    finally:
        for handler in handlers:
            logger.removeHandler(handler)
            handler.close()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
