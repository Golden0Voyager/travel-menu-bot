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
- Merged PR #36 (`fix/vision-failover-quota`) and deployed runtime fix to Hoody on 2026-12-24.
  - Root causes fixed: H5 dropdown offered broken `1214` (429) and `397B` (400) plus persisted `localStorage`
    overrides; vision path lacked failover; failed analyses were stored as `completed` and kept the reserved quota.
  - Changes: `analyze_visual(..., allow_fallback=True)` (primary → server ModelScope model → stable `1017` → Gemini,
    deduplicated); H5 tasks on error now set `status="failed"` and atomically refund daily quota
    (`refund_usage_by_id[_async]`); dropdown only offers default / `1017` / Gemini and clears stale `localStorage`;
    Gemini per-day 429 message no longer says retry in 1 min; ModelScope logs include model ID/body/timeout retries;
    root `/apple-touch-icon*.png` serves official icon (no more Safari probe 404).
  - Backups: `/home/user/backups/travel_menu_bot-code.20261224-160546.tar.gz`,
    `/home/user/backups/profiles.db.20261224-160546.bak` (integrity_check ok).
  - Verified live: service RUNNING, public `/app` updated, root touch icon 200, and real `analyze_visual` on server
    returned a 2-dish `menu` report via ModelScope in 13.7s (2400px, max_tokens 262144).
- Merged PR #38 (`feat/ms-qwen4-fallback`) and deployed to Hoody on 2026-12-25.
  - ModelScope evaluation: scanned 112 catalog IDs, image-tested 50 candidates (only 7 could read menus),
    benchmarked 7 on Bangkok Noodles + Phuket Seafood (full results on server `/home/user/ms_model_eval_2026-12-25.json`).
  - Primary stays ModelScope `deepseek-ai/DeepSeek-V4.1-Flash-1017`; `Qwen/Qwen4-35B-A3B` added to
    `ALLOWED_VISION_MODELS`, H5 dropdown (options: default / 1017 / Qwen4 / Gemini), and failover chain
    `primary → 1017 → Qwen/Qwen4-35B-A3B → Gemini` (free ModelScope peer tried before Gemini).
  - `_modelscope_max_tokens` now per model: DeepSeek-V4.1/Qwen4/Qwen3.5 → 262144, Qwen3.8 → 131072 (official limit),
    unknown → safe 32768 (prevents 400 context overflow).
  - Backups: `/home/user/backups/travel_menu_bot-code.20261225-105517.tar.gz`,
    `/home/user/backups/profiles.db.20261225-105517.bak` (integrity_check ok).
  - Live verified: `1017` 2.0s OK; real Qwen4 call OK in 28s with full allergen recall on test menu; public `/app` updated.
- Model Scout on Hoody is intentionally STOPPED and `autostart=false` (both `modelscout-backend` and
  `modelscout-frontend`, stopped 2026-12-25). Reason: Model Scout probed all ~36 Gemini models every ~6 min using
  the SAME `GEMINI_API_KEY` as this app, exhausting Gemini's 20 RPD free quota within ~90 min after each daily reset.
  Do NOT restart Model Scout casually; supervisor conf backups are in `/home/user/backups/hoody-daemon-2*.bak`.
- Merged PR #40 (`feat/sensenova-provider`) and deployed to Hoody on 2026-12-26, fully live.
  - Config: `SENSENOVA_BASE_URL=https://token.sensenova.cn/v1`, `SENSENOVA_MODEL=sensenova-6.9-flash`,
    `SENSENOVA_MAX_TOKENS=32768`, `SENSENOVA_API_KEY` now set in Hoody `.env` (user added via Option A, len 35 verified).
  - `ai_engine` supports three vision backends (`modelscope | sensenova | gemini`) via `_resolve_vision_backend`;
    `_call_sensenova_chat` + `_analyze_via_sensenova` wired into `analyze_visual` and `analyze_menu_with_allergens`.
    Failover chain (with all keys set): `1017 → sensenova-6.9-flash → Qwen/Qwen4-35B-A3B → gemini-3-flash-preview`（商汤已提升至 Qwen4 之前）
    (auto-skips SenseNova when key missing).
  - `ALLOWED_SENSENOVA_MODELS` (`sensenova-6.9-flash`, `sensenova-6.8-flash-lite`, `sensenova-6.8-flash`);
    H5 dropdown now 5 options: default / 1017 / Qwen4 / SenseNova 6.9 Flash / Gemini.
  - Backups: `/home/user/backups/travel_menu_bot-code.20261226-153303.tar.gz`,
    `/home/user/backups/profiles.db.20261226-153303.bak` (integrity_check ok).
  - Live verified on Hoody: real `analyze_visual(provider="sensenova", allow_fallback=False)` returned 3-dish menu
    report with translations/allergens in 13.2s; `/healthz` 200 local & public.
