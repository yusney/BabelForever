# Fase 2 · Traducción

Objective: PRD.md Fase 2 — the program captures, filters and translates whispers and shows them in its window, in under 3 s. Linux only for now.
Branch: `feat/fase2-traduccion` (from `feat/fase1-protocolo`) · Delivery: ask-on-risk (forecast ~650 authored lines) · Runners: `python3 -m unittest discover -s tests/python`, `nvim -l tests/lua/test_protocol.lua`.

## Specs

- **S1 Engine.** A single API (L5): Groq, OpenAI-compatible `POST https://api.groq.com/openai/v1/chat/completions` with the user's key, the fastest available model (chosen by measuring with the key), JSON answer with source language and translation, temperature 0, timeout 5 s. No fallback engines: a failure (HTTP error, 429, timeout, bad JSON, unexpected exception) shows the message untranslated with the reason, and translation keeps running. Decided by the user: "API con clave gratis" (L2), "dejemos una sola api" / "la aque sea mas rapida" (L5).
- **S2 Key handling.** Key from env `BABELFOREVER_API_KEY` or from `config.toml` (`[api] key`). The config file is created with mode 600. The key never appears in output, logs, errors, `repr`, or the repository. Without a key the API engine is skipped.
- **S3 Config.** `~/.config/babelforever/config.toml` (Windows: `%APPDATA%\babelforever\config.toml`): own language `es`, others `en`, API base URL/model/key, timeout, requests per minute. Unknown keys (such as an old `engines` line) are ignored. Missing file → defaults. `python3 -m babelforever crear-config` writes a commented template (mode 600) if none exists.
- **S4 Filters and preservation.** Skip empty text and text with only numbers, punctuation or emoji. If the engine reports the source is already the own language, show the original untranslated. WoW links and colour codes (`|c…|r`, `|H…|h…|h`) are kept verbatim, never translated. WoW slang (LFG, LFM, WTS, WTB, tank, heals, dps, ty, np, brb, afk) is expanded before translating.
- **S5 Cache and rate limit.** Repeated texts come from an in-memory cache without calling any engine. A per-minute request limit (default 30, the Groq free-tier figure) is enforced across engines; over the limit, the message waits rather than being dropped.
- **S6 Window.** `python3 -m babelforever` (or `ventana`) opens a Tkinter window in Spanish: the latest messages with time, channel, sender, original and translation, the engine used, latency, and the last error. Capture and translation run off the UI thread. `escuchar` keeps the terminal mode and now prints the translation too.
- **S7 Diagnostic.** `python3 -m babelforever probar-motor "<texto>"` translates a sample and prints model, result and latency (never the key); `--modelo X` (repeatable) compares models; `--modelos` lists the models the key can use.
- **Acceptance (PRD, verbatim):** un susurro real en inglés aparece traducido en la ventana en menos de 3 s, en Linux y en Windows. Windows pending (L3).

## Tasks

| ID | Specs | Route | Status | Evidence |
| --- | --- | --- | --- | --- |
| T1 | S2, S3 | inline | done | 2af232e · RED: module missing · GREEN: 7 config tests |
| T2 | S1, S4, S5 | inline | done | ad5746d · RED: module missing · GREEN: 44 tests; found invalid-answer tests passing for the wrong reason (bad URL), fixed |
| T3 | S6, S7 | inline | done | 9ac2bde · 47 Python tests + 28 Lua checks; probar-motor live: api skipped (no key), google HTTP 429, mymemory 1007 ms; window smoke run 4 s without errors; crear-config mode 600 |
| T4 | acceptance in game + live key | inline (user creates key) | done (Linux) | see L9 |

Risk: item 2 (credential handling, S2) → independent verifier on the key handling after its checks.

## Log

- L1 (2026-12-15, user, verbatim): "solo trengo linux a hora si que sigamos"
- L2 (2026-12-15): Live probe: Google gtx returns 302 to google.com/sorry and HTTP 429 from the user's IP (curl, browser UA, urllib, clients5 endpoint). MyMemory answers but translated "hello friend" as "hola amigo buenas noches". Ollama 0.32.15 installed with no models; RTX 4060 8 GB with 4.3 GB used by the game. User chose, verbatim: "API con clave gratis".
- L3: Groq and Gemini both expose OpenAI-compatible chat completions, so one engine covers both; Groq default. Free-tier limits per third-party sources ~30 RPM and ~1000 requests/day per model; to verify on the user's account. Windows acceptance deferred: user only has Linux now.
- L4: Independent verifier launched on key handling (Risk item 2). Real config created at ~/.config/babelforever/config.toml (mode 600, empty key); waiting for the user's Groq key.
- L5 (2026-12-15, user, verbatim): "dejemos una sola api" · "la aque sea mas rapida". Removed Google, MyMemory and the Gemini option; Groq is the only engine. The fastest Groq model is chosen by measuring with the user's key (`probar-motor --modelos`, then `--modelo` comparisons).
- L6: Independent verifier on key handling: no blockers; key absent from repr/str, errors, CLI output and git history; file 600 under umask 000. Fixed in one batch (2e90697) with regression tests: unusual network errors (IncompleteRead, SSL, InvalidURL) no longer kill the translate thread; bad config values raise ConfigError; dangling symlink refused; config dir 0700; `config.toml` in .gitignore. Not done (optional): key reachable via dataclasses.asdict/vars; warning for http:// base_url.
- L7: Key works (config mode 600). Models on the user's key: llama-3.3-70b-versatile is NOT available. Live comparison (raw engine, 4 WoW phrases): qwen/qwen3.8-27b 170-239 ms, openai/gpt-oss-20b 439-731 ms, openai/gpt-oss-120b 366-784 ms; all detect Spanish input as es→es. Default model set to qwen/qwen3.8-27b in code and in the user's config (model line only).
- L8 (2026-12-15, user, verbatim): "utilisa el mas barato" · "deja uno ya despues se ajusta el modelo segimos". qwen/qwen3.8-27b costs ~$0.80/$4.00 per M tokens (preview) vs gpt-oss-20b ~$0.075/$0.30. Measured gpt-oss-20b: reasoning_effort low gives the same translation in ~420 ms with 67 output tokens vs 201 by default. Default: openai/gpt-oss-20b + reasoning_effort = "low" (configurable). qwen returned 429 after repeated tests.
- L9 (2026-12-15): Acceptance on Linux. Whisper "Hey, are you coming to the dungeon?" → "Hola, ¿vas a ir a la mazmorra?". Acceptance found a bug: the status bar was pushed out of the window (Text packed first with a requested height taller than the window); fixed by packing the status bar first and giving the Text height=1. Second whisper "need 1 more heals for SM, ty," → "necesito 1 sanador más para SM, gracias", status bar "Motor: api · 516 ms" (capture → translation), under the 3 s target. Windows acceptance pending.
