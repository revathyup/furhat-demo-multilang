#!/usr/bin/env python3
"""Entry point: intro → lock users → nod → listen / translate loop.

  - furhat_realtime.py — WebSocket, gaze, speak, Furhat listen (onboard ASR)
  - bilingual_openai.py — OpenAI classify + translate only (no PC/STT)
"""

from __future__ import annotations

import argparse
import os
import re
import time

import bilingual_openai as ai
import furhat_realtime as fh


def parse_args() -> argparse.Namespace:
    p = argparse.ArgumentParser(description="Furhat two-person live translation (listen on robot, translate via OpenAI).")
    p.add_argument("--robot-ip", required=True, help="Furhat IP, e.g. 192.168.1.108")
    p.add_argument("--api-key", default="", help="Optional Furhat realtime API key")
    p.add_argument("--lang-a", default="en", help="ISO language code for camera user A (first detected)")
    p.add_argument("--lang-b", default="es", help="ISO language code for camera user B (second detected)")
    p.add_argument("--turns", type=int, default=4, help="Conversation length: this many back-and-forth chunks (×2 utterances)")
    p.add_argument("--translator", choices=["openai", "mock"], default="openai")
    p.add_argument("--openai-model", default="gpt-4.1-mini", help="OpenAI model for translation / classification")
    p.add_argument(
        "--input-mode",
        choices=["furhat_listen", "typed"],
        default="furhat_listen",
        help="furhat_listen = onboard ASR; typed = you type transcript for testing",
    )
    p.add_argument("--no-auto-voice-switch", action="store_true", help="Keep one voice; target language may sound less native")
    p.add_argument("--x-a", type=float, default=0.25)
    p.add_argument("--x-b", type=float, default=-0.25)
    p.add_argument("--z", type=float, default=1.0)
    p.add_argument("--users-timeout-sec", type=float, default=40.0)
    p.add_argument("--pause-sec", type=float, default=0.35)
    p.add_argument("--post-speak-wait-sec", type=float, default=0.45)
    p.add_argument("--silence-listen-sec", type=float, default=6.0, help="Max silence before end-of-utterance (furhat listen)")
    return p.parse_args()


