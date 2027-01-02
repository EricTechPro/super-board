#!/usr/bin/env bash
# Tests super-board-merge-gate.sh — the merge mutex and the freshness gate.
# Scenarios 1-7 stop at or before the first `gh pr view`. Scenarios 8-13 run past
# it against a local bare `origin` and a `gh` stub on PATH, to pin the head guard.
#
# The gate exists because `mergeable: CLEAN` was trusted twice on 2026-08-20 and
# was wrong both times: the text did not conflict, but a shared interface had
# grown on the base since the branch was tested, so the merge would have turned
# the base branch red. These tests pin the two properties that prevent it — one
# merge at a time, and the proof happens under the lock.
set -euo pipefail
cd "$(dirname "$0")"
GATE="../scripts/super-board-merge-gate.sh"

fail() { echo "FAIL: $1" >&2; exit 1; }

setup() {  # $1 = verify_commands JSON array
  TMP=$(mktemp -d)
  export SB_GITHUB_HALT_FILE="$TMP/halt.json" SB_GITHUB_RETRY_DELAY=0
  mkdir -p "$TMP/bin"
  printf '#!/usr/bin/env bash\nexit 1\n' > "$TMP/bin/gh"
  chmod +x "$TMP/bin/gh"
  export PATH="$TMP/bin:$PATH"
  mkdir -p "$TMP/.claude/super-board/inflight"
  printf '{"base_branch":"staging","repo":{"path":"%s","remote":"https://github.com/x/y.git"},"verify_commands":%s}' \
    "$TMP" "${1:-[\"git diff --check\"]}" > "$TMP/c.json"
  LOCK="$TMP/.claude/super-board/inflight/merge.lock"
}
teardown() { rm -rf "$TMP"; }

# 1 — a held, fresh lock makes a second caller wait and then give up with 4.
#     Exit 4 is distinct on purpose: "someone else is merging" is not the same
#     answer as "this branch is broken", and the caller routes them differently.
setup
mkdir -p "$LOCK"; date +%s > "$LOCK/at"
RC=0; "$GATE" --config "$TMP/c.json" --pr 1 --lock-timeout 6 --stale-after 9999 >/dev/null 2>&1 || RC=$?
[ "$RC" -eq 4 ] || fail "a contended fresh lock should exit 4, got $RC"
[ -d "$LOCK" ] || fail "the loser must not delete the winner's lock"
teardown

# 2 — a lock older than --stale-after is reaped. A process that died holding it
#     would otherwise wedge every future merge on the board.
setup
mkdir -p "$LOCK"; echo $(( $(date +%s) - 99999 )) > "$LOCK/at"
OUT=$("$GATE" --config "$TMP/c.json" --pr 1 --lock-timeout 6 --stale-after 60 2>&1 || true)
echo "$OUT" | grep -q "reaping a lock abandoned" || fail "an abandoned lock should be reaped, got: $OUT"
teardown

# 3 — THE REGRESSION THIS FILE EXISTS FOR. --lock-timeout and --stale-after must
#     be independent. A caller willing to wait 20 minutes must NOT thereby decide
#     that a 20-minute-old lock is dead: that reaps the very merge it is queued
#     behind. With them collapsed into one number (the first implementation), a
#     lock aged just past the wait window was stolen.
setup
mkdir -p "$LOCK"; echo $(( $(date +%s) - 30 )) > "$LOCK/at"
OUT=$("$GATE" --config "$TMP/c.json" --pr 1 --lock-timeout 6 --stale-after 9999 2>&1 || true)
echo "$OUT" | grep -q "reaping" && fail "a 30s-old lock must survive a 6s waiter with stale-after 9999"
echo "$OUT" | grep -q "could not take the merge lock" || fail "the waiter should time out politely, got: $OUT"
teardown

# 4 — the default stale-after has an absolute floor, not just a multiple of the
#     wait. An impatient caller must not be able to reap by being impatient: with
#     only a 3x multiple, `--lock-timeout 6` outlived its own 18s threshold inside
#     the polling loop and stole a live lock.
setup
mkdir -p "$LOCK"; echo $(( $(date +%s) - 60 )) > "$LOCK/at"
OUT=$("$GATE" --config "$TMP/c.json" --pr 1 --lock-timeout 6 2>&1 || true)
echo "$OUT" | grep -q "reaping" && fail "a 60s-old lock must survive an impatient waiter (floor is 1800s)"
echo "$OUT" | grep -q "could not take the merge lock" || fail "the impatient waiter should time out, got: $OUT"
teardown

# 5 — missing verification is a setup halt, not permission to merge.
for commands in '[]' '["", " ", "\t\n"]' '["\u0000"]' '["git\u0000 diff --check"]'; do
  setup "$commands"
  RC=0; OUT=$("$GATE" --config "$TMP/c.json" --pr 1 --lock-timeout 6 2>&1) || RC=$?
  [ "$RC" -eq 9 ] || fail "unusable verification must exit 9, got $RC: $OUT"
  echo "$OUT" | grep -q 'verification-readiness' || fail "must name the setup problem"
  echo "$OUT" | grep -q 'verify_commands' || fail "must name the setting to repair"
  [ ! -d "$LOCK" ] || fail "readiness failure must not acquire the merge lock"
  [ ! -f "$TMP/halt.json" ] || fail "readiness failure must not attempt GitHub reads"
  teardown
done
setup
jq 'del(.verify_commands)' "$TMP/c.json" > "$TMP/missing.json"
RC=0; "$GATE" --config "$TMP/missing.json" --pr 1 >/dev/null 2>&1 || RC=$?
[ "$RC" -eq 9 ] || fail "missing verification must exit 9, got $RC"
teardown

