# HANDOFF — travel_menu_bot

## Current State
- Date/tool: 2026-12-07, OpenCode (DeepSeek V4.1 Flash Free)
- Branch/worktree: `feat/thai-menu-optimization` at `.worktrees/feat-thai-menu-optimization`
- Open PR: #21 feat/thai-menu-optimization → main (pushed, CI green as of last run)
- Delivered on branch: Thai dishes 9→120 (total 166); vision eval harness; H5 whole-package polish
  (a11y/contrast/dark-mode) + native camera fix; optional ModelScope vision backend
  (`VISION_PROVIDER=modelscope`, default still Gemini); H5 debug provider selector;
  5-model ModelScope comparison (`docs/model-comparison-2026-12-07.md`)
- Gates: pytest 1239 passed, ruff clean, mypy Success (38 files)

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
1. User uploads real Thai menu photos; run 397B vs Gemini (when network allows) on the same images.
2. Update `docs/model-comparison-2026-12-07.md` + `docs/vision-eval-2026-12-07.md` with real-photo
   results, then decide whether ModelScope stays debug-only.
3. Wait for PR #21 CI/review, merge, pull main, remove worktree/branch.
4. After merge: whole-package server redeploy dispatch; delete `.smoke/` stub.
