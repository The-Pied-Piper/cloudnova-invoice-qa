---
name: merge-pr
description: Check one pull request against the merge gates and squash-merge it if it passes. Use when given a PR number or link and asked to merge it or check whether it is ready.
---

# Merge one PR

Input: a PR number or link. You hold no state; read everything live from the host. The session that built a PR never merges it; run this skill in a fresh session or sub-agent.

## Steps

1. Read the PR: head sha, title, body, all comments, CI status, how far behind main, assignees and reviewers.
2. Check every gate below on the exact current head. Anything cleared on an older head does not count.
3. All gates pass: re-check "0 behind main" right before merging, then squash-merge. The squash message carries `Closes #n` if the ticket is finished, otherwise `Refs #n`.
4. Any gate fails: do not merge. Report each failed gate in one line (what is wrong, who must fix it). Change nothing on the PR.
5. Report: merged (with the commit), or not merged and why.

## Gates

- **Title and body:** title is "Part of #n: <ticket title>" (or the project's ticket form). Body follows the PR template and has a Track line (self-merge or review) with its basis. Body closes or references its ticket.
- **CI:** green on the exact head.
- **Up to date:** 0 behind main.
- **Reviewer sign-off:** every required role has a verdict comment on this PR with a role header, its model, and a last line `cleared <full 40-char head>` equal to the current head. Required roles: correctness, and architecture.
  - "Clean" or "approved" is not a verdict. A comment without the closing line, an edited comment, or one naming another head does not count.
  - If the head differs from the last cleared head only by a clean merge of main (the PR's own added and removed lines are identical), only correctness needs a fresh verdict on the new head. Any other change means all roles re-run.
- **Track:**
  - Self-merge: no owner approval needed.
  - Review ("for the owner's review"): needs the owner's go/lgtm attached to this PR, quoting its message id. Otherwise do not merge, and do not infer approval.
- **Main CI red:** merge nothing; tell the owner.

## Never

- Never edit a verdict comment or post one yourself.
- Never merge with a failing gate "because it is small".
- Never force-push or rewrite the branch.
