#!/usr/bin/env python3
"""The merge gate treats the labels of the issues a PR closes as the PR's own.

A lane labels the ticket `auth` or `money` and rarely copies the label to the PR,
so the policy must read the ticket's labels too, and the gate must supply them.
"""
import json
from pathlib import Path
import re
import shutil
import subprocess
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
POLICY = ROOT / "scripts/super-board-merge-policy.py"
GATE = ROOT / "scripts/super-board-merge-gate.sh"
BASH = shutil.which("bash")
CONFIG = {"base_branch": "staging", "host": "claude", "merge_policy": {"auto_max_lines": 600}}
META = {
    "labels": [],
    "body": "Closes #41",
    "additions": 1,
    "deletions": 0,
    "changedFiles": 1,
    "files": [{"path": "src/app/sign-in/page.tsx", "additions": 1, "deletions": 0}],
}

STAND_IN = """\
import json, sys
args = sys.argv[sys.argv.index("--") + 1:]
payloads = json.load(open(__file__ + ".json"))
key = " ".join(args[:3])
if key not in payloads:
    sys.exit(1)
print(json.dumps(payloads[key]))
"""


class LinkedIssueLabelTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.root = Path(self.temp.name)

    def tearDown(self):
        self.temp.cleanup()

    def classify(self, meta):
        (self.root / "config.json").write_text(json.dumps(CONFIG))
        (self.root / "meta.json").write_text(json.dumps(meta))
        (self.root / "diff").write_text("")
        return subprocess.run(
            [sys.executable, str(POLICY), "--config", str(self.root / "config.json"),
             "--meta", str(self.root / "meta.json"), "--diff", str(self.root / "diff")],
            capture_output=True, text=True, check=False,
        )

    def link(self, payloads):
        """Run the gate's `link_issue_labels` against recorded GitHub reads."""
        reader = self.root / "read.py"
        reader.write_text(STAND_IN)
        (self.root / "read.py.json").write_text(json.dumps(payloads))
        meta = self.root / "meta.json"
        meta.write_text(json.dumps(META))
        gate = GATE.read_text(encoding="utf8").replace("\r\n", "\n")
        found = re.search(r"^link_issue_labels\(\) \{\n.*?^\}\n", gate, re.M | re.S)
        self.assertTrue(found, "link_issue_labels not found in the gate")
        (self.root / "link.sh").write_bytes(
            ("GITHUB_READ=read.py; PR=7; REPO=acme/widgets; META=meta.json\n"
             f"{found.group(0)}link_issue_labels\n").encode("utf-8"))
        run = subprocess.run([BASH, "link.sh"], cwd=self.root, capture_output=True, text=True,
                             check=False)
        return run.returncode, json.loads(meta.read_text()).get("linkedIssueLabels")

    def test_an_auth_label_on_the_closed_issue_sends_the_merge_to_a_human(self):
        linked = [{"issue": 41, "name": "feature"}, {"issue": 41, "name": "auth"}]
        out = self.classify(dict(META, linkedIssueLabels=linked))
        self.assertEqual(out.returncode, 0, out.stderr)
        self.assertEqual(json.loads(out.stdout)["human"],
                         [{"category": "auth", "why": "label auth on issue #41"}])

    def test_a_closed_issue_without_risk_labels_still_merges(self):
        out = self.classify(dict(META, linkedIssueLabels=[{"issue": 41, "name": "feature"}]))
        self.assertEqual(out.returncode, 0, out.stderr)
        self.assertEqual(json.loads(out.stdout)["human"], [])

    def test_metadata_without_linked_labels_still_classifies(self):
        out = self.classify(META)
        self.assertEqual(out.returncode, 0, out.stderr)
        self.assertEqual(json.loads(out.stdout)["human"], [])

    def test_malformed_linked_labels_fail_safe(self):
        out = self.classify(dict(META, linkedIssueLabels=[{"issue": "41", "name": "auth"}]))
        self.assertEqual(out.returncode, 2)

    @unittest.skipUnless(BASH and shutil.which("jq"), "the gate step needs bash and jq")
    def test_the_gate_reads_the_issue_named_by_the_branch(self):
        # GitHub empties closingIssuesReferences once a PR merges; the branch still names it.
        code, linked = self.link({
            "pr view 7": {"closingIssuesReferences": [], "headRefName": "issue-41-branded-sign-in"},
            "issue view 41": {"labels": [{"name": "auth"}]},
        })
        self.assertEqual(code, 0)
        self.assertEqual(linked, [{"issue": 41, "name": "auth"}])

    @unittest.skipUnless(BASH and shutil.which("jq"), "the gate step needs bash and jq")
    def test_the_gate_reads_each_closing_reference_once(self):
        code, linked = self.link({
            "pr view 7": {"closingIssuesReferences": [{"number": 12}, {"number": 41}],
                          "headRefName": "issue-41-branded-sign-in"},
            "issue view 12": {"labels": [{"name": "money"}]},
            "issue view 41": {"labels": [{"name": "auth"}]},
        })
        self.assertEqual(code, 0)
        self.assertEqual(linked, [{"issue": 12, "name": "money"}, {"issue": 41, "name": "auth"}])

    @unittest.skipUnless(BASH and shutil.which("jq"), "the gate step needs bash and jq")
    def test_an_unreadable_link_fails_the_step(self):
        for missing in ("pr view 7", "issue view 41"):
            with self.subTest(missing=missing):
                payloads = {
                    "pr view 7": {"closingIssuesReferences": [], "headRefName": "issue-41-x"},
                    "issue view 41": {"labels": []},
                }
                del payloads[missing]
                code, linked = self.link(payloads)
                self.assertNotEqual(code, 0)
                self.assertIsNone(linked)


if __name__ == "__main__":
    unittest.main()
