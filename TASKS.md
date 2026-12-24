# TASKS — travel_menu_bot

## Active
- [ ] PR #29 (`feat/deepseek-1214`): phrase backend fallback + DeepSeek-V4.1-Flash-1214 option — awaiting review/merge/deploy

## Waiting
- [ ] ModelScope `DeepSeek-V4.1-Flash-1214` availability (currently 429); switch server default only after healthy
- [ ] Real-menu-photo retest: `Qwen/Qwen3.5-397B-A17B` vs Gemini on same images (boat noodles / curry / som tum hidden allergens) — then decide if ModelScope stays debug-only
- [ ] Live vision eval rerun from a network that can reach `generativelanguage.googleapis.com` — then decide default model/size per allergen-recall rule
- [ ] 检查并配置 Hoody 服务器 `CORS_ORIGINS` / `PUBLIC_BASE_URL`
- [ ] H5 `dislike` / `like` entry + pass-through to the vision prompt (backend stores them; `routers/mobile.py` does not forward them yet)

## Done
- [x] PR #21 (feat/thai-menu-optimization) merged 2026-12-07; Thai dishes 9→120 (total 166)
- [x] PR #22 (feat/allergen-picker) merged; H5 allergen picker + Node DOM harness
- [x] PR #23 (feat/loading-trivia) merged; loading-screen food trivia pool
- [x] PR #24 (feat/asia-trivia-expansion) merged; Asia trivia 12 pools × 30 + WORLD 26
- [x] PR #25 (feat/h5-i18n) merged 2026-12-23; H5 30-language support
- [x] PR #27 (feat/h5-trilingual-phrase) merged 2026-12-23; multilingual ordering phrases, H5 destination setting, compact tabbar
- [x] PR #28 (docs/h5-trilingual-status) merged 2026-12-23; handoff/tasks refresh
- [x] Hoody server redeploy main @ 03e0665 (2026-12-23), backups + smoke checks (`/app`, `/app/i18n.js`, `/healthz` 200)
