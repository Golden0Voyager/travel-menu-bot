# HANDOFF — travel-menu-bot

## Current State
- License: Apache-2.0 (`LICENSE`); security policy in `SECURITY.md`; README rewritten for multi-provider + H5.
- Main runtime: single FastAPI process using `BackgroundTasks` for async image analysis (no Redis required for H5/WhatsApp default paths).
- Quality gate: `pyproject.toml` sets `branch = true`, `fail_under = 100`, and `[tool.coverage.run].omit` excludes test files, `tests/`, `scripts/`, `.smoke/` at trace time.
  Product code is at **100% line and 100% branch coverage**. CI enforces `ruff` → `mypy` → `bandit` (advisory) → `uv audit` (hard gate) → `pytest --cov` → `coverage report`.
- Security posture:
  - `gemini_api_key` is optional (`None` default); shared `genai.Client` uses a placeholder init string and Gemini call paths short-circuit/fail over when no key is configured.
  - `JWT_SECRET` required at call time; `ADMIN_JWT_SECRET` required and must differ from `JWT_SECRET`. CORS defaults to localhost-only unless `CORS_ORIGINS` is set.
  - All dynamic SQL column assignments use whitelist filtering (`_ALLOWED_USER_PROFILE_COLUMNS` and explicit `allowed` sets).

## Model & Routing Decisions (measured)
- Default visual fallback chain (when keys configured): `ModelScope deepseek-ai/DeepSeek-V4.1-Flash-1017` → `SenseNova sensenova-6.9-flash` → `ModelScope Qwen/Qwen4-35B-A3B` → `Gemini gemini-3-flash-preview`.
  - When user manually picks a model/provider in H5, that choice is placed first (deduplicated).
  - `MODELSCOPE_ENABLE_THINKING` default `True` (standard full thinking on server).
- SenseNova:
  - Default `sensenova-6.9-flash` (`max_tokens=32768`): 4-sample test 4/4 OK, 100% dish names, 95.8% allergen recall, avg ~18.8s, zero 429s.
  - Whitelist keeps `sensenova-6.9-flash`, `sensenova-6.8-flash-lite`, `sensenova-6.8-flash`; dropdown exposes 6.9. `deepseek-flash` had 50% TPM 429; `u1.6-lite`/`decision` 404; `kimi-k3`/`glm-5.3` text-only.
- ModelScope model quirks:
  - `_modelscope_max_tokens()` maps per model (Qwen3.8 max 131072; 262144 overflows some GLM context windows; unknown defaults 32768).
  - `Qwen3.5-397B` etc. return 400 `has no provider supported`; `:auto` 409 (needs BYOK); `1214` vision consistently 429 `ServiceOverloaded` — excluded from dropdown.
- Thinking mode (`thinking` parameter: `str | None`, `"off"` / `"light"` / `"on"`, ModelScope only):
  - `off`: `chat_template_kwargs={"enable_thinking": False}`, `max_tokens=32768`, `temperature=0.2` (~5.1s avg on sample menus).
  - `light`: thinking on + `_LIGHT_THINKING_SUFFIX` (concise ≤200-char reasoning instruction + allergen check) — soft prompt-guided level (~255–326 reasoning tokens, ~6.9s).
  - `on`: full thinking (`temperature=0.3`, model-aware max_tokens; ~608 reasoning tokens, ~9.6s on sample menus).
  - Native `reasoning_effort` (`low`/`medium`/`high`/`minimal`) and `thinking_budget` are **silently ignored** on ModelScope `1017` — do not use them as fake intensity knobs.
  - H5 `#thinking-select` options `""`/`off`/`light`/`on` in `localStorage["tmb.thinking"]`, form field `thinking` (`off`/`light`/`on`); 6 i18n keys × 30 languages.
- Vision speed & resilience:
  - `_prompt_schema_json` drops redundant `title`/`default` but **keeps `description`** (removing descriptions made output slower).
  - `_ALLERGEN_CHECK_SUFFIX` reinforces hidden fish sauce (`nam pla`) / shrimp paste (`kapi`) and canonical `Shellfish` labeling; non-thinking + boost + clean schema reached 100% allergen recall on sample set.
  - Hard daily-quota 429 (`per day`) does not retry in place; H5 fallback chain has `fallback_budget_s=100` with `asyncio.wait_for` (within H5 polling ceiling of 180 × 0.8s = 144s).
  - Small JPEG within `max_dim` skips re-encoding. Phrase results cached in memory (`phraseCache` keyed by session/seq/uiLang/allergens).

