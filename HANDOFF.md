# HANDOFF — travel_menu_bot

## Current State
- Date/tool: 2026-12-24, OpenCode (serial closeout; main checkout clean on `main`).
- Merged and deployed to Hoody `hoody-ca` on 2026-12-24 (details: `docs/2026-12-24-gemini-free-tier-and-hoody-deploy.md`):
  - PR #31 (`feat/h5-dish-lore`): H5 dish cards inline 5-section lore reusing `dish_lore.generate_dish_lore`,
    Gemini/ModelScope failover, language fallback (`lang` → `ui_language` → `target_language` → `zh`),
    503 on failure, cache/retry/45s timeout/404 handling, 30-language i18n.
  - PR #32 (`feat/menu-full-recall`): removed top-10 dish cap (scan all sections/columns/pages), default
    image compression 2400px (backend + H5 pre-compression 1600→2400), ModelScope `max_tokens=262144`.
- Merged PR #34 (`feat/h5-app-icon`) and deployed A1 cream-butter app icon to Hoody on 2026-12-24.
  - A1 design: cream-butter yellow gradient, white menu card, coral magnifier with deep-teal check; full-bleed SVG
    plus 180px opaque `apple-touch-icon`, 16/32/48 `favicon.ico`, 192/512 PWA + maskable icons, `manifest.webmanifest`.
  - Routes: StaticFiles at `/app/icons` and root `/favicon.ico`; H5 `<head>` links icons/manifest and iOS standalone meta.
  - Latest backups: `/home/user/backups/travel_menu_bot-code.20261224-100630.tar.gz`,
    `/home/user/backups/profiles.db.20261224-100630.bak` (integrity_check ok).
  - Smoke: service RUNNING, `/app` and all icon routes 200 with correct MIME types; public URL hashes match `main`.
  - Note for users: existing iOS Home Screen bookmarks keep the cached 🍽 icon until deleted and re-added via
    Safari Share -> Add to Home Screen; browser tab favicon updates on hard refresh.
- Earlier PR #29 (phrase ModelScope/Gemini failover + `1017`/`1214` dropdown) also live on Hoody.
- Hoody `/home/user/travel_menu_bot` is not a git repo; deployed via staged file copy after sha256 check.
  - Latest backups: `/home/user/backups/travel_menu_bot-code.20261224-093920.tar.gz`,
    `/home/user/backups/profiles.db.20261224-093920.bak` (integrity_check ok).
  - Service supervisor `travel-menu-bot-api` restarted (`127.0.0.1:8010`), `/healthz` and `/app` 200,
    lore button/route/i18n keys served, ModelScope `1017` live call with `max_tokens=262144` returned `OK`.
- Server `.env` unchanged: `VISION_PROVIDER=modelscope`, `MODELSCOPE_MODEL=deepseek-ai/DeepSeek-V4.1-Flash-1017`,
  `GEMINI_MODEL=gemini-3-flash-preview` (`CORS_ORIGINS` unset warning still present).

## Blockers & Waiting Chains
- `deepseek-ai/DeepSeek-V4.1-Flash-1214` on ModelScope returns 429 `Throttling.ServiceOverloaded`;
  keep production default on `1017`.
- Gemini free tier is 20 RPD per model; on 2026-12-24 `3.6-flash`/`3.8-flash`/`flash-latest` hit 429.
  One-shot reminder scheduled for 2026-12-25 15:00 (+07, Asia/Bangkok) in the originating OpenCode session
  to retest `3.6-flash` / `3.8-flash` vs `gemini-3-flash-preview` (id `aut_2a75fd817001l2dCL7S5QmQUvE`).
- Real-menu-photo retest of `Qwen/Qwen3.5-397B-A17B` vs Gemini pending (user collecting photos; 397B also
  returned `400 ... has no provider supported` earlier).

## Disproven Paths
- `gemini-3-flash-preview` is NOT shut down (still in `models.list`, 200 OK, no shutdown date announced;
  official replacement is `gemini-3.6-flash`). Previous errors were 429 quota, not 404.
- `gemini-2.5-flash` is deprecated and auto-routes to `gemini-3.5-flash-lite`; avoid explicit use.
- `gemini-3.5-flash-lite` is fast (2.3–3.3s) but missed `Mollusk` on one menu sample; do not make it the
  default vision model without broader allergen-recall evidence.
- `gemini-3.1-flash-lite` had a >90s timeout on one sample and has a 2027-05-07 shutdown date.
- Guessing Michelin slugs -> 404; TAT site -> 403. Use verified pages in `docs/thai-dishes-sources.md`.
- `MiniMax/MiniMax-M3` and `ZhipuAI/GLM-5.2` vision IDs are not usable; plain `DeepSeek-V4.1-Flash` has no provider.

## Exact Next Step
1. When the scheduled reminder fires (or user asks), probe `gemini-3.6-flash` / `3.8-flash` after free-tier
   reset; if `3.6-flash` recalls hidden allergens on synthetic + real samples, consider migrating off preview.
2. Monitor ModelScope `DeepSeek-V4.1-Flash-1214` availability; switch server `MODELSCOPE_MODEL` only after 200.
3. Retest real Thai menu photos (397B vs Gemini) with 2400px / 262144 settings; then configure server
   `CORS_ORIGINS` / verify `PUBLIC_BASE_URL` when domains are known.
