#!/usr/bin/env python3
"""The Builder pre-flight still answers when GitHub's lists are large.

`super-board-preflight.sh` reads up to 100 merged PRs, 100 open PRs (with their files) and 100
closed issues. Passed to jq as `--argjson` arguments, those lists outgrow the command line, so jq
fails with "Argument list too long": past about 32 KB in all on Windows, or 128 KB for one
argument on Linux. The pre-flight is then blind. The script streams them to jq on stdin.

GitHub is replaced by a stand-in read helper that serves recorded lists; nothing leaves the process.
"""
import json
from pathlib import Path
import shutil
import subprocess
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
SCRIPTS = ROOT / "scripts"
BASH = shutil.which("bash") or "bash"

# Stands in for super-board-github-read.py: prints the recorded payload for each read.
STAND_IN = """
import json, pathlib, sys
args = sys.argv[sys.argv.index("--") + 1:]
data = pathlib.Path(__file__).with_name("recorded")
if args[:2] == ["issue", "view"]:
    print((data / f"issue-{args[2]}.json").read_text(encoding="utf-8"))
else:
    kind = sys.argv[sys.argv.index("--kind") + 1]
    print((data / f"{kind}.json").read_text(encoding="utf-8"))
"""

AC = "## Acceptance Criteria\n- [ ] it works\n"


def issue(number, title, body=AC):
    return {"number": number, "title": title, "body": body}


@unittest.skipUnless(shutil.which("bash") and shutil.which("jq") and shutil.which("python3"),
                     "the pre-flight script needs bash, jq and python3")
class PreflightLargeListTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.root = Path(self.temp.name)

    def tearDown(self):
        self.temp.cleanup()

    def run_preflight(self, targets, merged, open_prs, closed):
        bin_dir = self.root / "bin"
        recorded = bin_dir / "recorded"
        recorded.mkdir(parents=True)
        # LF endings: a Windows checkout may hold the script with CRLF, which bash rejects.
        script = (SCRIPTS / "super-board-preflight.sh").read_bytes().replace(b"\r\n", b"\n")
        (bin_dir / "super-board-preflight.sh").write_bytes(script)
        (bin_dir / "super-board-github-read.py").write_text(STAND_IN, encoding="utf-8")
        lists = {"prs-merged": merged, "prs-open": open_prs, "issues-closed": closed}
        for name, payload in lists.items():
            (recorded / f"{name}.json").write_text(json.dumps(payload), encoding="utf-8")
        for one in targets:
            (recorded / f"issue-{one['number']}.json").write_text(json.dumps(one), encoding="utf-8")
        issues = ",".join(str(t["number"]) for t in targets)
        done = subprocess.run(
            # The PATH bash: a bare "bash" on Windows resolves to System32's WSL bash first.
            [BASH, "super-board-preflight.sh", "--repo", "acme/widgets", "--issues", issues],
            cwd=bin_dir,  # a relative path: bash on Windows cannot read a backslash path
            capture_output=True, text=True, encoding="utf-8", check=False,
        )
        self.assertEqual(done.returncode, 0, done.stderr)
        return json.loads(done.stdout)

    def test_large_github_lists_still_get_a_verdict(self):
        filler = "x" * 3000
        merged = [
            {"number": 1000 + i, "title": f"unrelated change {i}", "body": filler, "url": ""}
            for i in range(99)
        ] + [{"number": 9000, "title": "ship it", "body": "Closes #12\n" + filler, "url": ""}]
        open_prs = [
            {
                "number": 3000 + i,
                "title": f"open work {i}",
                "body": filler,
                "url": "",
                "headRefName": f"issue-{500 + i}-work",
                "files": [{"path": f"src/file_{i}.ts"}],
            }
            for i in range(100)
        ]
        closed = [issue(4000 + i, f"old ticket {i}", filler) for i in range(100)]
        self.assertGreater(len(json.dumps(merged)), 128 * 1024)  # over Linux's one-argument limit

        out = self.run_preflight([issue(12, "branding page"), issue(13, "search page")],
                                 merged, open_prs, closed)

        self.assertEqual(out["12"]["verdict"], "hold")
        self.assertEqual(out["12"]["tag"], "done")
        self.assertEqual(out["12"]["evidence"], ["PR #9000 merged and closes #12"])
        self.assertEqual(out["13"]["verdict"], "proceed")

    def test_batch_peers_naming_the_same_file_go_one_at_a_time(self):
        body = AC + "Touches src/components/ui/radio-group.tsx\n"

        out = self.run_preflight([issue(22, "report export", body), issue(21, "settings page", body)],
                                 [], [], [])

        self.assertEqual(out["21"]["verdict"], "proceed")
        self.assertEqual(out["22"]["verdict"], "sequence")
        self.assertEqual(out["22"]["blockedBy"], [21])


if __name__ == "__main__":
    unittest.main()
