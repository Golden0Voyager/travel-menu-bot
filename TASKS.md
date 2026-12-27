# TASKS — travel-menu-bot

## Active
- (none)

## Backlog / Ideas
- [ ] ModelScope `DeepSeek-V4.1-Flash-1214` vision availability tracking (currently overloaded 429; evaluate only after stable + recall win over `1017`).
- [ ] Broader real-world menu photo benchmark (high-resolution multi-column menus, non-Latin scripts) across ModelScope `1017` / `Qwen4-35B-A3B` / SenseNova `sensenova-6.9-flash` / Gemini.
- [ ] H5 UI entry for `dislike` / `like` preferences and forwarding them into the vision prompt (`analyze_visual` already supports `disliked_ingredients` / `liked_flavors`, `routers/mobile.py` does not pass them yet).
