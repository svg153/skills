"""Offline end-to-end controls for the real shell wrapper (no SDK credentials)."""

import json
import os
from pathlib import Path
import shutil
import subprocess
import tempfile
import unittest

import yaml

ROOT = Path(__file__).resolve().parents[1]
FAKE_WAZA = r'''#!/usr/bin/env python3
import json
import os
from pathlib import Path
import sys
import yaml

args = sys.argv[1:]
if args[0] == "--version":
    print("waza version 0.42.3 (fixture)")
    sys.exit(0)
if args[0] == "models":
    print(json.dumps([{"id": m} for m in ("claude-haiku-4.5", "claude-haiku-5.5", "mai-code-2-flash")]))
    sys.exit(0)
mode = os.environ["FAKE_MODE"]
spec = Path(args[1])
with open(os.environ["FAKE_LOG"], "a") as log:
    log.write(str(spec) + "\n")
out = Path(args[args.index("--output") + 1])
junit = Path(args[args.index("--reporter") + 1].removeprefix("junit:"))
if mode == "missing":
    sys.exit(0)
if mode == "setup":
    sys.exit(2)
if mode == "malformed":
    out.write_text("{bad")
    sys.exit(0)
actor = args[args.index("--model") + 1]
judge = args[args.index("--judge-model") + 1]
trials = int(args[args.index("--trials") + 1]) if "--trials" in args else 1
tasks = []
for path in sorted(spec.parent.glob("tasks/*.yaml")):
    declared = yaml.safe_load(path.read_text())
    task_id = declared["id"]
    negative = "deliberate-failure" in task_id
    passed = not negative if "calibration" in mode else mode != "fail"
    status = "passed" if passed else "failed"
    if mode == "skip":
        status = "skipped"
    if mode == "timeout":
        status = "error"
    validations = {g["name"]: {"type": g["type"], "passed": passed} for g in declared["graders"]}
    if mode == "partial":
        validations = {"wrong-grader": {"type": "text", "passed": True}}
    if "calibration" in mode:
        validations["actor_output_control"]["passed"] = True
        validations["independent_judge"]["details"] = {
            "prompt": "## Task input\nReply 42\n## Candidate output\nWAZA_CALIBRATION_42",
            "passes": "yes" if passed else "", "failures": "" if passed else "no"}
        if mode == "calibration-broken":
            validations["independent_judge"]["details"]["prompt"] = "criteria only"
    runs = [] if status == "skipped" else [{"status": status, "validations": validations,
        "final_output": "WAZA_CALIBRATION_42"}] * trials
    tasks.append({"test_id": task_id, "status": status, "runs": runs})
counts = {s: sum(t["status"] == s for t in tasks) for s in ("passed", "failed", "error", "skipped")}
credits = 11 if mode == "budget" else 0.5
usage = {} if mode == "missingcredit" else {"ai_credits": credits}
data = {"config": {"engine_type": "copilot-sdk", "model_id": actor, "judge_model": judge, "runs_per_test": trials},
        "summary": {"total_tests": len(tasks), "succeeded": counts["passed"], "failed": counts["failed"],
                    "errors": counts["error"], "skipped": counts["skipped"], "usage": usage}, "tasks": tasks}
out.write_text(json.dumps(data))
if mode != "badjunit":
    junit.write_text(f'<testsuites tests="{len(tasks)}" failures="{counts["failed"]}" errors="{counts["error"]}"/>')
if mode == "mutation":
    target = Path(os.environ["FAKE_CHECKOUT"]) / "README.md"
    target.chmod(0o644)
    target.write_text("changed outside disposable copy")
sys.exit(1 if counts["failed"] or counts["error"] else 0)
'''


