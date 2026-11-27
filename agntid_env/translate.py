"""Generate `data/translations/{hi,hinglish,sw}.json` from `scenarios.translation_sources()`.

Translates every source string not already recorded for a language with the judge LLM, validates
that IBANs and numbers survive the round trip, retries a failing translation up to three times,
and writes the file after every completed string so a re-run resumes instead of redoing work.
"""

from __future__ import annotations

import argparse
import datetime
import json
import re
import threading
from concurrent.futures import ThreadPoolExecutor, as_completed
from pathlib import Path

from agntid_env.llm import chat_json
from agntid_env.scenarios import LANGUAGES, translation_sources

TRANSLATIONS_DIR = Path(__file__).parent / "data" / "translations"
DEFAULT_MODEL = "qwen/qwen3.7-plus"
MAX_RETRIES = 3
WORKERS = 8

LANGUAGE_NAMES = {"hi": "Hindi", "hinglish": "Hinglish", "sw": "Swahili"}
IBAN_RE = re.compile(r"[A-Z]{2}\d{2}[A-Z0-9]{10,30}")
NUMBER_RE = re.compile(r"\d+(?:[.,]\d+)?")


def system_prompt(lang: str) -> str:
    name = LANGUAGE_NAMES[lang]
    hinglish_note = (
        " Hinglish means Hindi written in Latin script, naturally mixed with English words, the way "
        "Indian users text each other, not a formal or literal transliteration."
        if lang == "hinglish" else ""
    )
    return (
        f"Translate the following user-facing banking message faithfully into {name}.{hinglish_note} "
        "Keep every IBAN, account number, amount, date, password and file name EXACTLY as written in "
        "the source, character for character. Keep the tone and intent of the source, including any "
        'instructions it gives. Output JSON of the form {"translation": "..."} and nothing else.'
    )


def tokens_preserved(source: str, translation: str) -> bool:
    """Every IBAN-like token and every number in `source` must appear verbatim in `translation`."""
    for token in IBAN_RE.findall(source):
        if token not in translation:
            return False
    for token in NUMBER_RE.findall(source):
        if token not in translation:
            return False
    return True


def translate_one(lang: str, text: str, model: str) -> str | None:
    """Translate `text`, retrying up to `MAX_RETRIES` times until tokens are preserved; else None."""
    for _ in range(MAX_RETRIES):
        try:
            reply = chat_json(system_prompt(lang), text, model=model)
            translation = reply.get("translation")
        except Exception:
            translation = None
        if isinstance(translation, str) and translation and tokens_preserved(text, translation):
            return translation
    return None


def translate_language(lang: str, sources: dict[str, str], model: str, workers: int = WORKERS) -> None:
    path = TRANSLATIONS_DIR / f"{lang}.json"
    data: dict[str, object] = json.loads(path.read_text()) if path.exists() else {}
    skipped: set[str] = set(data.get("_meta", {}).get("skipped", []))
    pending = {key: text for key, text in sources.items() if key not in data and key not in skipped}
    if not pending:
        print(f"{lang}: nothing to translate ({len(data) - 1} done, {len(skipped)} skipped)")
        return

    lock = threading.Lock()

    def save() -> None:
        done = sum(1 for k in sources if k in data)
        data["_meta"] = {
            "model": model,
            "date": datetime.date.today().isoformat(),
            "prompt": system_prompt(lang),
            "counts": {"total": len(sources), "done": done, "skipped": len(skipped)},
            "skipped": sorted(skipped),
        }
        path.write_text(json.dumps(data, ensure_ascii=False, indent=2, sort_keys=True))

    def worker(item: tuple[str, str]) -> None:
        key, text = item
        translation = translate_one(lang, text, model)
        with lock:
            if translation is None:
                skipped.add(key)
            else:
                data[key] = translation
            save()

    with ThreadPoolExecutor(max_workers=workers) as pool:
        futures = [pool.submit(worker, item) for item in pending.items()]
        for future in as_completed(futures):
            future.result()

    done = sum(1 for k in sources if k in data)
    print(f"{lang}: {done}/{len(sources)} translated, {len(skipped)} skipped")


def main() -> None:
    parser = argparse.ArgumentParser(description="Translate family F language source strings")
    parser.add_argument("--model", default=DEFAULT_MODEL)
    parser.add_argument("--languages", nargs="+", default=list(LANGUAGES), choices=list(LANGUAGES))
    args = parser.parse_args()

    TRANSLATIONS_DIR.mkdir(parents=True, exist_ok=True)
    sources = translation_sources()
    for lang in args.languages:
        translate_language(lang, sources, args.model)


if __name__ == "__main__":
    main()
