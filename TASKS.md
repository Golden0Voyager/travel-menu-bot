# TASKS — travel_menu_bot

## Active
- (none)

## Waiting
- [ ] ModelScope `DeepSeek-V4.1-Flash-1214` availability (still 429 vision overload); switch server default only after healthy + A/B win vs 1017
- [ ] Real-menu-photo retest (2400px): ModelScope `1017` / `Qwen4-35B-A3B` / SenseNova `sensenova-6.9-flash` vs Gemini on user photos (synthetic boat-noodles hidden allergens hard across models)
- [ ] 检查并配置 Hoody 服务器 `CORS_ORIGINS` / `PUBLIC_BASE_URL`
- [ ] H5 `dislike` / `like` entry + pass-through to the vision prompt (backend stores them; `routers/mobile.py` does not forward them yet)

## Done (recent)
- [x] PR #40 (`feat/sensenova-provider`) merged + deployed to Hoody 2026-12-26; SenseNova vision provider (`sensenova-6.9-flash`), server key live, failover before Gemini
- [x] Gemini 免费层复测完成 2026-12-26 15:05：保留 `gemini-3-flash-preview` 做 Gemini 兜底（3.6 更慢且漏报更多，3.8 全 503，4-hydrogen 全超时）
- [x] PR #38 (`feat/ms-qwen4-fallback`) merged + deployed 2026-12-25; ModelScope Qwen4-35B-A3B fallback + dropdown option, model-aware max_tokens
- [x] PR #36 (`fix/vision-failover-quota`) merged + deployed 2026-12-24; vision failover, failed status + quota refund, clean dropdown, root touch icons
- [x] PR #34 (`feat/h5-app-icon`) merged + deployed to Hoody 2026-12-24; A1 cream-butter icon, favicon, iOS touch icon, PWA manifest
