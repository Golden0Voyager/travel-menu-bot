# HANDOFF — travel_menu_bot

## Current State
- Date/tool: 2026-12-23, OpenCode
- Merged: PR #25 (`feat/h5-i18n`) and PR #27 (`feat/h5-trilingual-phrase`) into `main` @ 03e0665; worktrees removed.
- Deployed Hoody `hoody-ca`: `/home/user/travel_menu_bot` updated to main @ 03e0665;
  supervisor `travel-menu-bot-api` RUNNING on 127.0.0.1:8010; `/app`, `/app/i18n.js`,
  `/healthz` all 200 locally and via Hoody proxy. Backups:
  `/home/user/backups/profiles.db.20261223-150613.bak`,
  `/home/user/backups/travel_menu_bot-code.20261223-150613.tar.gz`.
- Ordering phrases + H5 polish (PR #27):
  - `services/phrase_generator.py` uses Gemini to output local-language phrase + transliteration +
    English + UI-language translation (30 langs) + allergy card; `phrase_text` kept for Flutter.
  - `OrderPhraseResponse` adds optional structured `items` / `allergy_card` / language metadata.
  - H5 renders multilingual phrase rows (English UI hides duplicate user row), adds `#destination-input`
    saved to `destination_country` (30-language strings, now 135 keys), compacts bottom tabbar,
    and forwards destination country to `analyze_visual`.
  - Design/plan: `docs/superpowers/specs/2026-12-23-h5-trilingual-phrase-design.md`,
    `docs/superpowers/plans/2026-12-23-h5-trilingual-phrase.md`.
- H5 multilingual (30 languages aligned with `settings.supported_languages`):
  - New `web/i18n.js` (`window.TMB_I18N = {languages, dict, tips}`), served by `GET /app/i18n.js`;
    135 UI keys × 30 langs, placeholder parity enforced by pytest; 28 non-zh tips × 8.
  - `web/index.html`: `#ui-lang-select` (instant switch, localStorage `tmb.lang`, PUT `ui_language`),
    `#lang-select` expanded to 30 native languages, browser-language detection, first-run target
    language auto-alignment when profile still has legacy `zh`, `html lang/dir` RTL for ar/he,
    localized allergens/attrs/safety/dynamic errors/history/detail, localized loading steps;
    non-zh loading page uses localized tips, zh/zh-tw keep original 386 trivia pool.
  - Design/plan: `docs/superpowers/specs/2026-12-22-h5-multilingual-design.md`,
    `docs/superpowers/plans/2026-12-22-h5-multilingual.md`.
- Gates: pytest 1256 passed; ruff clean; Node harnesses `dom-test-i18n.mjs`,
  `dom-test-allergen.mjs`, `dom-test-loading.mjs` all pass.

## Deploy State
- Hoody server `hoody-ca`: `/home/user/travel_menu_bot` currently on main @ 03e0665
  (deployed 2026-12-23), supervisor `travel-menu-bot-api` on 127.0.0.1:8010.
- Reminder: server `CORS_ORIGINS` unset (localhost only), `PUBLIC_BASE_URL` may be stale.

## Blockers & Waiting Chains
- Real-menu-photo retest of `Qwen/Qwen3.5-397B-A17B` vs Gemini pending (user collecting photos).
- Server runs `VISION_PROVIDER=modelscope` with `MODELSCOPE_MODEL=deepseek-ai/DeepSeek-V4.1-Flash-1017`
  (configured 2026-12-23); Gemini key now valid (verified).

## Disproven Paths
- Guessing Michelin article slugs → 404; TAT site → 403. Use verified pages in
  `docs/thai-dishes-sources.md`.
- Thonburi font for Thai rendering → dotted marks; use Ayuthaya.
- Adding a ModelScope URL prefix to the Gemini endpoint → wrong protocol/auth; use the
  OpenAI-compatible endpoint in `ai_engine`.
- `MiniMax/MiniMax-M3` and `ZhipuAI/GLM-5.2` from `/v1/models` are not usable vision models;
  working IDs are `MiniMax-M3.1-Flash` / `GLM-5.3-Flash` (not listed) and
  `DeepSeek-V4.1-Flash-1017` (plain `-V4.1-Flash` has no provider).

## Exact Next Step
1. User uploads real Thai menu photos; run 397B vs Gemini when network allows; update eval docs.
2. Candidate next H5 task: expose `dislike` / `like` in H5 and pass through upload path.
3. Configure server `CORS_ORIGINS` / verify `PUBLIC_BASE_URL` when user provides domains.
