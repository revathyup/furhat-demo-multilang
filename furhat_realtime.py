"""Furhat Realtime WebSocket API helpers: attention, speak, listen, user tracking."""

from __future__ import annotations

import json
import re
import time


def ws_url(robot_ip: str) -> str:
    value = robot_ip.strip()
    value = re.sub(r"^(ws://|wss://|http://|https://)", "", value).strip().strip("/")
    if ":" in value:
        return f"ws://{value}/v1/events"
    return f"ws://{value}:9000/v1/events"


def send_event(ws, payload: dict) -> None:
    ws.send(json.dumps(payload))


def attend_location(ws, x: float, z: float = 1.0) -> None:
    send_event(
        ws,
        {
            "type": "request.attend.location",
            "x": x,
            "y": 0.0,
            "z": z,
            "slack_yaw": 180,
            "slack_pitch": 180,
            "slack_timeout": -1,
            "speed": "medium",
        },
    )


def attend_user(ws, user_id: str) -> None:
    send_event(ws, {"type": "request.attend.user", "user_id": user_id})


def speak(ws, text: str) -> None:
    send_event(ws, {"type": "request.speak.text", "text": text, "abort": True})


def nod_go_signal(ws) -> None:
    send_event(
        ws,
        {
            "type": "request.gesture.start",
            "name": "Nod",
            "intensity": 1.0,
            "duration": 1.0,
            "monitor": False,
        },
    )
    time.sleep(1.0)


def lang_to_furhat_locale(code: str) -> str:
    mapping = {
        "en": "en-US",
        "sv": "sv-SE",
        "es": "es-ES",
        "de": "de-DE",
        "fr": "fr-FR",
        "it": "it-IT",
        "pt": "pt-PT",
        "hi": "hi-IN",
    }
    return mapping.get(code.lower(), f"{code.lower()}-{code.upper()}")


def set_voice_for_language(ws, lang_code: str) -> None:
    send_event(
        ws,
        {
            "type": "request.voice.config",
            "language": lang_to_furhat_locale(lang_code),
            "input_language": False,
        },
    )


def parse_ws_message(raw_msg: str) -> dict:
    try:
        parsed = json.loads(raw_msg)
        if isinstance(parsed, dict):
            return parsed
    except Exception:
        pass
    return {}


def wait_for_speak_end(ws, timeout_sec: float = 15.0) -> None:
    deadline = time.monotonic() + timeout_sec
    while time.monotonic() < deadline:
        ws.settimeout(max(deadline - time.monotonic(), 0.1))
        msg = parse_ws_message(ws.recv())
        if msg.get("type") == "response.speak.end":
            return


def listen_stop(ws) -> None:
    send_event(ws, {"type": "request.listen.stop"})


def get_two_users(ws, timeout_sec: float) -> list[dict]:
    send_event(ws, {"type": "request.users.start"})
    deadline = time.monotonic() + timeout_sec
    latest: list[dict] = []
    while time.monotonic() < deadline:
        send_event(ws, {"type": "request.users.once"})
        ws.settimeout(1.0)
        try:
            msg = parse_ws_message(ws.recv())
        except Exception:
            continue
        if msg.get("type") == "response.users.data":
            users = msg.get("users", [])
            if isinstance(users, list):
                latest = [u for u in users if isinstance(u, dict)]
                if len(latest) >= 2:
                    return latest[:2]
    return latest[:2]


def _uid_from_hear(msg: dict) -> str | None:
    for key in ("user_id", "speaker_id", "source_user_id", "attended_user_id"):
        raw = msg.get(key)
        if raw is None:
            continue
        s = str(raw).strip()
        if s and s.lower() != "closest":
            return s
    return None


def listen_once_furhat(
    ws,
    lang_a: str | None,
    lang_b: str | None,
    timeout_sec: float,
    *,
    no_speech_timeout: float,
    end_speech_timeout: float,
) -> tuple[str, str | None]:
    listen_stop(ws)
    time.sleep(0.05)
    cfg: dict = {"type": "request.listen.config"}
    if lang_a and lang_b:
        cfg["languages"] = [lang_to_furhat_locale(lang_a), lang_to_furhat_locale(lang_b)]
    send_event(ws, cfg)
    send_event(
        ws,
        {
            "type": "request.listen.start",
            "partial": False,
            "concat": True,
            "stop_no_speech": True,
            "stop_robot_start": True,
            "stop_user_end": True,
            "resume_robot_end": False,
            "no_speech_timeout": float(no_speech_timeout),
            "end_speech_timeout": float(end_speech_timeout),
        },
    )
    deadline = time.monotonic() + timeout_sec
    try:
        while time.monotonic() < deadline:
            ws.settimeout(max(deadline - time.monotonic(), 0.1))
            msg = parse_ws_message(ws.recv())
            if msg.get("type") == "response.hear.end":
                text = str(msg.get("text", "")).strip()
                attrib = _uid_from_hear(msg)
                if text:
                    return text, attrib
            if msg.get("type") == "response.listen.end" and msg.get("cause") == "silence_timeout":
                return "", None
        return "", None
    finally:
        listen_stop(ws)


def pick_listen_uid(last_uid: str | None, ua: str, ub: str) -> str | None:
    """Gaze hint before listening: alternate expected speaker (reply ping-pong)."""
    if not ua and not ub:
        return None
    if not ua:
        return ub or None
    if not ub:
        return ua
    if last_uid is None:
        return ua
    return ub if last_uid == ua else ua
