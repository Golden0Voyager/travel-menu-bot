# HANDOFF — travel_menu_bot

## Current State
- Date/tool: 2026-12-07, OpenCode (Tinsel Alpha Free)
- Branch/worktree: `feat/thai-menu-optimization` at `.worktrees/feat-thai-menu-optimization`
  (from baseline `c4559fa` on local main; main is ahead of `origin/main` (`a9de4bd`) by the
  H5-baseline commits — push pending network)
- Last merged PR: #11 (feat/improve-code-quality-and-test-coverage)
- Delivered on branch: Thai dishes 9→101 (total 147, sources in
  `docs/thai-dishes-sources.md`); Thai substring matching fix; vision eval harness
  (`scripts/eval_menu_vision.py`, mock proven); H5 whole-package polish incl. guest login +
  structured report (baseline) and a11y/contrast/dark-mode pass; screenshots in `docs/assets/`
- Gates at branch point: pytest 1231 passed (baseline 1224), coverage 98.09%,
  ruff clean, mypy Success (38 files)

## Blockers & Waiting Chains
- Live Gemini eval NOT run to completion: direct TCP to
  `generativelanguage.googleapis.com` times out from this machine (curl http 000, connect 0s,
  no proxy env). No completed request, no cost. Default model stays
  `gemini-3-flash-preview`, default size stays 1024px — see
  `docs/vision-eval-2026-12-07.md`.
- GitHub push/pull timed out earlier (443 connect fail): local main +13 and this branch
  are unpushed. Hoody server untouched (still 2026-12-06 snapshot), redeploy is a
  separate dispatch after merge.

## Disproven Paths
- Guessing Michelin article slugs → 404; TAT site → 403 to fetcher. Do not invent those URLs;
  use the verified search/collection/list pages recorded in `docs/thai-dishes-sources.md`.
- Thonburi font for Thai sample rendering → dotted combining marks; use Ayuthaya (harness default).
- Changing default vision model without live allergen-recall evidence (brief decision rule).

## Exact Next Step
1. Push `main` baseline commits + `feat/thai-menu-optimization`, open PR, wait CI.
2. When proxy/network allows Google API: rerun harness `--live` (3 candidates, 1024 vs 1536),
   only then revisit default model/size decision.
3. After merge: whole-package server redeploy dispatch (separate brief); delete `.smoke/` stub.
