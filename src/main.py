import logging
import time
from pathlib import Path

from scraper import scrape
from uploader import sync

logger = logging.getLogger(__name__)


def main() -> int:
    log_dir = Path(__file__).resolve().parents[1] / "logs"
    log_dir.mkdir(exist_ok=True)
    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s %(levelname)s %(name)s: %(message)s",
        handlers=[
            logging.StreamHandler(),
            logging.FileHandler(log_dir / "job.log", encoding="utf-8"),
        ],
    )

    started = time.perf_counter()
    stage = "scrape"
    logger.info("Starting daily ingestion job")
    try:
        logger.info("[1/2] Scraping articles to Markdown")
        scrape()
        logger.info("[1/2] Scraping completed")

        stage = "upload"
        logger.info("[2/2] Syncing new and updated articles to File Search Store")
        sync()
        logger.info("[2/2] Upload sync completed")
    except Exception as exc:
        # Avoid logging SDK exception messages, which may contain request data.
        logger.error(
            "Job failed at stage=%s after %.2fs: %s",
            stage,
            time.perf_counter() - started,
            type(exc).__name__,
        )
        return 1

    logger.info("Job completed successfully in %.2fs", time.perf_counter() - started)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