# 6 — the lock is released on every exit path, including the failures above.
#     A gate that strands its own lock wedges the board it was written to protect.
setup
OUT=$("$GATE" --config "$TMP/c.json" --pr 1 --lock-timeout 6 2>&1 || true)
[ ! -d "$LOCK" ] || fail "the lock must be released on exit, even when the run fails"
teardown

# 7 — usage errors are distinct from operational ones, so a caller never reads a
#     typo as "the branch is broken".
setup
RC=0; "$GATE" --config "$TMP/c.json" >/dev/null 2>&1 || RC=$?
[ "$RC" -eq 64 ] || fail "a missing --pr should exit 64, got $RC"
RC=0; "$GATE" --config /nope/nope.json --pr 1 >/dev/null 2>&1 || RC=$?
[ "$RC" -eq 66 ] || fail "a missing config should exit 66, got $RC"
teardown

# ── Head guard (8-11). A real git origin with a `staging` base and a `feat`
#    branch; `gh` is a stub that reports feat's head and logs every call.
#    STUB_OID       — headRefOid `gh pr view` reports
#    STUB_OID_AFTER — headRefOid reported once a merge has been attempted
#    STUB_MERGE_RC  — exit code of `gh pr merge`
head_setup() {
  setup '["git diff --check"]'
  ORIGIN="$TMP/origin.git"; git init -q --bare "$ORIGIN"
  git -C "$TMP" init -q -b staging 2>/dev/null || { git -C "$TMP" init -q; git -C "$TMP" checkout -q -b staging; }
  git -C "$TMP" -c user.email=t@t -c user.name=t commit -q --allow-empty -m base
  git -C "$TMP" remote add origin "$ORIGIN"; git -C "$TMP" push -q origin staging
  git -C "$TMP" checkout -q -b feat
  git -C "$TMP" -c user.email=t@t -c user.name=t commit -q --allow-empty -m feat
  git -C "$TMP" push -q origin feat; git -C "$TMP" checkout -q staging
  SHA=$(git -C "$TMP" rev-parse feat)
  mkdir -p "$TMP/bin"; export GH_LOG="$TMP/gh.log"; : > "$GH_LOG"
  cat > "$TMP/bin/gh" <<'STUB'
#!/usr/bin/env bash
printf '%s\n' "$*" >> "$GH_LOG"
case "$1 $2" in
  "pr view")
    case "$*" in *state,mergeCommit*)
      [ "${STUB_STATE_FAIL:-0}" = 0 ] || { grep -q '^pr merge' "$GH_LOG" && exit 1; }
      state="${STUB_STATE:-OPEN}"; oid="$STUB_OID"
      if grep -q '^pr merge' "$GH_LOG"; then state="${STUB_STATE_AFTER:-OPEN}"; oid="${STUB_OID_AFTER:-$STUB_OID}"; fi
      jq -n --arg state "$state" --arg head "$oid" '{state:$state,headRefOid:$head,mergeCommit:(if $state=="MERGED" then {oid:$head} else null end)}'; exit 0 ;;
    esac
    case "$*" in *closingIssuesReferences,headRefName*)
      [ "${STUB_LINKS_FAIL:-0}" = 0 ] || exit 1
      links='{"closingIssuesReferences":[],"headRefName":"feat"}'
      printf '%s
' "${STUB_LINKS:-$links}"; exit 0 ;;
    esac
    case "$*" in *labels*)
      if [ -n "${STUB_META_AFTER:-}" ] && [ -f "$STUB_VERIFIED" ]; then printf '%s\n' "$STUB_META_AFTER"; exit 0; fi
      if [ -n "${STUB_META:-}" ]; then printf '%s\n' "$STUB_META"; else echo '{"files":[],"labels":[],"body":"","additions":0,"deletions":0,"changedFiles":0}'; fi
      exit 0 ;; esac
    oid="$STUB_OID"; grep -q '^pr merge' "$GH_LOG" && oid="${STUB_OID_AFTER:-$STUB_OID}"
    echo "feat $oid" ;;
  "pr merge") exit "${STUB_MERGE_RC:-0}" ;;
  "issue view") none='{"labels":[]}'; printf '%s
' "${STUB_ISSUE:-$none}" ;;
  "pr diff")
    [ "${STUB_DIFF_FAIL:-0}" = 0 ] || exit 1
    if [ -n "${STUB_DIFF:-}" ]; then printf '%b' "$STUB_DIFF"; exit 0; fi
    python3 - <<'DIFF'
import json, os
m = json.loads(os.environ.get('STUB_META') or '{"files":[],"additions":0,"deletions":0}')
for i, f in enumerate(m.get('files', [])):
    p = f['path']; print(f'diff --git a/{p} b/{p}\n--- a/{p}\n+++ b/{p}')
    added = m.get('additions', 0) if i == 0 else 0
    removed = m.get('deletions', 0) if i == 0 else 0
    if added or removed:
        print(f'@@ -1,{removed} +1,{added} @@')
        print(''.join('-old\n' for _ in range(removed)) + ''.join('+new\n' for _ in range(added)), end='')
DIFF
    ;;
  "api repos/"*/check-runs*)
    none='[{"total_count":0,"check_runs":[]}]'
    printf '%s
