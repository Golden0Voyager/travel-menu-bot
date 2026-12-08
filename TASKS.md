# TASKS — travel_menu_bot

## Active
- [ ] PR for `feat/asia-trivia-expansion` (亚洲 12 国冷知识各 30 条) awaiting user's go; branch local, not pushed yet

## Waiting
- [ ] Real-menu-photo retest: `Qwen/Qwen3.5-397B-A17B` vs Gemini on same images (boat noodles / curry / som tum hidden allergens) — then decide if ModelScope stays debug-only
- [ ] Live vision eval rerun from a network that can reach `generativelanguage.googleapis.com` (candidates: gemini-3-flash-preview / gemini-3.8-flash / gemini-4-hydrogen; sizes 1024 vs 1536) — then decide default model/size per allergen-recall rule
- [ ] Hoody server whole-package redeploy (coordinator separate dispatch; server still on 2026-12-06 snapshot)
- [ ] Remove `.smoke/server.py` stub after screenshot duties are done (committed as temporary baseline; post-merge cleanup)
- [ ] H5 `dislike` / `like` entry + pass-through to the vision prompt (backend stores them; `routers/mobile.py` does not forward them yet)

## Done
- [x] PR #21 (feat/thai-menu-optimization) merged 2026-12-07; Thai dishes 9→120 (total 166)
- [x] PR #22 (feat/allergen-picker) merged; H5 allergen picker + Node DOM harness
- [x] PR #23 (feat/loading-trivia) merged; loading-screen food trivia pool
