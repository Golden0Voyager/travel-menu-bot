# H5 Trilingual Ordering Phrase Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Turn H5 ordering phrases into local-language + English + Chinese cards with a trilingual allergy alert.

**Architecture:** `services/phrase_generator.py` calls Gemini with a JSON schema and returns a structured `PhraseResult`; the mobile router maps it to extended `OrderPhraseResponse` (keeping `phrase_text`); `web/index.html` renders the structured rows with localized language labels.

**Tech Stack:** FastAPI, Pydantic, google-genai async client, vanilla JS.

**Spec:** `docs/superpowers/specs/2026-12-23-h5-trilingual-phrase-design.md`

## Global Constraints

- Do not change DB schema or break `phrase_text`.
- Allergen information must be present in every dish phrase and allergy card.
- No new i18n keys; use existing `web/i18n.js` language names.
- Python tests via `../../.venv/bin/pytest verify_bot.py`, lint via `../../.venv/bin/ruff check .`.

## Review Focus

- Gemini returns malformed JSON / markdown fence → fallback friendly message, no 500.
- No allergens configured → phrase still coherent.
- Local language unknown / Latin dish name in Thailand → inference via destination country.
- `i18n.js` missing → H5 renders without throwing and labels remain readable.
- Old Flutter clients reading only `phrase_text` get both local and English/Chinese text.

---

### Task 1: Structured Gemini phrase generator

**Files:**
- Modify: `services/phrase_generator.py`
- Test: `verify_bot.py`

**Interfaces:**
- Produces: `PhraseBlock(local_text, transliteration, english_text, chinese_text)`, `PhraseItem(original_name, local_text, transliteration, english_text, chinese_text)`, `PhraseResult(local_language_code, local_language_name, items: list[PhraseItem], allergy_card: PhraseBlock | None, phrase_text: str)`, `async def generate_ordering_phrases(dish_names, allergens, user_lang="zh", dish_translations=None, destination_country=None) -> PhraseResult`, `_build_phrase_prompt(...)`, `_parse_phrase_response(text, dish_names) -> ...`, `_render_phrase_text(result) -> str`.

- [ ] Add tests for prompt contents, JSON parsing (including fenced JSON), 429/config error fallback, and `phrase_text` composition.
- [ ] Implement async Gemini call with `response_mime_type="application/json"`, JSON schema, error handling, fallback message on failure.
- [ ] Run focused tests.

### Task 2: API schema + router

**Files:**
- Modify: `models/schemas.py`, `routers/mobile.py`
- Test: `verify_bot.py`

**Interfaces:**
- Consumes `generate_ordering_phrases` from Task 1.
- Produces: `OrderPhraseResponse` with `phrase_text`, `items`, `allergy_card`, `local_language_code`, `local_language_name`; route passes dish original/translated names, allergens, user destination_country.

- [ ] Add router test asserting structured fields and local language; update existing mock to AsyncMock.
- [ ] Implement schema + router changes.
- [ ] Run focused tests.

### Task 3: H5 trilingual rendering

**Files:**
- Modify: `web/index.html`
- Test: `scripts/dom-test-i18n.mjs` (or new `/tmp` Node snippet integrated into existing harness)

**Interfaces:**
- Consumes API response `items`, `allergy_card`, `phrase_text`.
- Produces: `renderPhrase(data)` inside H5 script; `.phrase` card rows labelled with language names from `TMB_I18N.languages` / fallback; legacy `phrase_text` fallback uses pre-wrap.

- [ ] Add DOM test with mocked structured response asserting local/English/Chinese text and allergy card appear.
- [ ] Implement renderer + CSS.
- [ ] Run Node harnesses.
