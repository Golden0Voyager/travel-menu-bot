# HANDOFF — travel_menu_bot

## Current State
- Date/tool: 2026-12-24, OpenCode
- Merged PR #29 (`feat/deepseek-1214`) into `main` @ 303bdfc; worktree/branch cleaned.
  - Root cause of H5 ordering-phrase error: Gemini free tier limit (20 requests/day) exhausted on
    2026-12-23, returning 429 with no fallback.
  - `services/phrase_generator.py` now prefers the configured server backend (ModelScope when
    `VISION_PROVIDER=modelscope`) and automatically switches backends on API/quota/transport/parse failure.
  - H5 dropdown adds `DeepSeek-V4.1-Flash-1214` (keeps `1017`); mobile allowlist includes both;
    built-in config default is 1214.
- Deployed to Hoody `hoody-ca` on 2026-12-24 with changed files from main @ 303bdfc.
  - Backups: `/home/user/backups/travel_menu_bot-code.20261224-043942.tar.gz`,
    `/home/user/backups/profiles.db.20261224-043942.bak`.
  - Smoke checks passed: `/healthz`, `/app`, `/app/i18n.js` all 200; `/app` serves 1214 + 1017;
    live `generate_ordering_phrases` returned Thai/English/Chinese phrase + allergy card via
    ModelScope 1017 with no 429.
- Previously delivered in PR #25/#27/#28: H5 30-language support, trilingual ordering phrases,
  destination setting, compact tabbar; `web/i18n.js` 30 languages / 135 keys.

## Deploy State
- Hoody `hoody-ca`: `/home/user/travel_menu_bot` is **not a git checkout**; deploy by copying changed
  files from the repo on `main`, then restarting supervisor `travel-menu-bot-api` (127.0.0.1:8010).
- Server `.env` remains `VISION_PROVIDER=modelscope`,
  `MODELSCOPE_MODEL=deepseek-ai/DeepSeek-V4.1-Flash-1017`,
  `GEMINI_MODEL=gemini-3-flash-preview`.
- Reminder: `CORS_ORIGINS` unset (localhost only), `PUBLIC_BASE_URL` may be stale.

## Blockers & Waiting Chains
- `deepseek-ai/DeepSeek-V4.1-Flash-1214` on ModelScope currently returns 429
  `Throttling.ServiceOverloaded` (live test 2026-12-24); 1017 returns 200. Keep production default
  on 1017 until 1214 is healthy.
- Real-menu-photo retest of `Qwen/Qwen3.5-397B-A17B` vs Gemini pending (user collecting photos).

## Disproven Paths
- Gemini free-tier key cannot sustain phrase traffic (20 requests/day); ModelScope/fallback is required.
- Guessing Michelin article slugs -> 404; TAT site -> 403. Use verified pages in
  `docs/thai-dishes-sources.md`.
- Thonburi font for Thai rendering -> dotted marks; use Ayuthaya.
- Adding a ModelScope URL prefix to the Gemini endpoint -> wrong protocol/auth; use the
  OpenAI-compatible endpoint in `ai_engine`.
- `MiniMax/MiniMax-M3` and `ZhipuAI/GLM-5.2` from `/v1/models` are not usable vision models;
  working IDs are `MiniMax-M3.1-Flash` / `GLM-5.3-Flash` (not listed) and
  `DeepSeek-V4.1-Flash-1017` (plain `-V4.1-Flash` has no provider).

## Exact Next Step
1. Monitor ModelScope availability of `DeepSeek-V4.1-Flash-1214`; when it returns 200 reliably,
   switch server `MODELSCOPE_MODEL` (or supervisor env override) to 1214 and smoke-test vision + phrase.
2. Retest real Thai menu photos (397B vs Gemini) and update eval docs.
3. Configure server `CORS_ORIGINS` / verify `PUBLIC_BASE_URL` when domains are known.