## Phrase & UI Contracts
- `services/phrase_generator.py`: `local_text` is a **pure short ordering phrase** (never mentions allergens); every user allergen goes into `allergy_card` (`null` when user has no allergens).
- H5 phrase UI: direct multi-line block (`local_text`, transliteration, English, UI language) + separate collapsed allergy toggle (`phrase_allergy_toggle`, 30 languages), hidden when no `allergy_card`. WhatsApp phrase format unchanged.
- H5 upload/poll network resilience: upload retries transient errors (network TypeError, 502/503/504,
  60s `AbortController` timeout) up to 2 extra times with 2s backoff reusing compressed blob (429/4xx not retried;
  401 relogin once kept separate); poll tolerates up to 5 consecutive transient network/503 errors and aborts immediately
  on 4xx (e.g. 404). Transient failures show existing `network_failed_retry` i18n (no misleading "retake clearer photo").
- Multi-image menu merge: `POST /api/v1/menu/analyze` accepts legacy single `image` or multiple `images` (plus `image`);
  max 6 images (`_MAX_UPLOAD_IMAGES=6`), one quota per merged task, validation failure refunds reservation. Engine passes
  `extra_images` (compressed) in one model call (`extra_images` kwarg omitted on single-image path for compat); H5 album has
  `multiple`, truncates >6 with `max_images_truncated` toast (30 langs), FormData sends `images` when >1 else `image`.
- Shortlist & batch phrases: `POST /api/v1/dishes/{session_id}/order-batch` (`BatchOrderPhraseRequest.seqs`, checks session ownership
  404/403, dedups/sorts `seqs`, filters missing seqs, calls `generate_ordering_phrases` with equal-length `dish_translations` using `""` fallback).
  H5 stores per-session `seqs` in `localStorage["tmb.shortlist"]` (max 20 sessions), card `[data-shortlist-toggle]` + `#shortlist-bar`/`#shortlist-result`
  in `#detail-body` (delegated clicks), renders via `renderPhrase(d)` with in-memory cache `shortlistBatchCache` keyed by sid+seqs+uiLang. 5 i18n keys × 30 langs.
- A1 cream-butter icon set: `web/icons/` served under `/app/icons`, `/favicon.ico`, `/apple-touch-icon.png`, `/apple-touch-icon{rest}.png`, `manifest.webmanifest`.

## Dead Code Cleanup Notes
- `_call_modelscope_chat` / `_call_sensenova_chat`: unreachable inner `except HTTPStatusError` retry blocks and post-loop `raise` removed (429/503 retries `continue` before `raise_for_status()`); single trailing fallback `raise` kept with `# pragma: no cover` for mypy return analysis.
- `knowledge_base.py`: redundant empty `dish_tokens` check removed (implied by `overlap == 0`).
- `menu_service.py`: always-truthy `if current_part:` after split loop removed.

## Evaluation Commands & Conventions
- Offline eval samples: `scripts/eval_samples/*.png`; offline eval runner `scripts/eval_menu_vision.py`.
- Run tests in clean env so local `.env` / shell keys do not cause real API calls from under-mocked tests:
  `env -u MODELSCOPE_API_KEY -u SENSENOVA_API_KEY uv run pytest verify_bot.py --cov`
- FastAPI `@app.get` routes here do not support `HEAD` (returns 405) — use `GET` in smoke checks.

## Disproven Paths
- Uniform `max_tokens=262144` for all ModelScope models → Qwen3.8 400, GLM context overflow.
- `gemini-2.5-flash` deprecated (auto-routes to lite); `gemini-3.5-flash-lite` fast but missed `Mollusk` on a sample; `gemini-3.1-flash-lite` had >90s timeout and a shutdown date. Keep `gemini-3-flash-preview` as Gemini fallback.
- `MiniMax/MiniMax-M3`, `ZhipuAI/GLM-5.2` vision IDs and plain `DeepSeek-V4.1-Flash` on ModelScope are not usable as configured.
