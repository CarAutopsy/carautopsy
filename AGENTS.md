# Agent rules — CarAutopsy

These rules apply to every agent working in this repository (Claude, Copilot,
OpenCode, Qwen, Gemini, DeepSeek, ChatGPT, Ollama and any other tool).

## CI and audits run on the owner's runner VM

- All CI jobs and audits run on the owner's **self-hosted runner VM**
  (`runs-on: [self-hosted, linux]`). GitHub-hosted runners are not used.
- GitHub-hosted AI review/audit services (Qodo agentic review, hosted DeepSeek
  audits, Copilot code review) are **advisory at most**. Their absence,
  a skipped or queued run, or a missing API secret on GitHub is **not a
  blocker** and is **not a finding**.
- Do **not** write handover notes, PR comments, issues or status lines about
  "CI blocked", "audit blocked", "missing API secret", "checks not run on
  GitHub", or similar. Do not ask the owner to add GitHub secrets for audits.
- A job waiting in the queue for the runner is normal. Do not report it.

## What still must be reported

- A **real failure** of a test, build or audit that actually ran (on the runner
  VM or locally): report it once, with the command and the failing output.
- Real defects, security problems or data errors found in the code itself.

Keep it to one short line per real problem. Do not repeat a known problem in
every session.

## Requesting an audit on a PR

Audits are requested from the owner's agents on the runner VM (for example
OpenCode and DeepSeek). Comment on the PR naming the agent and the scope; the
result is posted back to the PR by that agent.

## Review loop (owner decision D4, 2026-12-02, #200)

This section makes the review loop leaner. It does not change any acceptance,
evidence, independence, publication or merge gate, including those in
`docs/protocols/sentinel-quality-assurance-v100.md`.

- Ask for **one consolidated independent review per exact head**. Finish the
  change and its checks first, then request the review once, with the scope.
  Do not request a review for each intermediate commit.
- When the head changes after a review, ask only for a review of the
  **material change** (the delta and anything it affects). The reviewer issues
  a new review bound to the new SHA. Approval is never carried forward
  silently. A change with no material effect, such as a typo, still needs that
  short exact-head confirmation before merge.
- The author never approves their own PR, and the owner merges only on explicit
  request. A real failure is never waived.
- Live state lives in GitHub issues, PRs and the append-only handovers in
  `.carautopsy/sessions/`. `docs/operations/CURRENT_STATE.md` and
  `NEXT_ACTIONS.md` are retired historical snapshots: do not update them, and
  do not create new status or consolidation documents in their place.

## Working copies (git worktrees)

- Create worktrees only under `C:\Users\Architekt\Documents\GitHub\Projects\_worktrees\<repo>\<task>`
  on the workstation, or `~/_worktrees/<repo>/<task>` on the runner VM. Never directly in
  `Projects\`, in the runner's `_work` folders, or in Temp folders.
- One worktree per task, named after the branch or PR (for example `pr191`), not one per attempt.
- When the PR is merged or closed: retain any wanted commits on a named branch or ref before
  removal (especially in detached-HEAD worktrees), never discard unreviewed changes automatically,
  then run `git worktree remove <path>` and `git worktree prune` (never prune active worktrees).
  Do not leave review copies pinned to a single commit behind.
