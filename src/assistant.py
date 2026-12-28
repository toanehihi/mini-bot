import logging
import time

from google import genai

from config import ASK_TIMEOUT_SECONDS, STORE_DISPLAY_NAME, get_api_key

logger = logging.getLogger(__name__)

SYSTEM_PROMPT = """You are OptiBot, the customer-support bot for OptiSigns.com.
• Tone: helpful, factual, concise.
• Only answer using the uploaded docs.
• Max 5 bullet points; else link to the doc.
• Cite up to 3 "Article URL:" lines per reply."""


def ask(question):
    """Return the answer and source URLs without printing request/response text."""
    started = time.perf_counter()
    logger.info("Starting question request: question_length=%s", len(question))
    with genai.Client(api_key=get_api_key()) as client:
        logger.info("Finding File Search store")
        stores = [
            store
            for store in client.file_search_stores.list()
            if store.display_name == STORE_DISPLAY_NAME
        ]
        if len(stores) != 1:
            raise RuntimeError("Expected exactly one configured File Search store")
        store = stores[0]
        logger.info("Store ready: %s", store.name)

        logger.info("Loading document metadata")
        urls = {}
        for doc in client.file_search_stores.documents.list(parent=store.name):
            meta = {m.key: m.string_value for m in doc.custom_metadata or []}
            urls[doc.display_name] = meta.get("url")
        logger.info("Loaded metadata for %s document filenames", len(urls))
        if not urls:
            logger.warning("Store contains no documents")

        logger.info(
            "Sending Gemini request: model=gemini-3.1-flash-lite timeout=%.1fs",
            ASK_TIMEOUT_SECONDS,
        )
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

        answer = res.output_text
        if not answer or not answer.strip():
            raise RuntimeError("Gemini returned an empty answer")
        cited = []
        for step in res.steps or []:
            if step.type != "model_output":
                continue
            for block in step.content or []:
                for note in getattr(block, "annotations", None) or []:
                    url = urls.get(getattr(note, "file_name", None))
                    if url and url not in cited:
                        cited.append(url)

        logger.info("Resolved %s unique citation URLs", len(cited))
        if not cited:
            logger.warning("No article URLs could be resolved from response annotations")
        logger.info("Question request completed in %.2fs", time.perf_counter() - started)
        return {"answer": answer, "sources": cited[:3]}
