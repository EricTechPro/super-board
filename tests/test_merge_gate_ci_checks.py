#!/usr/bin/env python3
"""The merge gate merges only when every GitHub check on the reviewed head passed.

PRs merged while a CI check was red, because the gate ran only its own
`verify_commands`. The gate's `ci_checks` step reads the head's check runs: a failed
check stops the merge (exit 11), a check still running is waited for up to a limit
and then stops it (exit 12), and an all-green head merges as before. The fixtures
are `commits/<sha>/check-runs` responses trimmed to the fields the gate reads, with
neutral ids, SHAs and links.
"""
import copy
import json
from pathlib import Path
import re
import shutil
import subprocess
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
GATE = ROOT / "scripts/super-board-merge-gate.sh"
BASH = shutil.which("bash")
FIXTURES = Path(__file__).resolve().parent / "fixtures" / "check_runs"
RED = json.loads((FIXTURES / "frontend-red.json").read_text(encoding="utf8"))
GREEN = json.loads((FIXTURES / "green.json").read_text(encoding="utf8"))
SHA = "2" * 40
RED_URL = "https://github.com/acme/widgets/actions/runs/102/job/1102"
GREEN_FRONTEND_URL = "https://github.com/acme/widgets/actions/runs/201/job/2201"

# Answers each read with the next recorded payload; the last one repeats.
STAND_IN = """\
import json, sys
args = sys.argv[sys.argv.index("--") + 1:]
log = open(__file__ + ".calls", "a")
log.write(" ".join(args) + "\\n")
log.close()
payloads = json.load(open(__file__ + ".json"))
calls = sum(1 for _ in open(__file__ + ".calls"))
print(json.dumps(payloads[min(calls, len(payloads)) - 1]))
"""


def gate_text():
    return GATE.read_text(encoding="utf8").replace("\r\n", "\n")


def ci_checks_step():
    found = re.search(r"^ci_checks\(\) \{\n.*?^\}\n", gate_text(), re.M | re.S)
    assert found, "ci_checks not found in the gate"
    return found.group(0)


def running():
    """The green payload as it read while its `frontend` job was still going."""
    pages = copy.deepcopy(GREEN)
    frontend = next(r for r in pages[0]["check_runs"] if r["name"] == "frontend")
    frontend.update(status="in_progress", conclusion=None, completed_at=None)
    return pages


