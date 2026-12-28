import logging
import sys
import time
from pathlib import Path

from google import genai

from config import ASK_TIMEOUT_SECONDS, get_api_key
from uploader import get_store

logger = logging.getLogger(__name__)

SYSTEM_PROMPT = """You are OptiBot, the customer-support bot for OptiSigns.com.
• Tone: helpful, factual, concise.
• Only answer using the uploaded docs.
• Max 5 bullet points; else link to the doc.
• Cite up to 3 "Article URL:" lines per reply."""


def ask(question):
    started = time.perf_counter()
    logger.info("Starting question request: question_length=%s", len(question))
    client = genai.Client(api_key=get_api_key())
    logger.info("Finding File Search store")
    store = get_store(client)
    logger.info("Store ready: %s", store.name)

    # Map document filenames to source article URLs.
    logger.info("Loading document metadata")
    urls = {}
    for doc in client.file_search_stores.documents.list(parent=store.name):
        meta = {m.key: m.string_value for m in doc.custom_metadata or []}
        urls[doc.display_name] = meta.get("url")

    logger.info("Loaded metadata for %s document filenames", len(urls))
    if not urls:
        logger.warning("Store contains no documents; no uploaded sources are available")

    logger.info("Sending Gemini request: model=gemini-3.1-flash-lite timeout=%.1fs", ASK_TIMEOUT_SECONDS)
    request_started = time.perf_counter()
    try:
        res = client.interactions.create(
            model="gemini-3.1-flash-lite",
            system_instruction=SYSTEM_PROMPT,
            input=question,
            tools=[{"type": "file_search", "file_search_store_names": [store.name]}],
            timeout=ASK_TIMEOUT_SECONDS,
        )
    except Exception as exc:
        logger.error(
            "Gemini request failed after %.2fs: type=%s status=%s",
            time.perf_counter() - request_started,
            type(exc).__name__,
            getattr(exc, "status_code", None),
        )
        raise
    logger.info("Gemini response received in %.2fs", time.perf_counter() - request_started)
    print(f"Q: {question}\n\n{res.output_text}\n")

    cited = []
    for step in res.steps:
        if step.type != "model_output":
            continue
        for block in step.content:
            for note in getattr(block, "annotations", None) or []:
                url = urls.get(getattr(note, "file_name", None))
                if url and url not in cited:
                    cited.append(url)

    print("Sources used:")
    for url in cited[:3]:
        print(f"- {url}")
    logger.info("Resolved %s unique citation URLs; displayed %s", len(cited), min(len(cited), 3))
    if not cited:
        logger.warning("No article URLs could be resolved from response annotations")
    logger.info("Question request completed in %.2fs", time.perf_counter() - started)


def main():
    log_dir = Path(__file__).resolve().parents[1] / "logs"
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
        ask(question)
    except Exception as exc:
        # SDK exception messages can contain request data; log the type only.
        logger.error("Question request failed (%s); see the last stage above", type(exc).__name__)
        return 1
    finally:
        for handler in handlers:
            logger.removeHandler(handler)
            handler.close()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())