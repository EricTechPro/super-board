# Block exit template

`Blocked` is an exit ramp, not a workflow step. There is no `Skipped` column (removed in v3.0.0).

## When / who moves cards there

| Where | When | Who |
|---|---|---|
| Blocked | Card needs human action, or waits on another card | Any lane, from any workflow column |
| Done (closed as not planned) | Card dropped on purpose: out of scope, won't do | Any lane; 🤷 comment below |

Once moved, the card waits. **A card blocked only on other cards no longer waits for a human:**
the wave planner sweeps `Blocked` at the start of every wave, and any card whose `## Blocked by`
issues have all closed is moved back to `Ready` automatically, with a comment saying what cleared
it. Everything else — credentials, permissions, product decisions — still waits for a person.

That sweep is why the `blocked-by:` line below is mandatory. Before it existed, `Blocked` was
terminal: on 2026-08-20 five cards sat there long after their blockers had merged, because the only
record of what they were waiting for was English prose in a comment nobody re-read.

## Required Block comment template (mandatory on every transition into Blocked)

The bot must write a structured comment on **both the issue and the PR** (if a PR exists) explaining *why* it moved the card and *what it couldn't safely decide*. Exception: a 🙋 merge approval uses one canonical issue request below; the PR links to it without duplicating its machine lines. Format:

```
[<role>] [blocker] 🛑 blocked · <reason emoji> <one-line reason>
Card:        #<N> <title>
PR:          #<P> (if exists)
Reason tag:  <emoji from table below>
Why blocked: <concrete; 1 line — name the specific thing that is missing or wrong>
Evidence:    <the command + output, file:line, or error that shows it — not a paraphrase>
Checked:     <what the bot verified before blocking, so nobody re-checks it — or "-">
What blocks: <what specific external action would change this — credentials, perms, decisions>
Why I (bot) cannot decide:
             <one line explaining the decision the bot refuses to make on its own —
              "involves billing config; this is a customer money decision",
              "requires choosing between two valid auth providers; ambiguous from spec",
              "would drop a Postgres table; destructive, needs human sign-off">
To unblock:  <concrete action the human can take, in their own checklist form>
             [ ] <step 1>
             [ ] <step 2>
Owner:       <who acts next — "Eric", "repo admin", "design" — never "someone">
Move back:   drag this card to Ready after the steps above are done
blocked-by:  <comma-separated issue numbers, or "-" if nothing on this board clears it>
```

One line per field. The header is the comment header of writing-standard.md § 4: `<role>` is
the lane that writes it (`builder` · `qa` · `reviewer` · `collect` · `orchestrator`). The Block
template is the one comment allowed past 8 lines — its fields are what the human and the sweep
need. The reader is a human deciding in ten seconds whether this is theirs: lead with the fact,
show the evidence, name the owner. No narration of what the bot tried in what order. Run the
prose through `humanizer` when installed.

### The `blocked-by:` line is mandatory

Last line of the block, always present, machine-read. It sits alongside the other machine lines the
lanes already emit (`root-cause-hash:`, `gh-quota-on-exit:`, `move-mutation-result:`) and follows the
same rule: **prose above for the human, one parseable line below for the loop.**

- `blocked-by: 32, 91` — this card returns to `Ready` the moment both close. The sweep does it.
- `blocked-by: -` — nothing on this board clears it. It waits for a person, and the sweep leaves it
  alone. Use this for every `🔐`, `💳`, `🔑`, `🧑`, `🎨` and `🙋` block.
- `blocked-by: none` — no blockers. Only the release line below writes it; a Block comment never
  does.

Write the numbers alone. **Never `blocked-by: none — but #26 must merge first`**: a line that says
none and then names an issue is read as *no blocker* by the sweep and as *one blocker* by a human,
and the sweep is the one that acts. That exact shape shipped on a real board and is the reason
`super-board-deps.sh` refuses to guess at it.

The same rule governs the issue body's `## Blocked by` section, which is where the sweep looks when
a card has no block comment yet. Bullets of the form `- #N — why`, or a single `- None.` — nothing
else parses.

### Leaving Blocked: the release line

The newest `blocked-by:` line wins, and a `blocked-by: -` line outlives its block. After the person
answers and the card moves on, that `-` is still the newest line, so a card that comes back to
`Ready` reads as human-gated and the planner never runs it. So every comment that moves a card out
of `Blocked` (the wave-start sweep, a `resume` or `refreshApproval` move to Review), and every lane
comment that moves a card to `Ready`, ends with the card's **release line**:

```bash
tmp=$(mktemp)
python3 .claude/bin/super-board-github-read.py --kind issue -- issue view <N> --json number,title,body \
  | jq '[.]' > "$tmp"
.claude/bin/super-board-deps.sh --from "$tmp" | jq -r '."<N>".releaseLine'
```