' "${STUB_CHECKS:-$none}" ;;
  "api graphql")
    jq -n --arg head "$STUB_OID" '[{data:{repository:{defaultBranchRef:{name:"main"},pullRequest:{headRefOid:$head,state:"OPEN",baseRefName:"main",body:"",closingIssuesReferences:{pageInfo:{hasNextPage:false,endCursor:null},nodes:[{number:42,repository:{nameWithOwner:"x/y"}}]}}}}}]' ;;
  "api --paginate")
    [ "${STUB_APPROVAL:-0}" = 1 ] || { echo '[[]]'; exit 0; }
    case "$*" in
      */issues/42/comments*) cat "$STUB_COMMENTS" ;;
      */issues/1/comments*) echo '[[]]' ;;
      *) exit 1 ;;
    esac ;;
  "api repos/x/y/collaborators/owner/permission")
    [ "${STUB_PERMISSION_FAIL:-0}" = 0 ] || exit 1
    echo '{"permission":"admin"}' ;;
  *) exit 1 ;;
esac
STUB
  chmod +x "$TMP/bin/gh"
}
gate() { SB_GITHUB_RETRY_DELAY=0 SB_GITHUB_HALT_FILE="$TMP/halt.json" PATH="$TMP/bin:$PATH" "$GATE" --config "$TMP/c.json" --pr 1 --lock-timeout 6 "$@"; }

# 8 — head moved after review: the reviewed sha no longer matches the PR head.
#     Exit 6, and no merge is attempted on evidence gathered for another commit.
head_setup
RC=0; STUB_OID="$SHA" gate --expect-head deadbeef >/dev/null 2>&1 || RC=$?
[ "$RC" -eq 6 ] || fail "a moved head should exit 6, got $RC"
grep -q '^pr merge' "$GH_LOG" && fail "no merge may be attempted when the head moved"
teardown

# 9 — head unchanged: merge pins the reviewed commit with --match-head-commit.
head_setup
RC=0; STUB_OID="$SHA" gate --expect-head "$SHA" >/dev/null 2>&1 || RC=$?
[ "$RC" -eq 0 ] || fail "a matching head should merge (exit 0), got $RC"
grep -q -- "--match-head-commit $SHA" "$GH_LOG" || fail "merge must pass --match-head-commit $SHA, got: $(cat "$GH_LOG")"
teardown

# 9b — the squash message: --subject and --body-file reach `gh pr merge` (writing standard).
head_setup
printf -- '- 413 shows the size message\nCloses #1\n' > "$TMP/msg.md"
RC=0; STUB_OID="$SHA" gate --expect-head "$SHA" --subject "🐛 [fix] receipts: show a size error" --body-file "$TMP/msg.md" >/dev/null 2>&1 || RC=$?
[ "$RC" -eq 0 ] || fail "a merge with a subject should exit 0, got $RC"
grep -q -- "--subject 🐛 \[fix\] receipts: show a size error" "$GH_LOG" || fail "merge must pass --subject, got: $(cat "$GH_LOG")"
grep -q -- "--body-file $TMP/msg.md" "$GH_LOG" || fail "merge must pass --body-file, got: $(cat "$GH_LOG")"
RC=0; STUB_OID="$SHA" gate --expect-head "$SHA" --body-file /nope.md >/dev/null 2>&1 || RC=$?
[ "$RC" -eq 66 ] || fail "an unreadable --body-file should exit 66, got $RC"
teardown

# 10 — a push lands during verification: GitHub refuses the pinned merge and the
#      head has moved, so this is void evidence (6), not branch protection (3).
head_setup
RC=0; STUB_OID="$SHA" STUB_OID_AFTER=cafef00dcafef00dcafef00dcafef00dcafef00d STUB_MERGE_RC=1 gate --expect-head "$SHA" >/dev/null 2>&1 || RC=$?
[ "$RC" -eq 6 ] || fail "a head that moved mid-gate should exit 6, got $RC"
teardown

# 11 — same refusal with the head unchanged is still GitHub saying no (3).
head_setup
RC=0; STUB_OID="$SHA" STUB_MERGE_RC=1 gate --expect-head "$SHA" >/dev/null 2>&1 || RC=$?
[ "$RC" -eq 79 ] || fail "unconfirmed merge must pause for reconciliation, got $RC"
teardown

# A lost merge response is reconciled, never blindly repeated.
head_setup
RC=0; STUB_OID="$SHA" STUB_STATE_AFTER=MERGED STUB_MERGE_RC=1 gate --expect-head "$SHA" >/dev/null 2>&1 || RC=$?
[ "$RC" -eq 0 ] || fail "GitHub-confirmed lost merge response must report merged"
[ "$(grep -c '^pr merge' "$GH_LOG")" -eq 1 ] || fail "merge mutation must only run once"
teardown
head_setup
RC=0; STUB_OID="$SHA" STUB_STATE_FAIL=1 STUB_MERGE_RC=1 gate --expect-head "$SHA" >/dev/null 2>&1 || RC=$?
[ "$RC" -eq 79 ] || fail "unreadable merge outcome must halt"
[ "$(grep -c '^pr merge' "$GH_LOG")" -eq 1 ] || fail "unknown merge outcome must not replay mutation"
teardown

# 12 — post-merge cleanup: when the cleanup-wt hook is installed the gate runs it with
#      --post-merge --base <base> after a merge, and its failure never fails the
#      merge that already happened.
head_setup
mkdir -p "$TMP/.claude/hooks"
printf 'import sys\nopen("%s/cleanup.args","w").write(" ".join(sys.argv[1:]))\nsys.exit(1)\n' "$TMP" \
  > "$TMP/.claude/hooks/cleanup-wt.py"
RC=0; STUB_OID="$SHA" gate --expect-head "$SHA" >/dev/null 2>&1 || RC=$?
[ "$RC" -eq 0 ] || fail "a failing cleanup must not fail the merge, got $RC"
grep -q -- "--post-merge --base staging" "$TMP/cleanup.args" 2>/dev/null \
  || fail "cleanup-wt should run with --post-merge --base staging, got: $(cat "$TMP/cleanup.args" 2>/dev/null)"
