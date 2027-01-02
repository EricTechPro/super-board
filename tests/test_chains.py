#!/usr/bin/env python3
"""`super-board lint` warns about dependency chains that force one-card waves.

A ticket whose `## Blocked by` names the previous ticket, five times over, makes the planner run
one card per wave. The fixtures use a five-card chain whose issue numbers are out of numeric
order, so the report must follow the links, not sort the numbers. `super-board-chains.py` reads
the deps graph `super-board-deps.sh` writes and reports every chain longer than
`lint.max_chain_depth` (default 3), the longest chain on the board and how many cards could
start now. It is a warning: it exits 0 whatever it finds. Nothing here touches GitHub.
"""
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
SCRIPTS = ROOT / "scripts"
BASH = shutil.which("bash") or "bash"
HAS_SHELL = bool(shutil.which("bash") and shutil.which("jq") and shutil.which("python3"))


def ticket(number, blocked_by):
    body = f"## Acceptance Criteria\n- [ ] it works\n\n## Blocked by\n{blocked_by}\n"
    return {
        "number": number,
        "title": f"card {number}",
        "state": "OPEN",
        "body": body,
        "labels": {"nodes": []},
        "comments": {"nodes": []},
    }


def node(number, open_blockers):
    """The fields of a `super-board-deps.sh` graph entry the report reads."""
    return {"number": number, "openBlockers": open_blockers, "runnable": not open_blockers}


def graph(*nodes):
    return {str(n["number"]): n for n in nodes}


def item(number, status):
    return {"status": status, "content": {"type": "Issue", "number": number, "assignees": []}}


# A five-card chain: each card blocks the next.
CHAIN = [40, 44, 41, 42, 81]


def chain_graph():
    nodes = [node(CHAIN[0], [])]
    nodes += [node(n, [prev]) for prev, n in zip(CHAIN, CHAIN[1:])]
    return graph(*nodes)


class ChainsTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.root = Path(self.temp.name)

    def tearDown(self):
        self.temp.cleanup()

    def chains(self, deps, config=None, items=None, *flags):
        (self.root / "deps.json").write_text(json.dumps(deps), encoding="utf-8")
        (self.root / "config.json").write_text(json.dumps(config or {}), encoding="utf-8")
        args = [sys.executable, str(SCRIPTS / "super-board-chains.py"),
                "--config", str(self.root / "config.json"), "--deps", str(self.root / "deps.json")]
        if items is not None:
            (self.root / "items.json").write_text(json.dumps({"items": items}), encoding="utf-8")
            args += ["--items", str(self.root / "items.json")]
        return subprocess.run([*args, *flags], capture_output=True, text=True, encoding="utf-8",
                              check=False)

    def report(self, deps, config=None, items=None):
        done = self.chains(deps, config, items, "--json")
        self.assertEqual(done.returncode, 0, done.stderr)
        return json.loads(done.stdout)

    @unittest.skipUnless(HAS_SHELL, "the deps script needs bash, jq and python3")
    def test_a_chain_written_as_tickets_is_listed_in_order(self):
        # Through the real parser: five tickets, each blocked by the one before it.
        issues = [ticket(CHAIN[0], "- None.")]
        issues += [ticket(n, f"- #{prev} — the step before") for prev, n in zip(CHAIN, CHAIN[1:])]
        bin_dir = self.root / "bin"
        bin_dir.mkdir()
        for name in ("super-board-deps.sh", "super-board-approval.py", "super-board-github-read.py"):
            # LF endings: a Windows checkout may hold the script with CRLF, which bash rejects.
            (bin_dir / name).write_bytes((SCRIPTS / name).read_bytes().replace(b"\r\n", b"\n"))
        (bin_dir / "issues.json").write_text(json.dumps(issues), encoding="utf-8")
        done = subprocess.run(
            [BASH, "super-board-deps.sh", "--from", "issues.json"],
            cwd=bin_dir,  # a relative path: bash on Windows cannot read a backslash path
            capture_output=True, text=True, encoding="utf-8", check=False,
            env=dict(os.environ, SB_GITHUB_HALT_FILE=str(bin_dir / "no-halt.json")),
        )
        self.assertEqual(done.returncode, 0, done.stderr)

        result = self.report(json.loads(done.stdout))

        self.assertEqual(result["deepChains"], [CHAIN])

    def test_every_chain_deeper_than_the_limit_is_listed(self):
        deps = chain_graph()
        # A second chain of four (10, 11, 12, 13) and a short one of two (20, 21).
        deps.update(graph(node(10, []), node(11, [10]), node(12, [11]), node(13, [12])))
        deps.update(graph(node(20, []), node(21, [20])))

        result = self.report(deps)

        self.assertEqual(result["limit"], 3)
        self.assertEqual(result["deepChains"], [CHAIN, [10, 11, 12, 13]])

    def test_a_chain_at_the_limit_is_not_listed(self):
        result = self.report(graph(node(1, []), node(2, [1]), node(3, [2])))

        self.assertEqual(result["deepChains"], [])
        self.assertEqual(result["longest"], [1, 2, 3])

    def test_the_limit_comes_from_config(self):
        deps = graph(node(1, []), node(2, [1]), node(3, [2]))

        result = self.report(deps, {"lint": {"max_chain_depth": 2}})

        self.assertEqual(result["limit"], 2)
        self.assertEqual(result["deepChains"], [[1, 2, 3]])

    def test_a_bad_limit_stops_with_a_clear_message(self):
        for bad in [0, -1, "3", 2.5, True, None]:
            with self.subTest(bad=bad):
                done = self.chains(graph(node(1, [])), {"lint": {"max_chain_depth": bad}})

                self.assertEqual(done.returncode, 64)
                self.assertIn("lint.max_chain_depth", done.stderr)

    def test_a_shared_blocker_reports_each_chain_once(self):
        # 1 blocks 2, and 2 blocks both 3 and 4: two chains of three cards, plus 5 waiting on 4.
        deps = graph(node(1, []), node(2, [1]), node(3, [2]), node(4, [2]), node(5, [4]))

        result = self.report(deps)

        self.assertEqual(result["deepChains"], [[1, 2, 4, 5]])
        self.assertEqual(result["longest"], [1, 2, 4, 5])

    def test_two_deep_chains_into_one_card_are_both_listed(self):
        # 1 → 2 → 3 → 9 → 10 and 11 → 12 → 13 → 9 → 10: breaking 3 → 9 leaves 10 as deep.
        deps = graph(node(1, []), node(2, [1]), node(3, [2]), node(11, []), node(12, [11]))
        deps.update(graph(node(13, [12]), node(9, [3, 13]), node(10, [9])))

        result = self.report(deps)

        self.assertEqual(result["deepChains"], [[1, 2, 3, 9, 10], [11, 12, 13, 9, 10]])
        self.assertEqual(result["longest"], [1, 2, 3, 9, 10])

    def test_two_deep_chains_out_of_one_card_are_both_listed(self):
        # 1 → 2 → 3 → 4 and 1 → 2 → 3 → 5: the chains share 1 → 2 → 3, then split.
        deps = graph(node(1, []), node(2, [1]), node(3, [2]), node(4, [3]), node(5, [3]))

        result = self.report(deps)

        self.assertEqual(result["deepChains"], [[1, 2, 3, 4], [1, 2, 3, 5]])

    def test_both_sides_of_a_diamond_are_listed(self):
        # 1 blocks 2 and 3, both block 4, and 4 blocks 5: two chains of four cards.
        deps = graph(node(1, []), node(2, [1]), node(3, [1]), node(4, [2, 3]), node(5, [4]))

        result = self.report(deps)

        self.assertEqual(result["deepChains"], [[1, 2, 4, 5], [1, 3, 4, 5]])

    def test_longest_chain_and_cards_that_could_start_now(self):
        deps = chain_graph()
        deps.update(graph(node(30, []), node(31, []), node(32, []), node(50, [])))
        # The planner starts only Ready cards and sweeps free Blocked ones back to Ready: 30 is
        # being built, 50 sits in Backlog and 60 is an open issue that is not on the board.
        deps.update(graph(node(60, [])))
        items = [item(40, "Ready"), item(30, "Building"), item(31, "Ready"), item(32, "Blocked"),
                 item(50, "Backlog")]

        result = self.report(deps, items=items)

        self.assertEqual(result["longest"], CHAIN)
        self.assertEqual(result["startNow"], [31, 32, 40])

    def test_the_text_report_warns_and_suggests_a_split(self):
        done = self.chains(chain_graph())

        self.assertEqual(done.returncode, 0, done.stderr)
        self.assertIn("#40 → #44 → #41 → #42 → #81 (5 cards)", done.stdout)
        self.assertIn("1 chain longer than 3 cards", done.stdout)
        self.assertIn("Longest chain: #40 → #44 → #41 → #42 → #81 (5 cards)", done.stdout)
        self.assertIn("Could start now: 1 card (#40)", done.stdout)
        self.assertIn("split", done.stdout.lower())

    def test_the_split_advice_names_both_places_a_link_comes_from(self):
        # super-board-deps.sh reads the newest `blocked-by:` comment line before `## Blocked by`,
        # so advice that edits only the body section would not shorten the chain on most cards.
        done = self.chains(chain_graph())

        self.assertIn("`blocked-by:`", done.stdout)
        self.assertIn("`## Blocked by`", done.stdout)

    def test_the_text_report_exits_0_on_a_stdout_that_is_not_utf8(self):
        # A piped stdout on Windows without PYTHONUTF8 encodes as cp1252 and cannot print the emoji.
        self.chains(chain_graph())  # writes deps.json and config.json
        ascii_only = dict(os.environ, PYTHONIOENCODING="ascii", PYTHONUTF8="0")
        done = subprocess.run(
            [sys.executable, str(SCRIPTS / "super-board-chains.py"),
             "--config", str(self.root / "config.json"), "--deps", str(self.root / "deps.json")],
            capture_output=True, text=True, encoding="utf-8", check=False, env=ascii_only,
        )

        self.assertEqual(done.returncode, 0, done.stderr)
        self.assertIn("🔗 Dependency chains", done.stdout)

    def test_no_deep_chains_still_prints_the_longest(self):
        done = self.chains(graph(node(1, []), node(2, [1])))

        self.assertEqual(done.returncode, 0, done.stderr)
        self.assertIn("No chain longer than 3 cards", done.stdout)
        self.assertIn("Longest chain: #1 → #2 (2 cards)", done.stdout)

    def test_a_cycle_is_reported_and_does_not_hang(self):
        # 1, 2 and 3 wait on each other; 5 waits on the cycle; 4 is free and also blocks 1.
        deps = graph(node(1, [3, 4]), node(2, [1]), node(3, [2]), node(4, []), node(5, [2]))

        result = self.report(deps)

        self.assertEqual(result["stuck"], [1, 2, 3, 5])
        self.assertEqual(result["startNow"], [4])
        self.assertIn("blocker cycle, never startable: #1, #2, #3, #5", self.chains(deps).stdout)

    def test_a_malformed_deps_file_is_refused(self):
        done = self.chains({"1": {"number": "one", "openBlockers": []}})

        self.assertEqual(done.returncode, 64)
        self.assertIn("deps", done.stderr)


if __name__ == "__main__":
    unittest.main()