It prints `blocked-by: 32, 91` (the issues in the body's `## Blocked by` section) or
`blocked-by: none`. A card whose release line names an open issue stays out of the plan until that
issue closes. `null` means the body's section is unreadable: post no line, and ask in the comment
for the `## Blocked by` section to be fixed.

A card dropped on purpose uses the same template with the header `[<role>] [report] 🤷 dropped ·
<reason>`, replaces `Why blocked` with `Why dropped` and `What blocks` with `Why out of scope`, is
closed as not planned (`gh issue close <N> --reason "not planned"`) and moves to Done.

## Reason emoji vocabulary

| Emoji | Class                       | Examples                                                                 |
|-------|-----------------------------|--------------------------------------------------------------------------|
| 🔐    | Credentials / secrets       | missing API key, expired token, no test login                            |
| 💳    | Billing / quota             | paid API rate-limit hit, free tier exhausted, requires plan upgrade      |
| 🔑    | Permissions / access        | gh scope denied, org admin required, write access missing                |
| ❓    | Ambiguity / spec gap        | two valid interpretations, AC contradicts PROJECT.md, dependency unclear |
| 🛡    | Safety / destructive        | would drop a table, would push to prod, would rotate live secrets        |
| 🧑    | Human review needed         | unresolved human PR comment, design decision, branding choice            |
| 🤷    | Out-of-scope                | wrong project, deferred to other milestone, manual-only ticket           |
| 📦    | Wrong-place                 | belongs on a different board / repo                                      |
| 🎨    | Pure design                 | no measurable AC; needs design pass first                                |
| 👯    | Duplicate                   | pre-flight: a merged PR already delivers it, or an open PR / card is building it |
| ⏳    | Sequenced                   | pre-flight: an open PR touches the same files — waits on the issue that PR closes |
| 🙋    | Needs you (human-only step) | merge gate exit 7 (merge_policy: money/auth/schema/size — review and merge it, or comment `done` to approve) or exit 8: a migration for a DB the robot may not touch, an allowed migrate command failed, a `needs-you:` step in the PR body, `migrations.human_steps` |

## 🙋 Needs you — a command only a human may run

There is no "Needs you" column: the card goes to **Blocked**, tagged 🙋, with the `needs-you`
label on the issue and the PR. Use it whenever the next step is a command the robot must not run
itself — the merge gate's exit 7 (merge_policy routes the merge to a human: review and merge
it yourself, or comment `done` to approve and let the next wave merge it) and exit 8 (migrations against a database outside `migrations.allowed_envs`,
an allowed migrate command that failed, a declared human step), or any lane that hits one.

Checklist first: the person sees what to do before why. The why and the evidence fold away.
Merge gate exit 7 (a human merges) has one item before `done`: `- [ ] Review and merge PR #<P>
(or comment done to approve it)`. Include any `needs-you:` commands printed with
that policy hold too: the approval covers those human steps as well as the code.

```
[reviewer] [blocker] 🙋 Your turn on #<N> — <title>
- [ ] Run `<exact command 1, copy-paste ready>` on the **<env>** database
- [ ] <exact command 2, if any>
- [ ] Comment `done` here
After a trusted human confirms this version, the next wave returns it to Review for verification.

<details><summary>Why, and what I checked</summary>

PR #<P> <one line — e.g. "adds prisma/migrations/0042_add_plan">. <env> isn't in the databases the robot may migrate.
Tests green on <base>@<sha>; migrated <test, staging>.
Evidence: <the gate's `needs-you:` lines, verbatim>
Reason tag: 🙋 needs you · Owner: <Eric | repo admin>
approval-request: <copy the gate's exact JSON here>
blocked-by: -
</details>
```

Example (what the person sees on GitHub):

> **🙋 Your turn on #812 — Add plan column**
> - [ ] Run `npx prisma migrate deploy` on the **live** database
> - [ ] Comment `done` here
>
> After a trusted human confirms this version, the next wave returns it to Review for verification.
> ▸ Why, and what I checked

The `Reason tag:` and `blocked-by: -` lines stay (inside the fold): the planner reads them
(`super-board-deps.sh` → `needsYou`, `humanGated`). The issue and the PR get the `needs-you` label.

**The checklist commands are exact.** Copy them from the gate's `needs-you: <command>` lines;
never paraphrase ("run the migration on prod"). A placeholder such as `<your live migrate command>`
means the config has no command for that env — say so in the fold and name the config key
(`migrations.commands.live`).

**Approval request.** Copy the gate's `approval-request:` line verbatim into this
issue comment. It records the full PR head and the exact policy/human steps being
confirmed. The issue must be linked by the PR's closing reference (`Closes #N`).
For a standalone PR, post the canonical request on the PR instead. Keep a single
request location: the PR's status comment links to the issue request and does not
repeat `Reason tag: 🙋` or `approval-request:`. Never edit a request after posting;
post a new one when the code, steps or actual human question changes. Do not
repost the same pending request on every poll or retry. Generic credential or
product blocks without a PR remain manual; a bare `done` does not automate them.

**Resume.** A human with current repository write, maintain or admin permission
comments `done` after the newest request, in the same thread. This supports a solo
owner approving their own PR. The planner verifies identity, permission, linked
PR and current full head before putting the card in `resume`; the Reviewer then
re-runs the merge gate. The gate also verifies the current policy and human steps,
re-verifies against the base, re-runs allowed migrations, and rechecks approval
just before merging. Changed code, a newer human block, edited evidence, missing
permissions or unreadable GitHub evidence keep it on hold. A still-failing command
also sends it back here. Old bare comments and `needs-you:done` labels never count;
legacy blocked cards need one fresh pinned request and a fresh human reply. Move
those legacy cards to Review once to generate it. If a PR changes while still
Blocked, the planner's `refreshApproval` sends it to Review to create the new
request automatically; it does not mark the new code approved.

**Trust boundary.** GitHub Bot accounts cannot supply human approval. GitHub cannot
distinguish a person from an agent using that person's token; agents must never
write the human's `done` response. The final approval check is a fresh snapshot;
GitHub atomically protects the head at merge, but does not lock issue comments.
A human can still merge a PR manually under the repository's normal rules.

## Hard rule

**The bot is forbidden from moving any card to Blocked, or dropping it to Done, *without* this full template populated. A 1-line "needs creds" comment is a contract violation and fails Reviewer's thread gate.**