teardown

# 13 — a refused merge never cleans up. (Scenario 9 is the no-cleanup-wt path.)
head_setup
mkdir -p "$TMP/.claude/hooks"
printf 'open("%s/cleanup.ran","w")\n' "$TMP" > "$TMP/.claude/hooks/cleanup-wt.py"
RC=0; STUB_OID="$SHA" STUB_MERGE_RC=1 gate --expect-head "$SHA" >/dev/null 2>&1 || RC=$?
[ "$RC" -eq 79 ] || fail "an unconfirmed merge should halt, got $RC"
[ ! -f "$TMP/cleanup.ran" ] || fail "cleanup must not run when the merge was refused"
teardown

# ── Merge policy and migrations (14-25). Same origin and stub; STUB_META is the
#    `gh pr view --json labels,files,…` answer, STUB_DIFF the `gh pr diff` text.
cfgset() { jq "$1" "$TMP/c.json" > "$TMP/c2.json" && mv "$TMP/c2.json" "$TMP/c.json"; }
meta() {  # $1 labels csv, $2 files csv, $3 body, $4 size
  jq -cn --arg l "$1" --arg f "$2" --arg b "${3:-}" --argjson n "${4:-1}" \
    '{labels: ($l | split(",") | map(select(. != "") | {name: .})),
      files:  ($f | split(",") | map(select(. != "") | {path: .})),
      additions: $n, deletions: 0, body: $b} | .changedFiles = (.files | length)'
}

# Required policy evidence: an unavailable diff must halt before migrations or merge.
head_setup
cfgset ".migrations = {allowed_envs: [\"staging\"], target_env: \"staging\", commands: {staging: \"touch $TMP/ran\"}}"
RC=0; SB_GITHUB_RETRY_DELAY=0 STUB_DIFF_FAIL=1 STUB_OID="$SHA" STUB_META="$(meta "" supabase/migrations/1.sql)" gate --expect-head "$SHA" >/dev/null 2>&1 || RC=$?
[ "$RC" -eq 79 ] || fail "failed required diff must halt run (79), got $RC"
[ ! -f "$TMP/ran" ] || fail "no migration may run without policy evidence"
grep -q '^pr merge' "$GH_LOG" && fail "no merge may run without policy evidence"
[ "$(grep -c '^pr diff' "$GH_LOG")" -eq 3 ] || fail "exactly three failed read attempts"
teardown

# 14 — a money label: a human merges. Exit 7, the category is named, no merge.
head_setup
RC=0; OUT=$(STUB_OID="$SHA" STUB_META="$(meta money src/x.ts)" gate --expect-head "$SHA" 2>/dev/null) || RC=$?
[ "$RC" -eq 7 ] || fail "a money label should exit 7, got $RC"
echo "$OUT" | grep -q "^human-gate: money — label money" || fail "exit 7 must name the category, got: $OUT"
grep -q '^pr merge' "$GH_LOG" && fail "no merge may be attempted on a human-gated PR"
teardown

# 14b — an `auth` label on the issue the PR closes gates the PR too, found from
#       the closing references or the branch's issue-<N>- prefix; a linked-issue
#       read that keeps failing halts the run instead of merging.
head_setup
RC=0; OUT=$(STUB_OID="$SHA" STUB_LINKS='{"closingIssuesReferences":[{"number":41}],"headRefName":"feat"}'   STUB_ISSUE='{"labels":[{"name":"auth"}]}' STUB_META="$(meta "" src/x.ts)" gate --expect-head "$SHA" 2>/dev/null) || RC=$?
[ "$RC" -eq 7 ] || fail "an auth label on the closed issue should exit 7, got $RC"
echo "$OUT" | grep -q "^human-gate: auth — label auth on issue #41" || fail "exit 7 must name the linked issue, got: $OUT"
grep -q '^pr merge' "$GH_LOG" && fail "no merge may be attempted when the closed issue is human-gated"
RC=0; STUB_OID="$SHA" STUB_LINKS='{"closingIssuesReferences":[],"headRefName":"issue-41-x"}'   STUB_ISSUE='{"labels":[{"name":"money"}]}' STUB_META="$(meta "" src/x.ts)" gate --expect-head "$SHA" >/dev/null 2>&1 || RC=$?
[ "$RC" -eq 7 ] || fail "a money label on the branch's issue should exit 7, got $RC"
RC=0; SB_GITHUB_RETRY_DELAY=0 STUB_OID="$SHA" STUB_LINKS_FAIL=1 STUB_META="$(meta "" src/x.ts)" gate --expect-head "$SHA" >/dev/null 2>&1 || RC=$?
[ "$RC" -eq 79 ] || fail "a failed linked-issue read must halt the run (79), got $RC"
grep -q '^pr merge' "$GH_LOG" && fail "no merge may be attempted when linked issues are unreadable"
teardown

# 14c — a red GitHub check on the pinned head stops the merge after the gate's own
#       proof (exit 11, the check named); a check still running past
#       --checks-timeout leaves it for the next wave (exit 12).
head_setup
red='[{"total_count":1,"check_runs":[{"name":"frontend","status":"completed","conclusion":"failure","html_url":"https://github.com/acme/widgets/actions/runs/1/job/2"}]}]'
RC=0; OUT=$(STUB_OID="$SHA" STUB_CHECKS="$red" gate --expect-head "$SHA" 2>/dev/null) || RC=$?
[ "$RC" -eq 11 ] || fail "a failed GitHub check should exit 11, got $RC"
echo "$OUT" | grep -q "^ci-check: frontend — failure" || fail "exit 11 must name the check, got: $OUT"
grep -q '^pr merge' "$GH_LOG" && fail "no merge may be attempted while a check is red"
busy='[{"total_count":1,"check_runs":[{"name":"frontend","status":"in_progress","conclusion":null}]}]'
RC=0; STUB_OID="$SHA" STUB_CHECKS="$busy" gate --expect-head "$SHA" --checks-timeout 0 >/dev/null 2>&1 || RC=$?
[ "$RC" -eq 12 ] || fail "a check still running at the limit should exit 12, got $RC"
grep -q '^pr merge' "$GH_LOG" && fail "no merge may be attempted while a check is running"
teardown

