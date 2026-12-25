# TASKS — travel_menu_bot

## Active
- (none)

## Waiting
- [ ] 2026-12-25 15:00 (+07) 提醒复测 Gemini 免费层（`3.6-flash` / `3.8-flash` vs `3-flash-preview`），决定是否迁离 Preview
- [ ] ModelScope `DeepSeek-V4.1-Flash-1214` availability (currently 429); switch server default only after healthy
- [ ] Real-menu-photo retest (2400px / max_tokens 262144): `Qwen/Qwen3.5-397B-A17B` vs Gemini on same images
- [ ] 检查并配置 Hoody 服务器 `CORS_ORIGINS` / `PUBLIC_BASE_URL`
- [ ] H5 `dislike` / `like` entry + pass-through to the vision prompt (backend stores them; `routers/mobile.py` does not forward them yet)

- [x] Hoody Model Scout (backend + frontend) stopped and autostart disabled 2026-12-25 (was draining shared Gemini free-tier 20 RPD via 6-min scans)
- [x] PR #38 (`feat/ms-qwen4-fallback`) merged + deployed 2026-12-25; ModelScope Qwen4-35B-A3B fallback + dropdown option, model-aware max_tokens
- [x] PR #36 (`fix/vision-failover-quota`) merged + deployed 2026-12-24; vision failover, failed status + quota refund, clean dropdown, root touch icons
- [x] PR #34 (`feat/h5-app-icon`) merged + deployed to Hoody 2026-12-24; A1 cream-butter icon, favicon, iOS touch icon, PWA manifest
- [x] PR #32 (`feat/menu-full-recall`) merged + deployed to Hoody 2026-12-24; full-menu scan, 2400px, max_tokens 262144
- [x] PR #29 (`feat/deepseek-1214`) merged + deployed 2026-12-24; phrase backend fallback, DeepSeek 1214 option
