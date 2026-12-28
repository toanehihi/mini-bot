import argparse
import json
import logging
import os
import sys
import tempfile
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

logger = logging.getLogger("evaluation")
GROUPS = ("in_scope", "out_of_scope")


def load_questions(path):
    data = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(data, dict):
        raise ValueError("Questions must be grouped by scope")
    seen = set()
    for group in GROUPS:
        if not isinstance(data.get(group), list):
            raise ValueError(f"Missing question group: {group}")
        for case in data[group]:
            if not isinstance(case, dict):
                raise ValueError("Each question must be an object")
            case_id = case.get("id")
            question = case.get("question")
            if not isinstance(case_id, str) or not case_id or case_id in seen:
                raise ValueError("Question IDs must be nonempty and unique")
            if not isinstance(question, str) or not question.strip():
                raise ValueError(f"Missing question text for {case_id}")
            seen.add(case_id)
    return data


def save_results(path, results):
    """Replace the checkpoint atomically, preserving earlier results on interruption."""
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = None
    try:
        with tempfile.NamedTemporaryFile(
            mode="w", encoding="utf-8", dir=path.parent, suffix=".tmp", delete=False
        ) as stream:
            temporary = Path(stream.name)
            json.dump(results, stream, ensure_ascii=False, indent=2)
            stream.write("\n")
        os.replace(temporary, path)
    finally:
        if temporary is not None:
            temporary.unlink(missing_ok=True)


def evaluate(questions, output, ask_fn, overwrite=False):
    previous = load_questions(output) if output.exists() and not overwrite else {group: [] for group in GROUPS}
    records = {group: {} for group in GROUPS}
    for group in GROUPS:
        cached = {record["id"]: record for record in previous[group]}
        for case in questions[group]:
            old = cached.get(case["id"])
            if old is not None and old["question"] == case["question"]:
                records[group][case["id"]] = {**old, **case}

    def checkpoint():
        save_results(output, {
            group: [records[group][case["id"]] for case in questions[group] if case["id"] in records[group]]
            for group in GROUPS
        })

    total = sum(len(questions[group]) for group in GROUPS)
    completed = failed = skipped = 0
    # Preserve cached responses before making any new requests.
    checkpoint()
    for group in GROUPS:
        for case in questions[group]:
            completed += 1
            old = records[group].get(case["id"])
            if (
                old is not None
                and old.get("error") is None
                and isinstance(old.get("answer"), str)
                and old["answer"].strip()
                and isinstance(old.get("sources"), list)
                and all(isinstance(source, str) for source in old["sources"])
            ):
                skipped += 1
                logger.info("[%s/%s] SKIP %s (response already saved)", completed, total, case["id"])
                continue

            logger.info("[%s/%s] Asking %s", completed, total, case["id"])
            started = time.perf_counter()
            record = {**case, "answer": None, "sources": [], "error": None}
            try:
                # Only the question is sent; expected_behavior is not part of the prompt.
                response = ask_fn(case["question"])
                answer, sources = response["answer"], response["sources"]
                if not isinstance(answer, str) or not answer.strip():
                    raise ValueError("Assistant returned an empty or invalid answer")
                if not isinstance(sources, list) or not all(isinstance(source, str) for source in sources):
                    raise ValueError("Assistant returned invalid sources")
                record["answer"] = answer
                record["sources"] = sources
            except Exception as exc:
                failed += 1
                status = getattr(exc, "status_code", None)
                record["error"] = {
                    "type": type(exc).__name__,
                    "status_code": status if isinstance(status, int) else None,
                }
            record["duration_seconds"] = round(time.perf_counter() - started, 3)
            records[group][case["id"]] = record
            checkpoint()
            logger.info(
                "[%s/%s] %s: %s (%.2fs)",
                completed, total, case["id"],
                "ERROR" if record["error"] else "response saved",
                record["duration_seconds"],
            )
    logger.info(
        "Finished: %s new responses, %s skipped, %s errors. Results: %s",
        completed - skipped - failed, skipped, failed, output,
    )
    return 1 if failed else 0


def main():
    parser = argparse.ArgumentParser(description="Ask Gemini questions without successful saved responses; no automatic grading.")
    parser.add_argument("--questions", type=Path, default=ROOT / "eval" / "questions.json")
    parser.add_argument("--output", type=Path, default=ROOT / "eval" / "results.json")
    parser.add_argument("--overwrite", action="store_true", help="Replace an existing results file and rerun all questions.")
    args = parser.parse_args()
    if args.questions.resolve() == args.output.resolve():
        parser.error("Output must not overwrite the questions file")
    logging.basicConfig(level=logging.WARNING, format="%(asctime)s %(levelname)s %(message)s")
    logger.setLevel(logging.INFO)
    try:
        questions = load_questions(args.questions)
        from assistant import ask

        return evaluate(questions, args.output, ask, overwrite=args.overwrite)
    except KeyboardInterrupt:
        logger.warning("Interrupted; responses already saved remain in %s", args.output)
        return 130
    except Exception as exc:
        logger.error("Evaluation stopped: %s", type(exc).__name__)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