# 15 — an auth path, by glob; merge_policy.default human; a diff over auto_max_lines.
head_setup
RC=0; STUB_OID="$SHA" STUB_META="$(meta "" src/auth/session.ts)" gate --expect-head "$SHA" >/dev/null 2>&1 || RC=$?
[ "$RC" -eq 7 ] || fail "a path under **/auth/** should exit 7, got $RC"
cfgset '.merge_policy = {default: "human"}'
RC=0; STUB_OID="$SHA" STUB_META="$(meta "" src/x.ts)" gate --expect-head "$SHA" >/dev/null 2>&1 || RC=$?
[ "$RC" -eq 7 ] || fail "merge_policy.default human should exit 7, got $RC"
cfgset '.merge_policy = {default: "auto", auto_max_lines: 100}'
RC=0; OUT=$(STUB_OID="$SHA" STUB_META="$(meta "" src/x.ts "" 400)" gate --expect-head "$SHA" 2>/dev/null) || RC=$?
[ "$RC" -eq 7 ] || fail "400 lines over auto_max_lines 100 should exit 7, got $RC"
echo "$OUT" | grep -q "human-gate: size" || fail "the size gate must say so, got: $OUT"
teardown

# 15b — the size cap defaults to 400 changed lines: 401 gates ("big PR"), 400
#       merges, and auto_max_lines 0 turns the cap off.
head_setup
RC=0; OUT=$(STUB_OID="$SHA" STUB_META="$(meta "" src/x.ts "" 401)" gate --expect-head "$SHA" 2>/dev/null) || RC=$?
[ "$RC" -eq 7 ] || fail "401 lines over the default cap 400 should exit 7, got $RC"
echo "$OUT" | grep -q "human-gate: size — big PR — please review" || fail "the size gate must say big PR, got: $OUT"
RC=0; STUB_OID="$SHA" STUB_META="$(meta "" src/x.ts "" 400)" gate --expect-head "$SHA" >/dev/null 2>&1 || RC=$?
[ "$RC" -eq 0 ] || fail "400 lines is at the default cap and should merge, got $RC"
cfgset '.merge_policy = {auto_max_lines: 0}'
RC=0; STUB_OID="$SHA" STUB_META="$(meta "" src/x.ts "" 5000)" gate --expect-head "$SHA" >/dev/null 2>&1 || RC=$?
[ "$RC" -eq 0 ] || fail "auto_max_lines 0 should turn the size cap off, got $RC"
teardown

# 15d — a non-Claude host (config `host` only) merges by hand unless
#       merge_policy.default is "auto"; claude, no host and an explicit auto merge.
head_setup
for h in codex opencode; do
  cfgset ".host = \"$h\" | del(.merge_policy)"
  RC=0; OUT=$(STUB_OID="$SHA" STUB_META="$(meta "" src/x.ts)" gate --expect-head "$SHA" 2>/dev/null) || RC=$?
  [ "$RC" -eq 7 ] || fail "host $h with no merge_policy.default should exit 7, got $RC"
  echo "$OUT" | grep -q "^human-gate: default — host $h: auto-merge not turned on" || fail "host $h gate must say why, got: $OUT"
done
grep -q '^pr merge' "$GH_LOG" && fail "no merge may run on a non-Claude host without auto"
cfgset '.host = "codex" | .merge_policy = {default: "auto"}'
RC=0; STUB_OID="$SHA" STUB_META="$(meta "" src/x.ts)" gate --expect-head "$SHA" >/dev/null 2>&1 || RC=$?
[ "$RC" -eq 0 ] || fail "host codex with merge_policy.default auto should merge, got $RC"
teardown
T15=$(mktemp -d); printf '%s' "$(meta "" src/x.ts)" > "$T15/m.json"
for c in '{"host":"claude"}' '{}' '{"host":"claude","merge_policy":{}}' '{"host":"opencode","merge_policy":{"default":"auto"}}'; do
  echo "$c" > "$T15/c.json"
  python3 ../scripts/super-board-merge-policy.py --config "$T15/c.json" --meta "$T15/m.json" --diff /dev/null \
    | jq -e '.human == []' >/dev/null || fail "config $c should leave a small clean PR ungated"
done
for c in '{"host":"codex"}' '{"host":"opencode","merge_policy":{"auto_max_lines":0}}'; do
  echo "$c" > "$T15/c.json"
  python3 ../scripts/super-board-merge-policy.py --config "$T15/c.json" --meta "$T15/m.json" --diff /dev/null \
    | jq -e '.human | length == 1 and .[0].category == "default"' >/dev/null \
    || fail "config $c should add one default human entry"
done
rm -rf "$T15"

# 15c — lockfiles, snapshots and generated files do not count toward the cap;
#       migration SQL is left out and reported separately; size_exclude is
#       configurable ([] counts everything).
head_setup
BIG=$(jq -cn '{labels: [], body: "", additions: 2300, deletions: 0, files: [
  {path: "src/x.ts", additions: 300, deletions: 0},
  {path: "package-lock.json", additions: 900, deletions: 0},
  {path: "src/__snapshots__/x.test.ts.snap", additions: 500, deletions: 0},
  {path: "src/api/__generated__/types.ts", additions: 400, deletions: 0},
  {path: "db/migrations/001_add.sql", additions: 200, deletions: 0}], changedFiles: 5}')
