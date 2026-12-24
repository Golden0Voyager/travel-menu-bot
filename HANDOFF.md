# HANDOFF — travel_menu_bot

## Current State
- Date/tool: 2026-12-24, OpenCode
- Open PR #29 (`feat/deepseek-1214`): phrase backend fallback + DeepSeek-V4.1-Flash-1214 option.
  - Root cause of H5 ordering-phrase error: Gemini free tier limit (20 requests/day) exhausted on
    2026-12-23, returning 429 with no fallback.
  - `services/phrase_generator.py` now uses the configured server backend first (ModelScope when
    `VISION_PROVIDER=modelscope`) and automatically switches backends on API/quota/transport/parse failure.
  - H5 dropdown adds `DeepSeek-V4.1-Flash-1214` (keeps `1017`); mobile allowlist includes both;
    built-in config default is 1214.
- Merged: PR #25, #27, #28 into `main` @ 38f3374; PR #27 delivered H5 trilingual phrases
  (local + transliteration + English + 30 UI languages + allergy card), destination setting, compact tabbar.
- H5 multilingual: `web/i18n.js` 30 languages / 135 keys; design docs under `docs/superpowers/`.
- Last verified for PR #29: pytest 1261 passed; ruff clean; three Node DOM harnesses pass.

## Deploy State
- Hoody `hoody-ca`: `/home/user/travel_menu_bot` on main @ 03e0665 (deployed 2026-12-23),
  supervisor `travel-menu-bot-api` on 127.0.0.1:8010.
- Server `.env` remains `VISION_PROVIDER=modelscope`,
  `MODELSCOPE_MODEL=deepseek-ai/DeepSeek-V4.1-Flash-1017`,
  `GEMINI_MODEL=gemini-3-flash-preview`.
- Backups from previous deploy: `/home/user/backups/profiles.db.20261223-150613.bak`,
  `/home/user/backups/travel_menu_bot-code.20261223-150613.tar.gz`.
- Reminder: `CORS_ORIGINS` unset (localhost only), `PUBLIC_BASE_URL` may be stale.

## Blockers & Waiting Chains
- `deepseek-ai/DeepSeek-V4.1-Flash-1214` on ModelScope currently returns 429
  `Throttling.ServiceOverloaded` (live test 2026-12-24); 1017 returns 200. Keep production default
  on 1017 until 1214 is healthy.
- PR #29 is open, not merged/deployed yet.
- Real-menu-photo retest of `Qwen/Qwen3.5-397B-A17B` vs Gemini pending (user collecting photos).

## Disproven Paths
- Gemini free-tier key cannot sustain phrase traffic (20 requests/day); prefer ModelScope/fallback.
- Guessing Michelin article slugs -> 404; TAT site -> 403. Use verified pages in
  `docs/thai-dishes-sources.md`.
- Thonburi font for Thai rendering -> dotted marks; use Ayuthaya.
- Adding a ModelScope URL prefix to the Gemini endpoint -> wrong protocol/auth; use the
  OpenAI-compatible endpoint in `ai_engine`.
- `MiniMax/MiniMax-M3` and `ZhipuAI/GLM-5.2` from `/v1/models` are not usable vision models;
  working IDs are `MiniMax-M3.1-Flash` / `GLM-5.3-Flash` (not listed) and
  `DeepSeek-V4.1-Flash-1017` (plain `-V4.1-Flash` has no provider).

## Exact Next Step
1. After user approval, merge PR #29 and deploy Hoody: backup -> update main ->
   restart `travel-menu-bot-api` -> smoke `/app`, `/app/i18n.js`, `/healthz`.
2. Smoke-test `POST /api/v1/dishes/<sid>/<seq>/order` and verify logs use ModelScope/1017 with no 429.
3. Keep `MODELSCOPE_MODEL=deepseek-ai/DeepSeek-V4.1-Flash-1017`; switch default to 1214 only after
   ModelScope serves 1214 reliably.