@unittest.skipUnless(BASH and shutil.which("jq"), "the gate step needs bash and jq")
class CiChecksTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.root = Path(self.temp.name)

    def tearDown(self):
        self.temp.cleanup()

    def ci_checks(self, payloads, timeout=60):
        """Run the gate's `ci_checks` against recorded GitHub reads."""
        (self.root / "read.py").write_text(STAND_IN)
        (self.root / "read.py.json").write_text(json.dumps(payloads))
        (self.root / "checks.sh").write_bytes((
            # The gate runs under `set -euo pipefail`; so does the extracted step.
            "set -euo pipefail\n"
            'say() { echo "[merge-gate] $*" >&2; }\n'
            f"GITHUB_READ=read.py; REPO=acme/widgets; HEAD_SHA={SHA}\n"
            f"CHECKS_TIMEOUT={timeout}; CHECKS_POLL=0\n"
            f"{ci_checks_step()}ci_checks\n").encode("utf-8"))
        run = subprocess.run([BASH, "checks.sh"], cwd=self.root, capture_output=True, text=True,
                             check=False)
        calls = (self.root / "read.py.calls").read_text().splitlines()
        return run, calls

    def test_a_failing_check_stops_the_merge_and_names_the_check(self):
        run, _ = self.ci_checks([RED])
        self.assertEqual(run.returncode, 11, run.stderr)
        self.assertEqual(run.stdout.splitlines(), [f"ci-check: frontend — failure · {RED_URL}"])

    def test_a_failing_check_stops_the_merge_while_others_still_run(self):
        pages = running()
        pages[0]["check_runs"].append(RED[0]["check_runs"][1])
        run, calls = self.ci_checks([pages])
        self.assertEqual(run.returncode, 11, run.stderr)
        self.assertEqual(len(calls), 1)
        self.assertEqual([line.split(" — ")[0] for line in run.stdout.splitlines()],
                         ["ci-check: frontend"])

    def test_a_running_check_is_waited_for_then_merges_when_green(self):
        run, calls = self.ci_checks([running(), GREEN])
        self.assertEqual(run.returncode, 0, run.stderr)
        self.assertEqual(len(calls), 2)
        self.assertEqual(run.stdout, "")

    def test_a_check_still_running_at_the_limit_stops_the_merge(self):
        run, _ = self.ci_checks([running()], timeout=0)
        self.assertEqual(run.returncode, 12, run.stderr)
        self.assertEqual(run.stdout.splitlines(),
                         [f"ci-check: frontend — still in_progress after the 0s wait · {GREEN_FRONTEND_URL}"])

    def test_all_green_checks_merge(self):
        run, calls = self.ci_checks([GREEN])
        self.assertEqual(run.returncode, 0, run.stderr)
        self.assertEqual(run.stdout, "")
        self.assertEqual(calls,
                         [f"api repos/acme/widgets/commits/{SHA}/check-runs?per_page=100 --paginate --slurp"])

    def test_skipped_and_neutral_checks_count_as_passed(self):
        pages = copy.deepcopy(GREEN)
        pages[0]["check_runs"][0]["conclusion"] = "skipped"
        pages[0]["check_runs"][1]["conclusion"] = "neutral"
        run, _ = self.ci_checks([pages])
        self.assertEqual(run.returncode, 0, run.stderr)

    def test_an_unreadable_check_list_stops_the_merge(self):
        (self.root / "read.py").write_text("import sys\nsys.exit(79)\n")
        (self.root / "checks.sh").write_bytes((
            "say() { :; }\nGITHUB_READ=read.py; REPO=acme/widgets; HEAD_SHA=abc\n"
            f"CHECKS_TIMEOUT=60; CHECKS_POLL=0\n{ci_checks_step()}ci_checks\n").encode("utf-8"))
        run = subprocess.run([BASH, "checks.sh"], cwd=self.root, capture_output=True, text=True,
                             check=False)
        self.assertEqual(run.returncode, 79)

    def test_a_check_run_that_is_not_an_object_stops_the_merge(self):
        run, _ = self.ci_checks([[{"total_count": 1, "check_runs": ["frontend"]}]])
        self.assertEqual(run.returncode, 1, run.stderr)
        self.assertEqual(run.stdout, "")

    def test_a_red_check_on_a_later_page_stops_the_merge(self):
        # More than 100 check runs come back as several pages; a red one on page two counts.
        e2e = copy.deepcopy(RED[0]["check_runs"][1])
        e2e["name"] = "e2e"
        pages = copy.deepcopy(GREEN) + [{"total_count": 3, "check_runs": [e2e]}]
        run, _ = self.ci_checks([pages])
        self.assertEqual(run.returncode, 11, run.stderr)
        self.assertEqual(run.stdout.splitlines(), [f"ci-check: e2e — failure · {RED_URL}"])

    def test_every_finished_check_that_did_not_pass_stops_the_merge(self):
        for conclusion in ["cancelled", "timed_out", "action_required", "stale", "startup_failure", None]:
            with self.subTest(conclusion=conclusion):
                self.tearDown(); self.setUp()
                pages = copy.deepcopy(GREEN)
                first = pages[0]["check_runs"][0]
                first["conclusion"] = conclusion
                run, _ = self.ci_checks([pages])
                self.assertEqual(run.returncode, 11, run.stderr)
                self.assertEqual(run.stdout.splitlines(), [
                    f"ci-check: {first['name']} — {conclusion or 'no conclusion'} · {first['html_url']}"])

    def test_a_queued_check_is_waited_for_like_a_running_one(self):
        pages = running()
        frontend = next(r for r in pages[0]["check_runs"] if r["name"] == "frontend")
        frontend["status"] = "queued"
        run, calls = self.ci_checks([pages, GREEN])
        self.assertEqual(run.returncode, 0, run.stderr)
        self.assertEqual(len(calls), 2)

    def test_a_bad_checks_flag_stops_the_gate_before_it_starts(self):
        (self.root / "gate.sh").write_bytes(gate_text().encode("utf-8"))
        (self.root / "config.json").write_text("{}")
        cases = [("--checks-timeout", "abc"), ("--checks-timeout", "-1"), ("--checks-timeout", ""),
                 ("--checks-poll", "0"), ("--checks-poll", "1.5"), ("--checks-poll", "NaN")]
        for flag, value in cases:
            with self.subTest(flag=flag, value=value):
                run = subprocess.run([BASH, "gate.sh", "--config", "config.json", "--pr", "7", flag, value],
                                     cwd=self.root, capture_output=True, text=True, check=False)
                self.assertEqual(run.returncode, 64, run.stderr)
                self.assertTrue(run.stderr.startswith(flag), run.stderr)


class CiChecksOrderTests(unittest.TestCase):
    def test_the_gate_reads_checks_after_its_own_proof_and_before_migrations_and_merge(self):
        gate = gate_text()
        verified = gate.index('say "verified green against ${BASE}')
        checks = gate.index("\nci_checks || exit $?\n")
        migrations = gate.index("# ---- migrations")
        dry_merge = gate.index('say "dry run: would squash-merge')
        merge = gate.index('if gh pr merge "$PR"')
        self.assertTrue(verified < checks < migrations < dry_merge < merge)


if __name__ == "__main__":
    unittest.main()
