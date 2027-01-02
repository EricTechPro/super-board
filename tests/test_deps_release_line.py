#!/usr/bin/env python3
"""A card that leaves Blocked is planned again once its real blockers have closed.

`super-board-deps.sh` reads the newest `blocked-by:` line in an issue's comments, ahead of the
issue body's `## Blocked by` section. A 🙋 block ends with `blocked-by: -` (a person must act).
When the owner answers and the card goes back to Ready, that old line stayed the newest one, so
the planner kept reading the card as human-gated and never ran it.

The deps graph gives every issue a `releaseLine` built from its `## Blocked by` section, and a
lane that moves a card out of Blocked ends its comment with that line. `blocked-by: none` means no
blockers. These tests replay the comment history through the scripts; nothing touches GitHub.
"""
import json
import os
from pathlib import Path
import shutil
import subprocess
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
SCRIPTS = ROOT / "scripts"
BASH = shutil.which("bash") or "bash"

HUMAN_BLOCK = (
    "[reviewer] [blocker] 🙋 Your turn on #40\n"
    "<details><summary>Why</summary>\n\n"
    "Reason tag: 🙋 needs you\n"
    "blocked-by: -\n\n"
    "</details>"
)
BOUNCE = "[reviewer] [report] ↩️ to Ready · rebase pass\nNext: builder"


def ticket(number, blocked_by, comments):
    body = f"## Acceptance Criteria\n- [ ] it works\n\n## Blocked by\n{blocked_by}\n"
    return {
        "number": number,
        "title": f"card {number}",
        "state": "OPEN",
        "body": body,
        # The GraphQL shape the live read returns.
        "labels": {"nodes": []},
        "comments": {"nodes": [{"body": c} for c in comments]},
    }


def item(number, status):
    return {
        "status": status,
        "content": {"type": "Issue", "number": number, "title": f"card {number}", "assignees": []},
    }


@unittest.skipUnless(shutil.which("bash") and shutil.which("jq") and shutil.which("python3"),
                     "the deps and wave-plan scripts need bash, jq and python3")
class ReleaseLineTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.bin = Path(self.temp.name) / "bin"
        self.bin.mkdir()

    def tearDown(self):
        self.temp.cleanup()

    def copy_script(self, name):
        # LF endings: a Windows checkout may hold the script with CRLF, which bash rejects.
        (self.bin / name).write_bytes((SCRIPTS / name).read_bytes().replace(b"\r\n", b"\n"))

    def run_script(self, *args):
        done = subprocess.run(
            # The PATH bash: a bare "bash" on Windows resolves to System32's WSL bash first.
            [BASH, *args],
            cwd=self.bin,  # a relative path: bash on Windows cannot read a backslash path
            capture_output=True, text=True, encoding="utf-8", check=False,
            env=dict(os.environ, SB_GITHUB_HALT_FILE=str(self.bin / "no-halt.json")),
        )
        self.assertEqual(done.returncode, 0, done.stderr)
        return json.loads(done.stdout)

    def deps(self, issues):
        for name in ("super-board-deps.sh", "super-board-approval.py", "super-board-github-read.py"):
            self.copy_script(name)
        (self.bin / "issues.json").write_text(json.dumps(issues), encoding="utf-8")
        return self.run_script("super-board-deps.sh", "--from", "issues.json")

    def plan(self, graph, items):
        for name in ("super-board-wave-plan.sh", "super-board-verification-ready.py",
                     "super-board-github-read.py"):
            self.copy_script(name)
        config = {
            "project": {"owner": "acme", "number": 1},
            "repo": {"path": ".", "remote": "https://github.com/acme/widgets"},
            "verify_commands": ["true"],
        }
        (self.bin / "config.json").write_text(json.dumps(config), encoding="utf-8")
        (self.bin / "deps.json").write_text(json.dumps(graph), encoding="utf-8")
        (self.bin / "items.json").write_text(json.dumps({"items": items}), encoding="utf-8")
        return self.run_script("super-board-wave-plan.sh", "--config", "config.json",
                               "--items", "items.json", "--deps", "deps.json")

    def released(self, graph, number):
        """The comment a lane posts when the card leaves Blocked, ending with the release line."""
        line = graph[str(number)]["releaseLine"]
        self.assertIsInstance(line, str)
        return f"[orchestrator] [report] ↩️ to Review · owner approval verified\nNext: reviewer\n{line}"

    def test_blocked_by_none_means_no_blockers(self):
        graph = self.deps([ticket(40, "- None.", ["blocked-by: none"])])

        self.assertIs(graph["40"]["parseable"], True)
        self.assertIs(graph["40"]["humanGated"], False)
        self.assertEqual(graph["40"]["blockers"], [])
        self.assertIs(graph["40"]["runnable"], True)

    def test_blocked_by_dash_still_means_human_gated(self):
        graph = self.deps([ticket(40, "- None.", [HUMAN_BLOCK])])

        self.assertIs(graph["40"]["humanGated"], True)
        self.assertIs(graph["40"]["runnable"], False)

    def test_release_line_comes_from_the_blocked_by_section(self):
        graph = self.deps([
            ticket(40, "- None.", [HUMAN_BLOCK]),
            ticket(41, "- #32 — the price feed\n- #91 — the cache", [HUMAN_BLOCK]),
            ticket(42, "- None — but #26 must merge first", [HUMAN_BLOCK]),
        ])

        self.assertEqual(graph["40"]["releaseLine"], "blocked-by: none")
        self.assertEqual(graph["41"]["releaseLine"], "blocked-by: 32, 91")
        # An unreadable section gives no line: the card stays gated until a person fixes the ticket.
        self.assertIsNone(graph["42"]["releaseLine"])

    def test_release_line_reads_an_issue_view_payload(self):
        # The lanes feed `gh issue view <N> --json number,title,body`, wrapped in a list: no comments.
        body = "## Blocked by\n- #19 — the list endpoint\n"
        graph = self.deps([{"number": 40, "title": "card 40", "body": body}])

        self.assertEqual(graph["40"]["releaseLine"], "blocked-by: 19")

    def test_card_bounced_to_ready_after_a_human_block_is_planned(self):
        gated = self.deps([ticket(40, "- None.", [HUMAN_BLOCK])])
        history = [HUMAN_BLOCK, self.released(gated, 40), BOUNCE]

        graph = self.deps([ticket(40, "- None.", history)])
        wave = self.plan(graph, [item(40, "Ready")])

        self.assertIs(graph["40"]["runnable"], True)
        self.assertEqual([c["number"] for c in wave["cards"]], [40])

    def test_card_bounced_to_ready_with_an_open_blocker_stays_out_naming_it(self):
        blocker = ticket(32, "- None.", [])
        gated = self.deps([ticket(40, "- #32 — the price feed", [HUMAN_BLOCK]), blocker])
        history = [HUMAN_BLOCK, self.released(gated, 40), BOUNCE]

        graph = self.deps([ticket(40, "- #32 — the price feed", history), blocker])
        wave = self.plan(graph, [item(40, "Ready"), item(32, "Backlog")])

        self.assertIs(graph["40"]["humanGated"], False)
        self.assertEqual(graph["40"]["openBlockers"], [32])
        self.assertEqual([c["number"] for c in wave["cards"]], [])


if __name__ == "__main__":
    unittest.main()