cfgset '.migrations = {allowed_envs: ["test"], target_env: "test", commands: {test: "true"}}'
RC=0; STUB_OID="$SHA" STUB_META="$BIG" gate --expect-head "$SHA" >/dev/null 2>&1 || RC=$?
[ "$RC" -eq 0 ] || fail "300 counted lines (rest excluded) should merge, got $RC"
cfgset '.merge_policy = {auto_max_lines: 250}'
RC=0; OUT=$(STUB_OID="$SHA" STUB_META="$BIG" gate --expect-head "$SHA" 2>/dev/null) || RC=$?
[ "$RC" -eq 7 ] || fail "300 counted lines over cap 250 should exit 7, got $RC"
echo "$OUT" | grep -q "300 changed lines > auto_max_lines 250 (+200 migration lines counted separately)" \
  || fail "size gate should count 300 and report migration lines separately, got: $OUT"
cfgset '.merge_policy = {size_exclude: []}'
RC=0; STUB_OID="$SHA" STUB_META="$BIG" gate --expect-head "$SHA" >/dev/null 2>&1 || RC=$?
[ "$RC" -eq 7 ] || fail "size_exclude [] should count the lockfile and exit 7, got $RC"
teardown

# 16 — a destructive keyword counts in an ADDED line only. Deleting a DROP TABLE
#      is not adding one.
head_setup
RC=0; STUB_OID="$SHA" STUB_META="$(meta "" db/x.sql)" STUB_DIFF='diff --git a/src/x.ts b/src/x.ts\n--- a/src/x.ts\n+++ b/src/x.ts\n@@ -0,0 +1 @@\n+DROP TABLE users;\n' gate --expect-head "$SHA" >/dev/null 2>&1 || RC=$?
[ "$RC" -eq 7 ] || fail "an added DROP TABLE should exit 7 (schema), got $RC"
RC=0; STUB_OID="$SHA" STUB_META="$(meta "" db/x.sql | jq ' .additions=0 | .deletions=1')" STUB_DIFF='diff --git a/db/x.sql b/db/x.sql\n--- a/db/x.sql\n+++ b/db/x.sql\n@@ -1 +0,0 @@\n-DROP TABLE users;\n' gate --expect-head "$SHA" >/dev/null 2>&1 || RC=$?
[ "$RC" -eq 0 ] || fail "a removed DROP TABLE must not gate, got $RC"
teardown

# 16b — a stale UI label cannot approve a policy gate.
head_setup
RC=0; STUB_OID="$SHA" STUB_META="$(meta money,needs-you:done src/x.ts)" gate --expect-head "$SHA" >/dev/null 2>&1 || RC=$?
[ "$RC" -eq 7 ] || fail "a needs-you:done label alone must not authorize a policy bypass, got $RC"
teardown

# 16c — a trusted done confirms the request emitted for the exact current head.
# The request exists before the human comment; processing never binds old done
# to whatever head happens to exist now.
head_setup
export STUB_APPROVAL=1 STUB_COMMENTS="$TMP/comments.json"
echo '[[]]' > "$STUB_COMMENTS"
OUT=$(STUB_OID="$SHA" STUB_META="$(meta money src/x.ts)" gate --expect-head "$SHA" 2>/dev/null || true)
REQUEST=$(echo "$OUT" | sed -n 's/^approval-request: //p')
[ -n "$REQUEST" ] || fail "a hold must emit a pinned request"
make_approval() {
  jq -n --argjson request "$REQUEST" '[[
    {id:1,body:("Reason tag: 🙋 needs you\napproval-request: " + ($request|tojson)),created_at:"2026-10-03T00:00:01Z",updated_at:"2026-10-03T00:00:01Z",user:{login:"owner",type:"User"}},
    {id:2,body:"done",created_at:"2026-10-03T00:00:02Z",updated_at:"2026-10-03T00:00:02Z",user:{login:"owner",type:"User"}}
  ]]' > "$STUB_COMMENTS"
}
make_approval
RC=0; STUB_OID="$SHA" STUB_META="$(meta money src/x.ts)" gate --expect-head "$SHA" >/dev/null 2>&1 || RC=$?
[ "$RC" -eq 0 ] || fail "current trusted approval must merge, got $RC"
: > "$GH_LOG"
# A later code version cannot reuse the same human's done.
REQUEST=$(echo "$REQUEST" | jq '.head = "aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa"')
make_approval
RC=0; STUB_OID="$SHA" STUB_META="$(meta money,needs-you:done src/x.ts)" gate --expect-head "$SHA" >/dev/null 2>&1 || RC=$?
[ "$RC" -eq 7 ] || fail "old-head approval must hold, got $RC"
grep -q '^pr merge' "$GH_LOG" && fail "old approval must never reach merge"
# Neither unreadable authority nor a newer human block can authorize.
REQUEST=$(echo "$REQUEST" | jq --arg head "$SHA" '.head=$head')
make_approval
RC=0; STUB_PERMISSION_FAIL=1 STUB_OID="$SHA" STUB_META="$(meta money src/x.ts)" gate --expect-head "$SHA" >/dev/null 2>&1 || RC=$?
[ "$RC" -eq 79 ] || fail "unreadable authority must halt, got $RC"
rm -f "$SB_GITHUB_HALT_FILE"  # next test starts a separate recovered run
jq '.[0] += [{id:3,body:"Reason tag: 🙋 new decision",created_at:"2026-10-03T00:00:03Z",updated_at:"2026-10-03T00:00:03Z",user:{login:"owner",type:"User"}}]' "$STUB_COMMENTS" > "$TMP/new.json"
mv "$TMP/new.json" "$STUB_COMMENTS"
RC=0; STUB_OID="$SHA" STUB_META="$(meta money,needs-you:done src/x.ts)" gate --expect-head "$SHA" >/dev/null 2>&1 || RC=$?
[ "$RC" -eq 7 ] || fail "new human block must revoke prior approval, got $RC"
# Verify takes time: a same-head body edit adds a new human step during it.
make_approval
export STUB_VERIFIED="$TMP/verified"
jq --arg cmd "touch $STUB_VERIFIED" '.verify_commands=[$cmd]' "$TMP/c.json" > "$TMP/new.json"
mv "$TMP/new.json" "$TMP/c.json"
RC=0; STUB_META_AFTER="$(meta money src/x.ts 'needs-you: run a new command')" STUB_OID="$SHA" STUB_META="$(meta money src/x.ts)" gate --expect-head "$SHA" >/dev/null 2>&1 || RC=$?
[ "$RC" -eq 7 ] || fail "changed human steps during verify must revoke approval, got $RC"
grep -q '^pr merge' "$GH_LOG" && fail "stale approval after verification must not merge"
unset STUB_APPROVAL STUB_COMMENTS STUB_VERIFIED
teardown