def main() -> int:
    args = parse_args()

    try:
        import websocket  # type: ignore
    except ImportError:
        print("pip install websocket-client")
        return 1

    url = fh.ws_url(args.robot_ip)
    host = re.sub(r":.*$", "", re.sub(r"^(ws://|wss://)", "", url)).strip("/")
    os.environ["NO_PROXY"] = host
    os.environ["no_proxy"] = host

    print(f"Connecting {url}")
    try:
        ws = websocket.create_connection(
            url,
            timeout=10,
            http_no_proxy=[host, "localhost", "127.0.0.1"],
            http_proxy_host=None,
            http_proxy_port=None,
        )
    except Exception as e:
        print(f"Connect failed: {e}")
        return 1

    lang_a = args.lang_a.lower()
    lang_b = args.lang_b.lower()

    try:
        if args.api_key:
            fh.send_event(ws, {"type": "request.auth", "key": args.api_key})
            _ = ws.recv()

        user_a_id = ""
        user_b_id = ""

        fh.attend_location(ws, args.x_a, args.z)
        fh.set_voice_for_language(ws, lang_a)
        time.sleep(0.2)
        fh.speak(ws, "Hello!")
        fh.wait_for_speak_end(ws, timeout_sec=30.0)
        time.sleep(max(args.post_speak_wait_sec, 0.2))

        if args.input_mode == "furhat_listen":
            print("Finding two people…")
            users = fh.get_two_users(ws, timeout_sec=max(args.users_timeout_sec, 5.0))
            if len(users) >= 2:
                user_a_id = str(users[0].get("id", "")).strip()
                user_b_id = str(users[1].get("id", "")).strip()
            if user_a_id and user_b_id:
                print(f"Users locked: A={user_a_id} ({lang_a}), B={user_b_id} ({lang_b}).")
            else:
                print("Could not lock two IDs — using gaze positions only.")
            fh.nod_go_signal(ws)
            time.sleep(max(args.post_speak_wait_sec, 0.25))

        max_ut = max(args.turns, 1) * 2
        last_speaker_uid: str | None = None

        print(f"\nConversation: up to {max_ut} utterances. Ctrl+C to stop.\n")

        for n in range(1, max_ut + 1):
            print(f"— {n}/{max_ut} —")

            text = ""
            hear_attrib: str | None = None

            if args.input_mode == "furhat_listen":
                listen_uid = fh.pick_listen_uid(last_speaker_uid, user_a_id, user_b_id)
                if listen_uid:
                    fh.attend_user(ws, listen_uid)
                elif n % 2 == 1:
                    fh.attend_location(ws, args.x_a, args.z)
                else:
                    fh.attend_location(ws, args.x_b, args.z)
                time.sleep(0.15)

                text, hear_attrib = fh.listen_once_furhat(
                    ws,
                    lang_a,
                    lang_b,
                    timeout_sec=max(args.silence_listen_sec + 18.0, 24.0),
                    no_speech_timeout=max(4.0, args.silence_listen_sec),
                    end_speech_timeout=min(1.3, max(0.75, args.silence_listen_sec * 0.18)),
                )
                if text:
                    extra = f" [{hear_attrib}]" if hear_attrib else ""
                    print(f"Heard: {text}{extra}")
                else:
                    print("(silence — waiting for next turn)")
                    continue

                if (
                    user_a_id
                    and user_b_id
                    and hear_attrib
                    and hear_attrib not in (user_a_id, user_b_id)
                ):
                    print("Ignored: speech not attributed to locked users.")
                    continue
            else:
                text = ai.read_typed("Speak")
                if not text:
                    print("(empty)")
                    continue

            speaker_is_a, translated = ai.classify_and_translate(
                text, lang_a, lang_b, args.translator, args.openai_model, turn_idx=n
            )

            tgt_lang = lang_b if speaker_is_a else lang_a
            src_lang = lang_a if speaker_is_a else lang_b
            print(f"Speaker {'A' if speaker_is_a else 'B'} ({src_lang}) → listener ({tgt_lang})")

            listener_uid = user_b_id if speaker_is_a else user_a_id
            if listener_uid:
                fh.attend_user(ws, listener_uid)
            elif speaker_is_a:
                fh.attend_location(ws, args.x_b, args.z)
            else:
                fh.attend_location(ws, args.x_a, args.z)

            if not args.no_auto_voice_switch:
                fh.set_voice_for_language(ws, tgt_lang)
            fh.speak(ws, translated)
            fh.wait_for_speak_end(ws, timeout_sec=25.0)
            time.sleep(max(args.pause_sec, 0.1))

            if hear_attrib == user_a_id and user_a_id:
                last_speaker_uid = user_a_id
            elif hear_attrib == user_b_id and user_b_id:
                last_speaker_uid = user_b_id
            elif user_a_id and user_b_id:
                last_speaker_uid = user_a_id if speaker_is_a else user_b_id
            elif hear_attrib:
                last_speaker_uid = hear_attrib

        if args.input_mode == "furhat_listen":
            fh.send_event(ws, {"type": "request.users.stop"})
        fh.attend_location(ws, 0.0, args.z)
        fh.set_voice_for_language(ws, lang_a)
        fh.speak(ws, "Thank you.")
        fh.wait_for_speak_end(ws, timeout_sec=15.0)
        print("\nDone.")
        return 0

    except KeyboardInterrupt:
        print("\nStopped.")
        return 0
    except Exception as e:
        print(f"Error: {e}")
        return 1
    finally:
        try:
            ws.close()
        except Exception:
            pass


if __name__ == "__main__":
    raise SystemExit(main())
