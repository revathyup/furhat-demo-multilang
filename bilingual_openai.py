"""OpenAI: classify utterance between two languages and translate (Responses API only — no Whisper/STT)."""

from __future__ import annotations

import json
import os
import re
import urllib.request

DEFAULT_LANG_NAME = {
    "en": "English",
    "es": "Spanish",
    "fr": "French",
    "de": "German",
    "it": "Italian",
    "pt": "Portuguese",
    "hi": "Hindi",
    "sv": "Swedish",
    "ar": "Arabic",
    "zh": "Chinese",
    "ja": "Japanese",
    "ko": "Korean",
}


def lang_name(code: str) -> str:
    return DEFAULT_LANG_NAME.get(code.lower(), code)


def read_typed(prompt: str) -> str:
    """Operator types what was said (testing without Furhat listen)."""
    return input(f"{prompt}: ").strip()


def _openai_collect(payload: dict) -> str:
    chunks: list[str] = []
    for item in payload.get("output", []):
        for content in item.get("content", []):
            if content.get("type") == "output_text":
                chunks.append(content.get("text", ""))
    return " ".join(part.strip() for part in chunks if part.strip()).strip()


def _parse_json_obj(raw: str) -> dict:
    s = raw.strip()
    if s.startswith("```"):
        s = re.sub(r"^```(?:json)?\s*", "", s, flags=re.IGNORECASE)
        s = re.sub(r"\s*```\s*$", "", s)
    data = json.loads(s)
    if not isinstance(data, dict):
        raise RuntimeError("Expected JSON object")
    return data


def translate_openai(text: str, source_lang: str, target_lang: str, model: str) -> str:
    api_key = os.getenv("OPENAI_API_KEY", "").strip()
    if not api_key:
        raise RuntimeError("OPENAI_API_KEY is missing")
    prompt = (
        f"Translate live dialogue from {lang_name(source_lang)} to {lang_name(target_lang)}. "
        "Natural spoken style—what a fluent speaker would say. Names and numbers unchanged. "
        "Return only the translation."
    )
    body = {
        "model": model,
        "input": [
            {"role": "system", "content": [{"type": "input_text", "text": prompt}]},
            {"role": "user", "content": [{"type": "input_text", "text": text}]},
        ],
    }
    req = urllib.request.Request(
        "https://api.openai.com/v1/responses",
        data=json.dumps(body).encode("utf-8"),
        headers={"Authorization": f"Bearer {api_key}", "Content-Type": "application/json"},
        method="POST",
    )
    with urllib.request.urlopen(req, timeout=45) as response:
        payload = json.loads(response.read().decode("utf-8"))
    out = _openai_collect(payload)
    if not out:
        raise RuntimeError("Empty translation")
    return out


def detect_language_openai(text: str, candidates: list[str], model: str) -> str:
    api_key = os.getenv("OPENAI_API_KEY", "").strip()
    if not api_key:
        raise RuntimeError("OPENAI_API_KEY is missing")
    allowed = ", ".join(candidates)
    body = {
        "model": model,
        "input": [
            {
                "role": "system",
                "content": [
                    {"type": "input_text", "text": f"Which language is this? Reply with exactly one code from: {allowed}. Only the code."}
                ],
            },
            {"role": "user", "content": [{"type": "input_text", "text": text}]},
        ],
    }
    req = urllib.request.Request(
        "https://api.openai.com/v1/responses",
        data=json.dumps(body).encode("utf-8"),
        headers={"Authorization": f"Bearer {api_key}", "Content-Type": "application/json"},
        method="POST",
    )
    with urllib.request.urlopen(req, timeout=30) as response:
        payload = json.loads(response.read().decode("utf-8"))
    code = _openai_collect(payload).lower()
    code = re.sub(r"[^a-z\-]", "", code)
    if code not in candidates:
        raise RuntimeError(f"Bad language code: {code!r}")
    return code


def detect_translate_pair_openai(text: str, lang_a: str, lang_b: str, model: str) -> tuple[str, str]:
    api_key = os.getenv("OPENAI_API_KEY", "").strip()
    if not api_key:
        raise RuntimeError("OPENAI_API_KEY is missing")
    la, lb = lang_a.lower(), lang_b.lower()
    system = (
        f'Languages "{la}" ({lang_name(la)}) and "{lb}" ({lang_name(lb)}). '
        f'source_lang must be exactly "{la}" or "{lb}". Translate into the other language (spoken, natural). '
        "Reply with JSON only: an object with keys source_lang and translation."
    )
    body = {
        "model": model,
        "input": [
            {"role": "system", "content": [{"type": "input_text", "text": system}]},
            {"role": "user", "content": [{"type": "input_text", "text": text}]},
        ],
    }
    req = urllib.request.Request(
        "https://api.openai.com/v1/responses",
        data=json.dumps(body).encode("utf-8"),
        headers={"Authorization": f"Bearer {api_key}", "Content-Type": "application/json"},
        method="POST",
    )
    with urllib.request.urlopen(req, timeout=45) as response:
        payload = json.loads(response.read().decode("utf-8"))
    raw = _openai_collect(payload)
    data = _parse_json_obj(raw)
    src = str(data.get("source_lang", "")).strip().lower()
    src = re.sub(r"[^a-z\-]", "", src).split("-")[0] if src else ""
    if src not in (la, lb):
        raise RuntimeError(f"Bad source_lang in JSON: {data!r}")
    trans = str(data.get("translation", "")).strip()
    if not trans:
        raise RuntimeError("Missing translation in JSON")
    return src, trans


def translate(text: str, src: str, tgt: str, translator: str, model: str) -> str:
    if translator == "mock":
        return f"[{tgt}] {text}"
    return translate_openai(text, src, tgt, model)


def classify_and_translate(
    text: str,
    lang_a: str,
    lang_b: str,
    translator: str,
    model: str,
    *,
    turn_idx: int = 0,
) -> tuple[bool, str]:
    """Returns (utterance_is_lang_a, translated_text)."""
    la, lb = lang_a.lower(), lang_b.lower()
    if translator == "mock" and not os.getenv("OPENAI_API_KEY", "").strip():
        speaker_a = turn_idx % 2 == 1
        src, tgt = (la, lb) if speaker_a else (lb, la)
        return speaker_a, translate(text, src, tgt, translator, model)
    if translator == "mock":
        sl = detect_language_openai(text, [la, lb], model)
        speaker_a = sl == la
        tgt = lb if speaker_a else la
        src = la if speaker_a else lb
        return speaker_a, translate(text, src, tgt, translator, model)
    try:
        src_lang, out = detect_translate_pair_openai(text, la, lb, model)
        return src_lang == la, out
    except Exception:
        sl = detect_language_openai(text, [la, lb], model)
        speaker_a = sl == la
        tgt = lb if speaker_a else la
        src = la if speaker_a else lb
        return speaker_a, translate(text, src, tgt, translator, model)