# 16d — head-bound approval also covers a declared human-only command; label
# changes cannot grant it, and a later human request during verification revokes it.
head_setup
export STUB_APPROVAL=1 STUB_COMMENTS="$TMP/comments.json"
echo '[[]]' > "$STUB_COMMENTS"
OUT=$(STUB_OID="$SHA" STUB_META="$(meta '' src/x.ts 'needs-you: confirm live setting')" gate --expect-head "$SHA" 2>/dev/null || true)
REQUEST=$(echo "$OUT" | sed -n 's/^approval-request: //p')
make_approval
RC=0; STUB_OID="$SHA" STUB_META="$(meta '' src/x.ts 'needs-you: confirm live setting')" gate --expect-head "$SHA" >/dev/null 2>&1 || RC=$?
[ "$RC" -eq 0 ] || fail "trusted confirmation of current human step must merge, got $RC"
: > "$GH_LOG"
cat > "$TMP/new-block.py" <<'NEWBLOCK'
import json, os
p=os.environ["STUB_COMMENTS"]
x=json.load(open(p))
x[0].append({"id":3,"body":"Reason tag: 🙋 a new human decision","created_at":"2026-10-03T00:00:03Z","updated_at":"2026-10-03T00:00:03Z","user":{"login":"owner","type":"User"}})
with open(p,"w") as f: json.dump(x,f)
NEWBLOCK
jq --arg cmd "python3 $TMP/new-block.py" '.verify_commands=[$cmd]' "$TMP/c.json" > "$TMP/new.json"
mv "$TMP/new.json" "$TMP/c.json"
RC=0; STUB_OID="$SHA" STUB_META="$(meta '' src/x.ts 'needs-you: confirm live setting')" gate --expect-head "$SHA" >/dev/null 2>&1 || RC=$?
[ "$RC" -eq 8 ] || fail "a newer human request during verification must hold, got $RC"
grep -q '^pr merge' "$GH_LOG" && fail "revoked human approval must not reach merge"
unset STUB_APPROVAL STUB_COMMENTS
teardown

# 17 — custom categories replace the defaults: with always_human = {} a money
#      label merges.
head_setup
cfgset '.merge_policy = {always_human: {}}'
RC=0; STUB_OID="$SHA" STUB_META="$(meta money src/x.ts)" gate --expect-head "$SHA" >/dev/null 2>&1 || RC=$?
[ "$RC" -eq 0 ] || fail "always_human {} should let a money label merge, got $RC"
teardown

