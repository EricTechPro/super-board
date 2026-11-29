#!/usr/bin/env python3
"""The wave runs the Reviewer's truth check as two separate agents.

Lane agents in a workflow wave have no tool that starts sub-agents, so a Reviewer told to
"spawn 2 sub-agents" ran the Code-grounder and Historian roles inline in its own context.
The wave starts both roles as their own agents before the review lane and hands their
results to the Reviewer, which must not run the check again. These tests run
`super-board-wave.js` under Node with a stand-in for the workflow runtime (`agent`,
`pipeline`, `log`, `args`); nothing touches GitHub.
"""
import json
from pathlib import Path
import shutil
import subprocess
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
WAVE = ROOT / "workflows/super-board-wave.js"
NODE = shutil.which("node")

# Loads the wave script as an async function body and answers every agent() call by label.
# The globals match the other wave harnesses (args, agent, pipeline, log); a role named in
# `scenario.fail` rejects, as an agent that died would.
RUNTIME = r"""
const fs = require('fs')
const [script, scenario] = [process.argv[2], JSON.parse(fs.readFileSync(process.argv[3], 'utf8'))]
const calls = [], logs = []
const answer = (label) => {
  const lane = label.split(':')[0]
  if (lane === 'preflight') {
    const nums = label.slice('preflight:'.length).split(',').map((s) => Number(s.slice(1)))
    return { verdicts: nums.map((number) => ({ number, verdict: 'proceed', detail: 'ok' })) }
  }
  if (lane === 'classify') return { kind: 'bug', complexity: 'low' }
  if (lane === 'truth') {
    const role = label.split(':')[1]
    if ((scenario.fail || []).includes(role)) throw new Error(`${role} died`)
    return scenario.truth[role] ?? null
  }
  if (lane === 'review') return scenario.review
  return { status: 'advanced', column: lane === 'build' ? 'QA' : 'Review', detail: 'ok' }
}
const agent = async (prompt, opts = {}) => {
  calls.push({ label: opts.label, phase: opts.phase, prompt, schema: opts.schema || null })
  return answer(opts.label)
}
const pipeline = (items, ...stages) => Promise.all(items.map(async (item, i) => {
  let prev = item  // stage 1 gets the item itself
  try { for (const stage of stages) prev = await stage(prev, item, i) } catch { return null }
  return prev
}))
const log = (m) => logs.push(m)
const body = fs.readFileSync(script, 'utf8').replace('export const meta', 'const meta')
// The script ends with a top-level `return`; rewrite it so both meta and the result come back.
const END = /\nreturn \{ cards: summary, halted \}\s*$/
if (!END.test(body)) throw new Error('wave script no longer ends with its summary return')
const AsyncFunction = Object.getPrototypeOf(async function () {}).constructor
const wrapped = new AsyncFunction('args', 'agent', 'pipeline', 'log',
  body.replace(END, '\nreturn { meta, result: { cards: summary, halted } }'))
wrapped(scenario.args, agent, pipeline, log)
  .then((out) => process.stdout.write(JSON.stringify({ ...out, calls, logs })))
  .catch((e) => { process.stderr.write(String(e.stack || e)); process.exit(1) })
"""

TRUTH_OK = {
    "code-grounder": {"status": "checked", "confidence": 92, "headSha": "abc1234",
                      "findings": [], "detail": "every cited path holds"},
    "historian": {"status": "checked", "confidence": 81, "headSha": "abc1234",
                  "findings": [], "detail": "no reverted attempts"},
}
REVIEW_OK = {"status": "advanced", "column": "Done", "detail": "merged · truth 81/100",
             "truthCheck": "separate-agents"}


def card(number, status):
    return {"number": number, "status": status, "title": f"card {number}",
            "lane": "build", "labels": ["bug"]}


def labels(out):
    return [c["label"] for c in out["calls"]]


