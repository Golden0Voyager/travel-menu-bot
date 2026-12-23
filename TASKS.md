# TASKS — travel_menu_bot

## Active
- [ ] H5 30 语言支持（分支 `feat/h5-i18n`，worktree 改动未提交）：待用户 review 后按一文件一 commit 提交、开 PR、合并并部署 Hoody

## Waiting
- [ ] Real-menu-photo retest: `Qwen/Qwen3.5-397B-A17B` vs Gemini on same images (boat noodles / curry / som tum hidden allergens) — then decide if ModelScope stays debug-only
- [ ] Live vision eval rerun from a network that can reach `generativelanguage.googleapis.com` — then decide default model/size per allergen-recall rule
- [ ] Hoody 服务器部署 H5 i18n 分支（合并后；同步检查 `CORS_ORIGINS` / `PUBLIC_BASE_URL`）
- [ ] H5 `dislike` / `like` entry + pass-through to the vision prompt (backend stores them; `routers/mobile.py` does not forward them yet)

## Done
- [x] PR #21 (feat/thai-menu-optimization) merged 2026-12-07; Thai dishes 9→120 (total 166)
- [x] PR #22 (feat/allergen-picker) merged; H5 allergen picker + Node DOM harness
- [x] PR #23 (feat/loading-trivia) merged; loading-screen food trivia pool
- [x] PR #24 (feat/asia-trivia-expansion) merged; Asia trivia 12 pools × 30 + WORLD 26
- [x] Hoody server redeploy main @ 2c62c79 (2026-12-22), backup + smoke checks passed