# 18 — a migration whose target env is allowed: the gate runs the configured
#      command for each allowed env, then merges.
head_setup
cfgset ".migrations = {allowed_envs: [\"test\",\"staging\"], target_env: \"staging\",
        commands: {test: \"touch $TMP/ran-test\", staging: \"touch $TMP/ran-staging\"}}"
RC=0; STUB_OID="$SHA" STUB_META="$(meta "" supabase/migrations/001_add.sql)" gate --expect-head "$SHA" >/dev/null 2>&1 || RC=$?
[ "$RC" -eq 0 ] || fail "an allowed migration should merge, got $RC"
[ -f "$TMP/ran-test" ] && [ -f "$TMP/ran-staging" ] || fail "both allowed migrate commands should have run"
teardown

# 19 — the target env is NOT allowed (live): 🙋 exit 8 with the exact command,
#      no merge. The allowed env still ran, so the human has one step left.
head_setup
cfgset ".migrations = {allowed_envs: [\"staging\"], target_env: \"live\",
        commands: {staging: \"touch $TMP/ran-staging\", live: \"npm run db:migrate:live\"}}"
RC=0; OUT=$(STUB_OID="$SHA" STUB_META="$(meta "" prisma/migrations/2026/migration.sql)" gate --expect-head "$SHA" 2>/dev/null) || RC=$?
[ "$RC" -eq 8 ] || fail "a migration for a disallowed env should exit 8, got $RC"
echo "$OUT" | grep -q "^needs-you: npm run db:migrate:live" || fail "exit 8 must print the exact command, got: $OUT"
[ -f "$TMP/ran-staging" ] || fail "the allowed env should still migrate"
grep -q '^pr merge' "$GH_LOG" && fail "no merge while a human step is open"
teardown

# 20 — a UI label cannot confirm that human-only steps ran.
head_setup
cfgset ".migrations = {allowed_envs: [\"staging\"], target_env: \"live\",
        commands: {staging: \"true\", live: \"npm run db:migrate:live\"}}"
RC=0; STUB_OID="$SHA" STUB_META="$(meta needs-you:done prisma/migrations/2026/migration.sql)" gate --expect-head "$SHA" >/dev/null 2>&1 || RC=$?
[ "$RC" -eq 8 ] || fail "a needs-you:done label alone must not confirm human steps, got $RC"
teardown

# 21 — an allowed migrate command that FAILS is a needs-you, and needs-you:done
#      does not excuse a command that is failing right now.
head_setup
cfgset '.migrations = {allowed_envs: ["staging"], target_env: "staging", commands: {staging: "exit 3"}}'
RC=0; OUT=$(STUB_OID="$SHA" STUB_META="$(meta needs-you:done drizzle/0001.sql)" gate --expect-head "$SHA" 2>/dev/null) || RC=$?
[ "$RC" -eq 8 ] || fail "a failing migrate command should exit 8, got $RC"
echo "$OUT" | grep -q "staging: failed in the merge gate" || fail "the failure must be named, got: $OUT"
teardown

# 22 — a human-only step declared in the PR body, on a PR with no migrations.
head_setup
RC=0; OUT=$(STUB_OID="$SHA" STUB_META="$(meta "" src/x.ts 'Notes
needs-you: `npm run backfill -- --env live`')" gate --expect-head "$SHA" 2>/dev/null) || RC=$?
[ "$RC" -eq 8 ] || fail "a needs-you: line in the body should exit 8, got $RC"
echo "$OUT" | grep -q "^needs-you: npm run backfill -- --env live" || fail "the declared step must be printed, got: $OUT"
teardown

# 22b — the status block carries needs-you inside its alert (writing-standard.md § 2).
head_setup
RC=0; OUT=$(STUB_OID="$SHA" STUB_META="$(meta "" src/x.ts '<!-- sb:status -->
> [!WARNING]
> 🛑 Blocked · needs you · Closes #7 · head `3f9c2a1`
> needs-you: `npm run backfill -- --env live`
<!-- /sb:status -->

<!-- sb:problem -->
## Problem
<!-- /sb:problem -->')" gate --expect-head "$SHA" 2>/dev/null) || RC=$?
[ "$RC" -eq 8 ] || fail "a needs-you line in the status alert should exit 8, got $RC"
echo "$OUT" | grep -q "^needs-you: npm run backfill -- --env live" || fail "the status-block step must be printed, got: $OUT"
teardown

# 23 — metadata the gate cannot read fails safe to a human (7), never to merge.
head_setup
RC=0; STUB_OID="$SHA" STUB_META='not json' gate --expect-head "$SHA" >/dev/null 2>&1 || RC=$?
[ "$RC" -eq 79 ] || fail "unreadable PR metadata should halt (79), got $RC"
teardown

# 24 — dry run: migrations are reported, never executed.
head_setup
cfgset ".migrations = {allowed_envs: [\"staging\"], target_env: \"staging\", commands: {staging: \"touch $TMP/ran\"}}"
RC=0; OUT=$(STUB_OID="$SHA" STUB_META="$(meta "" supabase/migrations/1.sql)" gate --expect-head "$SHA" --dry-run 2>&1) || RC=$?
[ "$RC" -eq 0 ] || fail "a dry run should exit 0, got $RC"
[ ! -f "$TMP/ran" ] || fail "a dry run must not run a migrate command"
echo "$OUT" | grep -q "would migrate staging" || fail "a dry run should say what it would migrate, got: $OUT"
teardown

# 25 — the glob dialect: **/ spans zero or more directories; * stays in one segment.
P="../scripts/super-board-merge-policy.py"
pol() { printf '%s' "$1" > "$T25/m.json"; python3 "$P" --config "$T25/c.json" --meta "$T25/m.json" --diff /dev/null; }
T25=$(mktemp -d); echo '{"base_branch":"staging","migrations":{"globs":["**/migrations/*.sql"]}}' > "$T25/c.json"
pol "$(meta "" migrations/1.sql)"          | jq -e '.migrations == ["migrations/1.sql"]' >/dev/null || fail "**/ should match zero directories"
pol "$(meta "" a/b/migrations/1.sql)"      | jq -e '.migrations | length == 1' >/dev/null || fail "**/ should match nested directories"
pol "$(meta "" migrations/old/1.sql)"      | jq -e '.migrations | length == 0' >/dev/null || fail "* must not cross a /"
rm -rf "$T25"

# Dry-run also reports missing verification before querying or merging a PR.
head_setup
jq '.verify_commands = ["", " "]' "$TMP/c.json" > "$TMP/invalid.json"
RC=0; STUB_OID="$SHA" "$GATE" --config "$TMP/invalid.json" --pr 1 --dry-run >/dev/null 2>&1 || RC=$?
[ "$RC" -eq 9 ] || fail "dry-run must expose missing verification as setup, got $RC"
[ ! -s "$GH_LOG" ] || fail "unready setup must not call GitHub"
teardown

# A real configured command still runs; a failed project check blocks the merge.
head_setup
jq '.verify_commands = ["", " ", "git rev-parse --verify nonexistent-ref"]' "$TMP/c.json" > "$TMP/failing.json"
RC=0; STUB_OID="$SHA" "$GATE" --config "$TMP/failing.json" --pr 1 --expect-head "$SHA" >/dev/null 2>&1 || RC=$?
[ "$RC" -eq 2 ] || fail "failed configured project check must exit 2, got $RC"
grep -q '^pr merge' "$GH_LOG" && fail "failed check must not merge"
teardown

echo "PASS: test-merge-gate.sh (merge, policy and approval scenarios)"