- Merged and deployed PR #42 (`feat/fallback-order-sn`) to Hoody: live default fallback chain verified as
  `ModelScope 1017 → SenseNova sensenova-6.9-flash → ModelScope Qwen4-35B-A3B → Gemini 3-flash-preview`.
  Backups `/home/user/backups/travel_menu_bot-code.20261226-154950.tar.gz` and matching `.bak` DB backup.
- Merged and deployed PR #43 (`feat/h5-sep-allergy`) to Hoody: H5 `local_text` is now a pure short ordering phrase
  (no allergens forced in); `allergy_card` sits in a collapsible toggle (`phrase_allergy_toggle` in 30 langs),
  default collapsed and omitted when null. Live check: item `ขอผัดไทยหนึ่งจานครับ` pure, allergy in separate card.
- Vision speed & thinking control (`feat/vision-speed`, delivered in PR with this note):
  - `MODELSCOPE_ENABLE_THINKING` (server default `True` = standard full thinking; user override `off`/`light`/`on`;
    `max_tokens=32768`, `temperature=0.2`) + allergen checklist boost (`_ALLERGEN_CHECK_SUFFIX`) on ModelScope prompts
    (2-sample probe: ~8.7s → ~4.5s, allergen recall 83.3% → 100%). `MODELSCOPE_REQUEST_TIMEOUT` default 50s.
  - Clean prompt JSON schema (`_prompt_schema_json` drops redundant title/default, keeps descriptions).
  - Hard daily-quota 429 (`per day`) no longer retries in place; H5 fallback chain has `fallback_budget_s` (100s)
    budget with `asyncio.wait_for` so chain finishes before H5 polling ceiling (180 × 0.8s = 144s).
  - Small JPEG within `max_dim` skips re-encoding. H5 `#thinking-select` values `""`/`off`/`light`/`on`
    (persisted in `localStorage["tmb.thinking"]`, form `thinking`, ModelScope-only; `light` = thinking on + concise-reasoning
    suffix, native `reasoning_effort`/`thinking_budget` ignored on ModelScope 1017), 6 i18n keys × 30 langs;
    phrase results cached in memory (`phraseCache` keyed by session/seq/uiLang/allergens).
- Product coverage gate (`pyproject.toml`): `branch = true`, `fail_under = 100`, `[tool.coverage.run].omit`
  excludes `verify_bot.py` / `tests/` / `scripts/` / `.smoke/` at trace time (keeps runtime ~1–2 min). Product code
  is at **100% line (3,535 stmts) and 100% branch (928 branches)**. Dead code removed (unreachable post-loop raises,
  duplicate 429/503 handler inside `_call_*_chat`, redundant kb `dish_tokens` guard, `menu_service` post-loop check);
  only one provably unreachable trailing `raise` kept for mypy with `# pragma: no cover`.
- Gemini fallback model evaluation (2026-12-26 15:05 after clean reset, Model Scout stayed stopped):
  - Keep `gemini-3-flash-preview` as Gemini fallback: 2/2 parsed, allergen recall 83.3%, hidden miss 1/2, avg **8.48s**
    (3.6-flash also 83.3% but hidden miss 2/2 and avg 19.7s; 3.8-flash 0/2 503 high demand; 4-hydrogen 0/2 90s timeout).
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
- `Qwen/Qwen3.5-397B-A17B` returns 400 `has no provider supported` and `1214` 429; both hidden from H5 dropdown.
- Gemini free tier (20 RPD on `gemini-3-flash`) exhausted again on 2026-12-24 13:05 UTC (live H5 `provider=gemini`
  calls + local probes share the same key); retry-after puts reset around 2026-12-25 08:00 UTC (15:00 +07),
  matching the scheduled 15:00 +07 retest reminder.
- In-memory `app.state.menu_tasks` clears on container/app restart (Hoody VM rebooted 2026-12-24 11:39 UTC);
  tasks in flight during a restart disappear (clients get 404 and stop polling).

## Disproven Paths
- Uniform `max_tokens=262144` for every ModelScope model -> Qwen3.8 400 (max 131072), GLM-5.3 context overflow;
  map per-model max_tokens instead.
- `Qwen3.5-397B-A17B` / other Qwen3.5 sizes have no ModelScope provider (400); `:auto` returns 409 unless BYOK key
  configured. `1214` text works via `:auto` occasionally, but 1214 vision is consistently 429 `ServiceOverloaded`.
- GLM-5.3-Flash (low allergen recall + context overflow), Intern-S2-Preview (>40-120s), GUI-Owl-7B (GUI model,
  max_tokens 2048), Qwen3.8-Flash-Next (unstable 9–93s latency) are unsuitable as menu vision models.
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
