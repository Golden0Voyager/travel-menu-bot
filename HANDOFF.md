# HANDOFF — travel_menu_bot

## Current State
- Date/tool: 2026-12-22, OpenCode
- Branch/worktree: `feat/h5-i18n` at `.worktrees/feat-h5-i18n` (from `main` @ 2c62c79);
  working tree changes not committed yet (waiting for user’s go to commit/PR).
- H5 multilingual (30 languages aligned with `settings.supported_languages`):
  - New `web/i18n.js` (`window.TMB_I18N = {languages, dict, tips}`), served by `GET /app/i18n.js`;
    132 UI keys × 30 langs, placeholder parity enforced by pytest; 28 non-zh tips × 8.
  - `web/index.html`: `#ui-lang-select` (instant switch, localStorage `tmb.lang`, PUT `ui_language`),
    `#lang-select` expanded to 30 native languages, browser-language detection, first-run target
    language auto-alignment when profile still has legacy `zh`, `html lang/dir` RTL for ar/he,
    localized allergens/attrs/safety/dynamic errors/history/detail, localized loading steps;
    non-zh loading page uses localized tips, zh/zh-tw keep original 386 trivia pool.
  - Design/plan: `docs/superpowers/specs/2026-12-22-h5-multilingual-design.md`,
    `docs/superpowers/plans/2026-12-22-h5-multilingual.md`.
- Gates: pytest 1251 passed; ruff clean; Node harnesses `dom-test-i18n.mjs`,
  `dom-test-allergen.mjs`, `dom-test-loading.mjs` all pass.

## Deploy State
- Hoody server `hoody-ca`: `/home/user/travel_menu_bot` currently on main @ 2c62c79
  (deployed 2026-12-22), supervisor `travel-menu-bot-api` on 127.0.0.1:8010.
- This branch (H5 i18n) not deployed yet; redeploy after merge/user confirmation.
- Reminder: server `CORS_ORIGINS` unset (localhost only), `PUBLIC_BASE_URL` may be stale.

## Blockers & Waiting Chains
- Awaiting user: review/commit branch and choose whether to merge + redeploy Hoody.
- Real-menu-photo retest of `Qwen/Qwen3.5-397B-A17B` vs Gemini pending (user collecting photos).

## Disproven Paths
- Guessing Michelin article slugs → 404; TAT site → 403. Use verified pages in
  `docs/thai-dishes-sources.md`.
- Thonburi font for Thai rendering → dotted marks; use Ayuthaya.
- Adding a ModelScope URL prefix to the Gemini endpoint → wrong protocol/auth; use the
  OpenAI-compatible endpoint in `ai_engine`.
- `MiniMax/MiniMax-M3` and `ZhipuAI/GLM-5.2` from `/v1/models` are not usable vision models;
  working IDs are `MiniMax-M3.1-Flash` / `GLM-5.3-Flash` (not listed) and
  `DeepSeek-V4.1-Flash-1017` (plain `-V4.1-Flash` has no provider).

## Exact Next Step
1. User reviews branch, commit per one-file-one-commit rule, open PR, merge after CI.
2. Redeploy Hoody with new `web/i18n.js` + `/app/i18n.js` route; smoke check `/app`, `/app/i18n.js`.
3. User uploads real Thai menu photos; run 397B vs Gemini when network allows; update eval docs.
4. Candidate next H5 task: expose `dislike` / `like` in H5 and pass through upload path.