class RunnerControls(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        base = Path(self.temp.name)
        self.root = base / "checkout"
        self.root.mkdir()
        (self.root / "scripts").mkdir()
        (self.root / "config").mkdir()
        for name in ("eval_cost.py", "eval_contract.py", "run-behavioral-suites.sh"):
            shutil.copy2(ROOT / "scripts" / name, self.root / "scripts" / name)
        shutil.copy2(ROOT / "config/eval-models.json", self.root / "config/eval-models.json")
        shutil.copytree(ROOT / "tests/fixtures/eval-calibration",
                        self.root / "tests/fixtures/eval-calibration")
        (self.root / "README.md").write_text("original")
        for name in ("alpha", "beta"):
            suite = self.root / "evals" / name
            (suite / "tasks").mkdir(parents=True)
            (suite / "eval.yaml").write_text("config: {trials_per_task: 1, model: claude-haiku-4.5}\ntasks: ['tasks/*.yaml']\n")
            (suite / "tasks/one.yaml").write_text("id: one\ngraders: [{name: output, type: text}]\n")
        subprocess.run(["git", "init", "-q", str(self.root)], check=True)
        subprocess.run(["git", "-C", str(self.root), "add", "."], check=True)
        subprocess.run(["git", "-C", str(self.root), "-c", "user.name=Test", "-c",
                        "user.email=test@example.invalid", "commit", "-qm", "fixture"], check=True)
        self.bin = base / "bin"
        self.bin.mkdir()
        waza = self.bin / "waza"
        waza.write_text(FAKE_WAZA)
        waza.chmod(0o755)
        self.log = self.bin / "calls"
        self.results = base / "results"

    def run_wrapper(self, mode, calibration=False, matrix="", trials="0", suite=""):
        env = os.environ.copy()
        for name in ("COPILOT_GITHUB_TOKEN", "GITHUB_TOKEN", "GH_TOKEN", "WAZA_MODEL", "WAZA_JUDGE_MODEL"):
            env.pop(name, None)
        env.update(PATH=str(self.bin) + os.pathsep + env["PATH"],
                   FAKE_MODE=mode, FAKE_LOG=str(self.log), FAKE_CHECKOUT=str(self.root),
                   RUNNER_TEMP=self.temp.name, WAZA_MAX_CREDITS="10",
                   WAZA_CALIBRATION_ONLY="true" if calibration else "false",
                   WAZA_MODELS=matrix, WAZA_TRIALS=trials)
        proc = subprocess.run(["bash", str(self.root / "scripts/run-behavioral-suites.sh"),
                               str(self.results), suite], env=env, text=True, capture_output=True, timeout=30)
        calls = self.log.read_text().splitlines() if self.log.exists() else []
        return proc, calls

    def test_completed_catalog_pass(self):
        p, calls = self.run_wrapper("pass")
        self.assertEqual(p.returncode, 0, p.stdout + p.stderr)
        self.assertEqual(len(calls), 2)

    def test_completed_behavioral_failure_is_red_not_infrastructure(self):
        p, calls = self.run_wrapper("fail")
        self.assertEqual(p.returncode, 1, p.stdout + p.stderr)
        self.assertEqual(len(calls), 2)
        self.assertIn("RAN/FAIL", p.stdout)

    def test_incomplete_or_overbudget_aborts_before_next_suite(self):
        # Each mode gets an independent disposable checkout and fresh report directory.
        for mode in ("missing", "setup", "malformed", "skip", "timeout", "partial",
                     "badjunit", "missingcredit", "budget", "mutation"):
            with self.subTest(mode=mode):
                fixture = RunnerControls()
                fixture.setUp()
                try:
                    p, calls = fixture.run_wrapper(mode)
                    self.assertNotEqual(p.returncode, 0, p.stdout + p.stderr)
                    self.assertEqual(len(calls), 1, p.stdout + p.stderr)
                finally:
                    fixture.doCleanups()

    def test_stale_evidence_prevents_execution(self):
        (self.results / "alpha").mkdir(parents=True)
        (self.results / "alpha/results.json").write_text("{}")
        p, calls = self.run_wrapper("pass")
        self.assertNotEqual(p.returncode, 0)
        self.assertEqual(calls, [])

    def test_expected_calibration_failure_can_be_green(self):
        p, calls = self.run_wrapper("calibration", calibration=True)
        self.assertEqual(p.returncode, 0, p.stdout + p.stderr)
        self.assertEqual(len(calls), 1)
        self.assertIn("Calibration: PASS", p.stdout)

    def test_matrix_has_distinct_evidence_and_explicit_trials(self):
        p, calls = self.run_wrapper("pass", matrix="mai-code-2-flash,claude-haiku-5.5", trials="2", suite="alpha")
        self.assertEqual(p.returncode, 0, p.stdout + p.stderr)
        self.assertEqual(len(calls), 2)
        for model in ("mai-code-2-flash", "claude-haiku-5.5"):
            data = json.loads((self.results / ("alpha--" + model) / "results.json").read_text())
            self.assertEqual(data["config"]["model_id"], model)
            self.assertEqual(data["config"]["runs_per_test"], 2)
            status = json.loads((self.results / ("alpha--" + model) / "evidence-status.json").read_text())
            self.assertEqual(status["execution_status"], "RAN/PASS")
            self.assertEqual(status["tasks"][0]["passed_trials"], 2)

    def test_unavailable_matrix_model_aborts_before_inference(self):
        p, calls = self.run_wrapper("pass", matrix="claude-haiku-5.5,claude-sonnet-5.5", suite="alpha")
        self.assertNotEqual(p.returncode, 0)
        self.assertEqual(calls, [])

    def test_missing_candidate_evidence_is_red(self):
        p, calls = self.run_wrapper("calibration-broken", calibration=True)
        self.assertNotEqual(p.returncode, 0, p.stdout + p.stderr)
        self.assertEqual(len(calls), 1)


class CredentialControls(unittest.TestCase):
    def test_personal_manual_missing_credential_refuses(self):
        workflow = yaml.safe_load((ROOT / ".github/workflows/eval-behavioral.yml").read_text())
        steps = workflow["jobs"]["evaluate"]["steps"]
        detect = next(s for s in steps if s.get("id") == "credentials")
        reject = next(s for s in steps if s.get("name") == "Reject manual run without model credential")
        with tempfile.TemporaryDirectory() as tmp:
            output = Path(tmp) / "output"
            env = dict(os.environ, GITHUB_OUTPUT=str(output), REPOSITORY_OWNER_TYPE="User",
                       GITHUB_EVENT_NAME="workflow_dispatch", COPILOT_GITHUB_TOKEN="")
            p = subprocess.run(["bash", "-c", detect["run"]], env=env, capture_output=True, text=True)
            self.assertEqual(p.returncode, 0)
            self.assertIn("available=false", output.read_text())
            self.assertIn("mode=none", output.read_text())
            self.assertIn("steps.credentials.outputs.available != 'true'", reject["if"])
            p = subprocess.run(["bash", "-c", reject["run"]], env=env, capture_output=True, text=True)
            self.assertNotEqual(p.returncode, 0)


if __name__ == "__main__":
    unittest.main()
