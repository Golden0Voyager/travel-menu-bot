# HANDOFF — travel_menu_bot

## Current State
- Date/tool: 2026-12-08, OpenCode (DeepSeek V4.1 Flash Free)
- Branch/worktree: `feat/asia-trivia-expansion` at `.worktrees/feat-asia-trivia-expansion` (from `main` @ 302d890)
- Merged: PR #23 (`feat/loading-trivia`) into main @ 302d890 — loading-screen food trivia
  (TH 12 / ID 10 / WORLD 26, 3 destination items first then shuffled world pool, every 3s).
- On this branch: Asia trivia expansion — 12 country pools × 30 items (TH ID VN JP KR MY SG PH CN TW HK IN)
  + WORLD 26 = 386 entries in `window.TMB_TRIVIA`. Each item keeps local-language dish names (Thai script,
  kana, hangul, Latin/Vietnamese names, Chinese); destination aliases cover Chinese/English/city/local forms.
  Per-country sources collected via agent-reach web search + Wikipedia, recorded in the todolist.
  Audit: no intra/cross-pool duplicate text, all ≤60 chars, no allergen-warning wording. Backend unchanged. Openers: the first 3 rotation items draw from a curated per-pool featured subset of 8 (`FEATURED_INDEX` in the trivia block); the full 30 serve repeat sessions.
  Todolist `docs/superpowers/plans/2026-12-09-asia-trivia-todolist.md`.
- Gates: pytest 1246 passed (includes Node trivia + allergen harnesses), ruff clean,
  screenshot `docs/assets/2026-12-09-asia-trivia.png`

## ModelScope Debug Backend
- Config: `VISION_PROVIDER` (gemini|modelscope), `MODELSCOPE_API_KEY`, `MODELSCOPE_BASE_URL`,
  `MODELSCOPE_MODEL`; key from process env only, never `.env`
- Routing: explicit request `provider` > model name containing `/` > `settings.vision_provider`
- Upload accepts form fields `vision_provider` (gemini|modelscope) and `vision_model`
  (allowlist: `Qwen/Qwen3.5-397B-A17B`, `deepseek-ai/DeepSeek-V4.1-Flash-1017`); H5 settings store
  `localStorage["tmb.provider"]` as `provider[:model]` and send both on the next upload
- Local run: `VISION_PROVIDER=modelscope ... uvicorn main:app --host 0.0.0.0 --port 8000`
- Comparison result: quality → `Qwen/Qwen3.5-397B-A17B` (0.917 recall, 52s);
  speed → `Qwen/Qwen4-35B-A3B` (0.817, 9s); balanced → `deepseek-ai/DeepSeek-V4.1-Flash-1017`
  (0.858, 10s). Xing4.1 403 (no permission); GLM-5.2 / MiniMax-M3 old IDs unusable.

## Blockers & Waiting Chains
- Live Gemini eval NOT run: direct TCP to `generativelanguage.googleapis.com` times out here.
- ModelScope free endpoint intermittently returns 429 `Throttling.ServiceOverloaded`
  (service overload, not quota); retry with 20–60s backoff recovers.
- Real-menu-photo re-test of 397B vs Gemini still pending (user is collecting photos).
- Hoody server untouched (2026-12-06 snapshot); redeploy is a separate dispatch after PR #21.

## Disproven Paths
- Guessing Michelin article slugs → 404; TAT site → 403. Use verified pages in
  `docs/thai-dishes-sources.md`.
- Thonburi font for Thai rendering → dotted marks; use Ayuthaya.
- Adding a ModelScope URL prefix to the Gemini endpoint → wrong protocol/auth; use the
  OpenAI-compatible endpoint in `ai_engine`.
- `MiniMax/MiniMax-M3` and `ZhipuAI/GLM-5.2` from `/v1/models` are not usable vision models;
  the working IDs are `MiniMax-M3.1-Flash` / `GLM-5.3-Flash` (not listed) and
  `DeepSeek-V4.1-Flash-1017` (plain `-V4.1-Flash` has no provider).

## Exact Next Step
1. Open PR `feat/asia-trivia-expansion` → main on the user's word; CI green, then merge.
2. User uploads real Thai menu photos; run 397B vs Gemini (when network allows) on the same images.
3. Update `docs/model-comparison-2026-12-07.md` + `docs/vision-eval-2026-12-07.md` with real-photo
   results, then decide whether ModelScope stays debug-only.
4. After merge: whole-package server redeploy dispatch; delete `.smoke/` stub.
5. Candidate next H5 task: expose `dislike` / `like` in H5 and pass them through the mobile upload
   path (backend already stores them; `routers/mobile.py` does not forward them to the prompt yet).
