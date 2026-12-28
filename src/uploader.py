import hashlib
import logging
import math
import time
from pathlib import Path

from google import genai
from google.genai import types

from config import (
    MAX_TOKENS,
    OUT,
    OVERLAP,
    STORE_DISPLAY_NAME,
    UPLOAD_LIMIT,
    UPLOAD_POLL_INTERVAL,
    get_api_key,
)


logger = logging.getLogger(__name__)


def get_store(client):
    for store in client.file_search_stores.list():
        if store.display_name == STORE_DISPLAY_NAME:
            return store
    return client.file_search_stores.create(config={"display_name": STORE_DISPLAY_NAME})


def existing_docs(client, store):
    docs = {}
    for doc in client.file_search_stores.documents.list(parent=store.name):
        meta = {m.key: m.string_value for m in doc.custom_metadata or []}
        docs.setdefault(meta.get("article_id"), []).append((doc, meta.get("hash")))
    return docs


def upload(client, store, path, article_id, digest, text):
    url = next(
        line.removeprefix("Article URL: ")
        for line in text.splitlines()
        if line.startswith("Article URL: ")
    )
    op = client.file_search_stores.upload_to_file_search_store(
        file=str(path),
        file_search_store_name=store.name,
        config={
            "display_name": path.name,
            "mime_type": "text/markdown",
            "custom_metadata": [
                {"key": "article_id", "string_value": article_id},
                {"key": "hash", "string_value": digest},
                {"key": "url", "string_value": url},
            ],
            "chunking_config": {
                "white_space_config": {
                    "max_tokens_per_chunk": MAX_TOKENS,
                    "max_overlap_tokens": OVERLAP,
                }
            },
        },
    )
    while not op.done:
        time.sleep(UPLOAD_POLL_INTERVAL)
        op = client.operations.get(op)
    if op.error:
        raise RuntimeError(f"{path.name}: {op.error}")
    if not op.response or not op.response.document_name:
        raise RuntimeError(f"{path.name}: upload completed without a document name")
    doc = client.file_search_stores.documents.get(name=op.response.document_name)
    if doc.state != types.DocumentState.STATE_ACTIVE:
        raise RuntimeError(f"{path.name}: uploaded document is not active; old versions retained")
    return doc


def sync(folder=OUT):
    logger.info("Starting upload sync: folder=%s limit=%s", folder, UPLOAD_LIMIT)
    client = genai.Client(api_key=get_api_key())
    store = get_store(client)
    logger.info("Store: %s", store.name)
    docs = existing_docs(client, store)
    added = updated = skipped = chunks = 0

    files = sorted(Path(folder).glob("*.md"))
    selected = files[: UPLOAD_LIMIT or None]
    
    logger.info("Found %s articles; selected %s", len(files), len(selected))
    
    for index, path in enumerate(selected, start=1):
        text = path.read_text(encoding="utf-8")
        article_id = path.stem.split("-")[0]
        digest = hashlib.sha256(text.encode()).hexdigest()
        old = docs.get(article_id, [])

        keep = next(
            (
                doc
                for doc, stored_hash in old
                if stored_hash == digest and doc.state == types.DocumentState.STATE_ACTIVE
            ),
            None,
        )
        if keep is not None:
            skipped += 1
            logger.info("[%s/%s] SKIP upload %s (unchanged)", index, len(selected), path.name)
        else:
            logger.info("[%s/%s] UPLOAD %s", index, len(selected), path.name)
            keep = upload(client, store, path, article_id, digest, text)
            updated += bool(old)
            added += not old
            words = len(text.split())
            chunks += max(1, math.ceil((words - OVERLAP) / (MAX_TOKENS - OVERLAP)))

        # Always retry stale-version cleanup, including when upload was skipped.
        for doc, _ in old:
            if doc.name == keep.name:
                continue
            client.file_search_stores.documents.delete(
                name=doc.name, config={"force": True}
            )
            logger.info("Removed stale document: %s", doc.name)

        # Later files with the same article ID must see the version just kept.
        docs[article_id] = [(keep, digest)]
        logger.info("[%s/%s] DONE %s", index, len(selected), path.name)

    logger.info("store=%s", store.name)
    logger.info("added=%s updated=%s skipped=%s", added, updated, skipped)
    logger.info("files_embedded=%s chunks_estimated=%s", added + updated, chunks)


def main():
    log_dir = Path(__file__).resolve().parents[1] / "logs"
    log_dir.mkdir(exist_ok=True)
    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s %(levelname)s %(message)s",
        handlers=[
            logging.StreamHandler(),
            logging.FileHandler(log_dir / "uploader.log", encoding="utf-8"),
        ],
    )
    try:
        sync()
    except Exception:
        logger.exception("Upload sync failed")
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
