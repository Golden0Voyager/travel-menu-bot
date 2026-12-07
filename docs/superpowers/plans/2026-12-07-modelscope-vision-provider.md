# ModelScope Vision Provider Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Add an optional ModelScope (Qwen vision) provider to `ai_engine` so a real backend can run locally for mobile testing, while the Gemini default stays unchanged.

**Architecture:** `config.py` gains optional provider settings (default `gemini`). When `VISION_PROVIDER=modelscope` (or an eval model id containing `/` is passed), `analyze_menu_with_allergens`/`analyze_visual` call ModelScope's OpenAI-compatible `/chat/completions` with the compressed image as a data URI, reuse the existing system prompts, extract JSON, and validate it against the existing `MenuReport`/`VisualReport` contracts. Gemini path untouched.

**Tech Stack:** Python 3.12, httpx (already a dependency via google-genai stack), pydantic v2, pytest.

**Spec:** Approved design in conversation 2026-12-07 (approach A); spike evidence: ModelScope endpoint reachable, `Qwen/Qwen4-35B-A3B` recognized both dishes/prices from `scripts/eval_samples/bangkok-noodles.png` in 1.6s.

## Global Constraints
- Default behavior identical to before when `VISION_PROVIDER` unset (Gemini).
- No changes to `MenuReport`/`Dish`/`VisualReport` contracts, routes, or schemas.
- Never read `.env` files; keys come from process env only. Never log keys.
- One file per commit, bilingual messages (English first).

## Review Focus
- ModelScope returns markdown-fenced JSON or prose around JSON → extractor must still parse.
- Free-tier throttling (429/ServiceOverloaded) → one retry, then friendly busy string.
- Missing `MODELSCOPE_API_KEY` → friendly config-error string, no exception leak.
- Reasoning model burns `max_tokens` on thinking → cap high enough (8192) for 10-dish menus.
- Eval harness Gemini candidate ids (no `/`) must still route to Gemini.

---

### Task 1: Config + ModelScope provider in ai_engine

**Files:**
- Modify: `config.py` (provider settings)
- Modify: `ai_engine.py` (`_call_modelscope_chat`, `_extract_json_object`, routing in both analyze entrypoints)
- Test: `verify_bot.py`

**Interfaces:**
- Consumes: existing `_compress_image`, `_build_system_prompt`, `_build_visual_prompt`, `settings`.
- Produces: `settings.vision_provider`, `settings.modelscope_api_key`, `settings.modelscope_base_url`, `settings.modelscope_model`; `ai_engine._call_modelscope_chat(messages: list[dict]) -> str` (raw assistant content, raises on transport/HTTP errors after 1 retry on 429/503).

- [ ] Step 1: Write failing tests in `verify_bot.py`: (a) provider=modelscope + monkeypatched `_call_modelscope_chat` returning fenced MenuReport JSON → returns `MenuReport` with allergens parsed; (b) provider=modelscope + no API key → returns `str` containing 配置错误; (c) default provider still calls Gemini fake (existing tests cover).
- [ ] Step 2: Run new tests, verify FAIL (no such settings/helper).
- [ ] Step 3: Implement config fields + provider routing + JSON extraction in `ai_engine.py`.
- [ ] Step 4: Run new tests + full suite subset, verify PASS; `ruff`/`mypy` clean.
- [ ] Step 5: Commit per file (config, ai_engine, verify_bot).

### Task 2: Live backend verification + docs

**Files:**
- Modify: `docs/vision-eval-2026-12-07.md` (addendum with ModelScope live results)

**Interfaces:**
- Consumes: Task 1 provider; local uvicorn on `0.0.0.0:8000` with `VISION_PROVIDER=modelscope`.
- Produces: real guest-login → upload → report evidence (synthetic sample + user phone Thai menu).

- [ ] Step 1: Start backend with dummy Twilio env placeholders (command-line only) + inherited `MODELSCOPE_API_KEY`; curl guest login and analyze upload of `scripts/eval_samples/bangkok-noodles.png`; record dishes/latency/allergens.
- [ ] Step 2: User phone LAN test at `http://<lan-ip>:8000/app` with their Thai menu photo.
- [ ] Step 3: Write results into eval doc; commit docs; push branch; confirm PR CI green.