@unittest.skipUnless(NODE, "the wave script needs node")
class WaveTruthCheckTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.root = Path(self.temp.name)

    def tearDown(self):
        self.temp.cleanup()

    def wave(self, cards, truth=None, fail=()):
        """Run one wave over `cards` with stand-in agents; return meta, result, calls and logs."""
        runtime = self.root / "runtime.cjs"
        runtime.write_text(RUNTIME, encoding="utf8")
        scenario = self.root / "scenario.json"
        scenario.write_text(json.dumps({
            "args": {"configPath": ".claude/super-board/configs/x.json", "cards": cards},
            "truth": TRUTH_OK if truth is None else truth,
            "review": REVIEW_OK,
            "fail": list(fail),
        }), encoding="utf8")
        done = subprocess.run([NODE, str(runtime), str(WAVE), str(scenario)],
                              capture_output=True, text=True, encoding="utf8", check=False)
        self.assertEqual(done.returncode, 0, done.stderr)
        return json.loads(done.stdout)

    def test_review_card_starts_both_truth_roles_before_the_reviewer(self):
        out = self.wave([card(7, "Review")])
        self.assertEqual(labels(out), ["truth:code-grounder:#7", "truth:historian:#7", "review:#7"])
        roles = {c["label"]: c["prompt"] for c in out["calls"]}
        self.assertIn("You are the Code-grounder", roles["truth:code-grounder:#7"])
        self.assertIn("You are the Historian", roles["truth:historian:#7"])
        review = roles["review:#7"]
        # The reviewer gets both results and is told not to run the check itself.
        self.assertIn('"confidence":92', review)
        self.assertIn('"confidence":81', review)
        self.assertIn("Never run it inline", review)
        self.assertNotIn("Truth-check sub-agents get the fixed brief", review)

    def test_reviewer_result_names_how_the_truth_check_ran(self):
        out = self.wave([card(7, "Review")])
        review_schema = next(c["schema"] for c in out["calls"] if c["label"] == "review:#7")
        self.assertEqual(review_schema["properties"]["truthCheck"]["enum"],
                         ["separate-agents", "skipped-by-gate", "missing"])
        self.assertEqual(out["result"]["cards"][0]["truthCheck"], "separate-agents")

    def test_a_missing_truth_result_reaches_the_reviewer_as_missing(self):
        out = self.wave([card(7, "Review")],
                        truth={"code-grounder": TRUTH_OK["code-grounder"], "historian": None})
        review = next(c["prompt"] for c in out["calls"] if c["label"] == "review:#7")
        self.assertIn('"role":"Historian","status":"missing"', review)

    def test_a_truth_agent_that_dies_reaches_the_reviewer_as_missing(self):
        out = self.wave([card(7, "Review")], fail=["code-grounder"])
        review = next(c["prompt"] for c in out["calls"] if c["label"] == "review:#7")
        self.assertIn('"role":"Code-grounder","status":"missing"', review)
        self.assertIn('"role":"Historian","status":"checked"', review)

    def test_a_halted_truth_role_halts_the_review(self):
        halted = dict(TRUTH_OK, historian={"status": "halted", "detail": "github read exit 79"})
        out = self.wave([card(7, "Review")], truth=halted)
        self.assertNotIn("review:#7", labels(out))
        self.assertIs(out["result"]["halted"], True)

    def test_the_stated_agents_per_card_matches_a_full_chain(self):
        out = self.wave([card(7, "Ready")])
        own = [lbl for lbl in labels(out) if lbl.endswith("#7") and not lbl.startswith("preflight")]
        self.assertEqual(own, ["classify:#7", "build:#7", "qa:#7", "truth:code-grounder:#7",
                               "truth:historian:#7", "review:#7"])
        stated = [m for m in out["logs"] if m.startswith("agents per card:")]
        self.assertEqual(stated, [f"agents per card: at most {len(own)} (classify 1, build 1, qa 1, "
                                  "truth check 2, review 1) + pre-flight 1 per 5 Ready cards"])
        self.assertTrue(any(p["title"] == "Truth check" for p in out["meta"]["phases"]))


if __name__ == "__main__":
    unittest.main()
