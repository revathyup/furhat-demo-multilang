# Furhat Bilingual Two-User Demo

Standalone demo project for Furhat mediating between two people in different languages.

## What this does

- Furhat attends user A
- User A speaks in language A (typed mode or live mic mode)
- Script translates to language B and Furhat speaks to user B
- Furhat attends user B
- User B replies in language B (typed mode or live mic mode)
- Script translates back to language A and Furhat speaks to user A

This keeps the demo reliable and fast to run.

## 1) Setup

Use Python 3.10+.

Install dependencies:

```powershell
pip install websocket-client sounddevice numpy pyzmq
```

If you want real translation with OpenAI:

```powershell
setx OPENAI_API_KEY "your_api_key_here"
```

Then open a new terminal after `setx`.

## 2) Run (speaker-aware with Furhat camera + listen)

**Default:** languages come **only** from **`--lang-a` and `--lang-b`** (no spoken language detection for the pair).

```powershell
python furhat_bilingual_demo.py --robot-ip 192.168.1.108 --lang-a en --lang-b de --turns 4 --input-mode furhat_listen --users-timeout-sec 40
```

**Optional:** after intro, user A and B each say their language name, then Furhat nods to start:

```powershell
python furhat_bilingual_demo.py --robot-ip 192.168.1.108 --lang-a en --lang-b de --turns 4 --input-mode furhat_listen --language-prefs --users-timeout-sec 40
```

**Advanced:** infer languages from one short sentence each (fragile):

```powershell
python furhat_bilingual_demo.py --robot-ip 192.168.1.108 --lang-a en --lang-b de --turns 4 --input-mode furhat_listen --auto-any-language --users-timeout-sec 40
```

In `furhat_listen` mode the order is: **speak greeting** → **detect two speakers** → optional **`--language-prefs`** (say language names) → **nod** → main loop (alternate turns with gaze).

## 3) Run (audio endpoint capture mode)

```powershell
python furhat_bilingual_demo.py --robot-ip 192.168.1.108 --audio-endpoint tcp://192.168.1.108:3001 --lang-a en --lang-b sv --turns 4 --input-mode furhat_stream --record-sec 5
```

If your Furhat audio feed port differs, replace `3001` with your configured audio port.

To verify and pick the ReSpeaker device explicitly:

```powershell
python furhat_bilingual_demo.py --robot-ip 192.168.1.108 --input-mode mic --list-devices
python furhat_bilingual_demo.py --robot-ip 192.168.1.108 --lang-a en --lang-b es --input-mode mic --input-device "ReSpeaker"
```

If your Furhat needs API auth:

```powershell
python furhat_bilingual_demo.py --robot-ip 192.168.1.108 --api-key YOUR_FURHAT_KEY --audio-endpoint tcp://192.168.1.108:3001 --lang-a en --lang-b es --turns 2 --input-mode furhat_stream --record-sec 5
```

## 4) Typed mode (backup)

If you want to type utterances manually:

```powershell
python furhat_bilingual_demo.py --robot-ip 192.168.1.108 --lang-a en --lang-b es --input-mode typed
```

## 5) No API key yet? Use mock translation

This mode still demonstrates attention switching and bilingual flow:

```powershell
python furhat_bilingual_demo.py --robot-ip 192.168.1.108 --lang-a en --lang-b es --translator mock
```

## Useful flags

- `--lang-a` and `--lang-b` set both user languages (`en`, `es`, `fr`, `de`, `hi`, etc.)
- `--language-prefs` optional spoken language names after intro, then nod
- `--x-a` and `--x-b` adjust where Furhat attends for each user
- `--turns` controls how many full A->B->A cycles to run
- `--turn-mode language_auto` detects speaker by language each utterance (default)
- `--turn-mode fixed` keeps classic strict A then B cycle
- `--openai-model` sets the translation model (default `gpt-4.1-mini`)
- `--input-mode furhat_listen` uses Furhat camera users and onboard listening
- default routing in `furhat_listen` is **alternate** (A speaks, then B, then A…) so attention and translation stay aligned; use `--routing language` for old “guess speaker from text” behavior
- `--post-speak-wait-sec` adds quiet time after Furhat speaks before listening again (reduces picking up robot audio)
- automatic voice language switching is on by default (Furhat picks target-language accent per response)
- `--no-auto-voice-switch` disables automatic voice/language switching
- `--input-mode furhat_stream` captures from Furhat audio ZMQ endpoint
- `--audio-endpoint` sets Furhat audio endpoint (example `tcp://192.168.1.108:3001`)
- `--input-mode mic` records and transcribes user speech with OpenAI STT
- `--record-sec` sets per-turn recording duration (default 5 seconds)
- `--stt-model` sets transcription model (default `whisper-1`)

## Demo tip

Place user A to Furhat's front-right and user B to front-left. If attention looks swapped, swap `--x-a` and `--x-b`.
