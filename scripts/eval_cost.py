#!/usr/bin/env python3
"""Cost controls for the trusted, model-backed Waza evaluations.

Subcommands (all stdlib only, so they run on a bare GitHub-hosted runner):

  select   decide which suites a run must evaluate (see docs/evals.md)
  summary  render per-suite AI Credits as Markdown for $GITHUB_STEP_SUMMARY
  guard    fail-closed cumulative AI-credit check across the suites a run has finished
  evidence verify that a Waza exit code has actual, complete grader evidence

The decision logic lives in pure functions (`pick_baseline`, `suite_inputs`,
`select_suites`, `ai_credits`, `premium_requests`, `guard_budget`) so it is unit-tested
without git or gh.
"""

from __future__ import annotations

import argparse
import json
import math
import os
import xml.etree.ElementTree as ET
import re
import subprocess
import sys
from dataclasses import dataclass
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]

# Single source of truth for dispatch admission. A documented ID is not a
# guarantee that the current credential can use it or that a skill passes.
MODEL_REGISTRY = json.loads((ROOT / "config/eval-models.json").read_text(encoding="utf-8"))
ALLOWED_MODELS = tuple(model["id"] for model in MODEL_REGISTRY["models"] if model["dispatch"])
DEFAULT_ACTOR = MODEL_REGISTRY["default_actor"]

# Changing any of these invalidates every suite's last result. scripts/eval_cost.py
# is intentionally absent: it only decides what to run and is unit-tested, so editing
# it must not trigger a full paid run.
SHARED_PATHS = (
    "scripts/run-behavioral-suites.sh",
    "config/eval-models.json",
    "scripts/eval_contract.py",
    "scripts/install-waza-ci.sh",
    ".github/workflows/eval-behavioral.yml",
)

BASELINE_ARTIFACT = "waza-eval-baseline"
SHA_RE = re.compile(r"^[0-9a-f]{40}$")
SUITE_RE = re.compile(r"^[a-z0-9-]+$")


@dataclass(frozen=True)
class Selection:
    run: bool  # False: execute nothing
    suites: tuple[str, ...]  # empty with run=True means "every suite"
    reason: str


def pick_baseline(artifacts_response: dict, default_branch: str) -> str | None:
    """Head SHA of the newest unexpired baseline marker from the default branch.

    `artifacts_response` is the JSON of `GET /repos/{r}/actions/artifacts?name=...`
    (newest first). A marker is only uploaded by a run that executed suites and
    finished successfully, so its existence is the "last successful model-backed run".
    """
    artifacts = artifacts_response.get("artifacts") if isinstance(artifacts_response, dict) else None
    for art in artifacts or []:
        if not isinstance(art, dict) or art.get("name") != BASELINE_ARTIFACT or art.get("expired"):
            continue
        run = art.get("workflow_run") or {}
        sha = run.get("head_sha")
        if run.get("head_branch") == default_branch and isinstance(sha, str) and SHA_RE.match(sha):
            return sha
    return None


def skill_name_from_spec(text: str) -> str | None:
    match = re.search(r"^skill:\s*['\"]?([A-Za-z0-9._-]+)['\"]?\s*(?:#.*)?$", text, re.MULTILINE)
    return match.group(1) if match else None


def skill_dirs(root: Path, skill: str) -> list[str]:
    """skills/<skill>/ and plugins/*/skills/<skill>/ (repo-relative, trailing slash)."""
    found = []
    if (root / "skills" / skill / "SKILL.md").is_file():
        found.append(f"skills/{skill}/")
    plugins = root / "plugins"
    if plugins.is_dir():
        for cand in sorted(plugins.glob(f"*/skills/{skill}/SKILL.md")):
            found.append(cand.parent.relative_to(root).as_posix() + "/")
    return found


def suite_inputs(root: Path) -> dict[str, tuple[str, ...]]:
    """suite name -> repo-relative path prefixes that are inputs of that suite."""
    inputs: dict[str, tuple[str, ...]] = {}
    for spec in sorted((root / "evals").glob("*/eval.yaml")):
        suite = spec.parent.name
        prefixes = [f"evals/{suite}/"]
        skill = skill_name_from_spec(spec.read_text(encoding="utf-8"))
        # A missing/unparseable skill field cannot hide changes: the suite then
        # depends on evals/<suite>/ only, and validate-evals.py rejects it anyway.
        if skill:
            prefixes += skill_dirs(root, skill)
        inputs[suite] = tuple(prefixes)
    return inputs


def select_suites(
    event: str,
    changed: list[str] | None,
    inputs: dict[str, tuple[str, ...]],
    requested_suite: str = "",
    force_all: bool = False,
) -> Selection:
    """Pure selection policy.

    `changed` is the file list between baseline and HEAD, or None when there is no
    usable baseline.
    """
    if event != "schedule":
        if force_all or not requested_suite:
            return Selection(True, (), "manual dispatch: every suite" + (" (force_all)" if force_all else ""))
        if requested_suite not in inputs:
            raise ValueError(f"unknown suite {requested_suite!r}")
        return Selection(True, (requested_suite,), f"manual dispatch: suite {requested_suite}")

    if changed is None:
        return Selection(
            False,
            (),
            "no baseline (no unexpired successful model-backed run found): nothing evaluated; "
            "dispatch one full run to create it",
        )
    shared = sorted(p for p in changed if p in SHARED_PATHS)
    if shared:
        return Selection(True, (), "shared eval machinery changed (" + ", ".join(shared) + "): every suite")
    hit = tuple(
        suite
        for suite, prefixes in sorted(inputs.items())
        if any(p.startswith(prefix) for p in changed for prefix in prefixes)
    )
    if not hit:
        return Selection(False, (), "no suite inputs changed since the last model-backed run")
    return Selection(True, hit, f"{len(hit)} changed suite(s)")


def _num(value) -> float | None:
    if not isinstance(value, (int, float)) or isinstance(value, bool):
        return None
    try:
        number = float(value)
    except (OverflowError, ValueError):
        return None
    return number if math.isfinite(number) and number >= 0 else None


def ai_credits(results: object) -> float | None:
    """AI Credits of one Waza results.json, or None when not reported.

    Waza 0.41 writes summary.usage.ai_credits (authoritative, from the Copilot SDK)
    and model_metrics.<model>.ai_credits. The field is omitted, never zero-filled,
    when the SDK reported no final total, so a present 0 is a real value. When only
    per-model values exist they are summed only if every model reports one: Waza
    treats a partial aggregate as unavailable and so do we.
    """
    usage = _usage(results)
    if usage is None:
        return None
    total = _num(usage.get("ai_credits"))
    if total is not None:
        return total
    metrics = usage.get("model_metrics")
    if isinstance(metrics, dict) and metrics:
        values = [_num(m.get("ai_credits")) if isinstance(m, dict) else None for m in metrics.values()]
        if all(v is not None for v in values):
            return float(sum(values))
    return None


def guard_budget(results_root: Path, cap: float) -> tuple[float, list[str]]:
    """Sum AI Credits of the finished suites and list the ones that cannot be verified.

    Waza has no atomic spend cap, so the guard runs between suites: credits already
    written to disk are summed, and a suite whose usage is missing makes the total a
    lower bound, which the caller must treat as failure (fail-closed). `cap` is part
    of the signature but the comparison lives in `_cmd_guard`.
    """
    total = 0.0
    problems: list[str] = []
    for path in sorted(results_root.glob("*/results.json")):
        try:
            data = json.loads(path.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            data = None
        credits = ai_credits(data)
        if credits is None:
            problems.append(f"{path.parent.name}: AI Credits not reported")
        else:
            total += credits
    return total, problems


def premium_requests(results: object) -> float | None:
    """Legacy premium requests (results written before Waza 0.41), or None.

    Only a fallback for old results: Waza 0.41 still writes summary.usage.premium_requests
    but AI Credits are the billing unit. Zero is treated as "not reported" because
    Waza writes 0 when the SDK sent no count. Falls back to summing per-run usage.
    """
    if not isinstance(results, dict):
        return None
    usage = _usage(results)
    total = _num(usage.get("premium_requests")) if usage is not None else None
    if total:
        return total
    total = 0.0
    for task in results.get("tasks") or []:
        for run in (task.get("runs") or []) if isinstance(task, dict) else []:
            run_usage = run.get("usage") if isinstance(run, dict) else None
            total += (_num(run_usage.get("premium_requests")) or 0.0) if isinstance(run_usage, dict) else 0.0
    return total or None


def _usage(results: object) -> dict | None:
    if not isinstance(results, dict):
        return None
    summary = results.get("summary")
    usage = summary.get("usage") if isinstance(summary, dict) else None
    return usage if isinstance(usage, dict) else None


def render_summary(results_root: Path, model_override: str = "") -> str:
    title = "## AI Credits per suite"
    lines = [
        title,
        "",
        "| Suite | Model | AI Credits | Tasks |",
        "| --- | --- | ---: | ---: |",
    ]
    grand, legacy, missing, rows = 0.0, 0.0, 0, 0
    for path in sorted(results_root.glob("*/results.json")):
        rows += 1
        try:
            data = json.loads(path.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            data = None
        cfg = data.get("config") if isinstance(data, dict) else None
        model = (cfg.get("model_id") if isinstance(cfg, dict) else "") or model_override or "default"
        tasks = len(data.get("tasks") or []) if isinstance(data, dict) else 0
        credits = ai_credits(data)
        if credits is not None:
            grand += credits
            cell = f"{credits:.4g}"
        else:
            prem = premium_requests(data)
            if prem is None:
                missing += 1
                cell = "not reported"
            else:
                legacy += prem
                cell = f"{prem:g} premium requests (legacy)"
        lines.append(f"| {path.parent.name} | {model} | {cell} | {tasks} |")
    if not rows:
        return f"{title}\n\nNo results.json was produced, so no usage is available.\n"
    total = f"**{grand:.4g}**" + (" (partial)" if missing or legacy else "")
    lines.append(f"| **Total** | | {total} | |")
    notes = []
    if legacy:
        notes.append(f"Some suites only report legacy premium requests ({legacy:g} in total, not included above).")
    if missing:
        notes.append(f"{missing} suite(s) reported no usage (missing or unparsable results.json); the total is a lower bound.")
    if notes:
        lines += [""] + notes
    return "\n".join(lines) + "\n"


def _changed_files(base: str, root: Path) -> list[str] | None:
    if not SHA_RE.match(base):
        return None
    proc = subprocess.run(
        ["git", "-C", str(root), "diff", "--name-only", "-z", f"{base}..HEAD"],
        capture_output=True,
        check=False,
    )
    if proc.returncode != 0:  # baseline commit unreachable (history rewritten)
        return None
    return [p for p in proc.stdout.decode("utf-8", "replace").split("\0") if p]


def _cmd_select(args: argparse.Namespace) -> int:
    if args.suite and not SUITE_RE.match(args.suite):
        print("::error::invalid suite name (allowed: [a-z0-9-]+)", file=sys.stderr)
        return 2
    root = Path(args.root).resolve()
    inputs = suite_inputs(root)
    changed = None
    baseline = ""
    if args.event == "schedule":
        artifacts = {}
        if args.artifacts_json and Path(args.artifacts_json).is_file():
            try:
                artifacts = json.loads(Path(args.artifacts_json).read_text(encoding="utf-8"))
            except ValueError:
                artifacts = {}
        baseline = pick_baseline(artifacts, args.default_branch) or ""
        changed = _changed_files(baseline, root) if baseline else None
    try:
        sel = select_suites(args.event, changed, inputs, args.suite, args.force_all == "true")
    except ValueError as exc:
        print(f"::error::{exc}", file=sys.stderr)
        return 2
    print(f"run={'true' if sel.run else 'false'}")
    print(f"suites={','.join(sel.suites)}")
    print(f"baseline={baseline}")
    print(f"reason={sel.reason}")
    return 0


def _cmd_guard(args: argparse.Namespace) -> int:
    cap = args.cap
    if not math.isfinite(cap) or cap < 0:
        print("::error::invalid AI-credit cap", file=sys.stderr)
        return 2
    if cap == 0:
        print("budget guard disabled (cap=0)")
        return 0
    total, problems = guard_budget(Path(args.results_root), cap)
    if problems:
        print(
            "::error::budget guard fail-closed: cannot verify spend ("
            + "; ".join(problems)
            + ")",
            file=sys.stderr,
        )
        return 1
    if total > cap or (args.require_headroom and total >= cap):
        print(
            f"::error::cumulative AI Credits {total:.4g} exceed run cap {cap:.4g}; "
            "aborting before further suites",
            file=sys.stderr,
        )
        return 1
    print(f"budget guard: cumulative {total:.4g} / cap {cap:.4g} AI Credits")
    return 0


def evidence_status(data: object, exit_code: int, contract: dict | None = None) -> tuple[str, str]:
    """Classify a completed catalog run, without treating skipped or broken results as PASS.

    The Waza 0.42.3 result contract is intentionally separate from cost reporting.
    A valid negative control is RAN/FAIL, not ERROR. Only a consistent report
    with real per-run grader verdicts is evidence of behavior.
    """
    if not isinstance(data, dict):
        return "ERROR", "missing or invalid results.json"
    if exit_code not in (0, 1):
        return "ERROR", f"Waza exited with operational status {exit_code}"
    summary, tasks, config = data.get("summary"), data.get("tasks"), data.get("config")
    if not isinstance(summary, dict) or not isinstance(tasks, list) or not isinstance(config, dict):
        return "ERROR", "missing summary, tasks or config"
    if config.get("engine_type") != "copilot-sdk":
        return "ERROR", "expected trusted copilot-sdk execution"
    counts = [summary.get(key) for key in ("total_tests", "succeeded", "failed", "errors", "skipped")]
    if any(type(n) is not int or n < 0 for n in counts):
        return "ERROR", "invalid summary counts"
    total, passed, failed, errors, skipped = counts
    if errors:
        return "ERROR", f"{errors} task(s) reported execution or grader errors"
    if skipped:
        return "SKIPPED", f"{skipped} task(s) skipped; no complete behavioral evidence"
    trials = config.get("runs_per_test")
    if type(trials) is not int or trials < 1:
        return "ERROR", "missing or invalid trial count"
    if not total or len(tasks) != total or passed + failed != total:
        return "ERROR", "empty or inconsistent task counts"
    if contract is not None and contract.get("model") and config.get("model_id") != contract["model"]:
        return "ERROR", "reported actor differs from requested model"
    if contract is not None and contract.get("judge_model") and config.get("judge_model") != contract["judge_model"]:
        return "ERROR", "reported judge differs from requested model"
    if contract is not None and (trials != contract.get("trials") or not isinstance(contract.get("tasks"), dict)):
        return "ERROR", "trial count disagrees with declared contract"
    statuses = {"passed": 0, "failed": 0}
    seen = set()
    for task in tasks:
        if not isinstance(task, dict):
            return "ERROR", "malformed task"
        name, status, runs = task.get("test_id"), task.get("status"), task.get("runs")
        if not isinstance(name, str) or not name or name in seen:
            return "ERROR", "missing or duplicate task ID"
        seen.add(name)
        if status == "skipped":
            return "SKIPPED", f"{name}: task skipped"
        if status not in statuses:
            return "ERROR", f"{name}: unexpected task status {status!r}"
        statuses[status] += 1
        if not isinstance(runs, list) or len(runs) != trials:
            return "ERROR", f"{name}: missing or incomplete trial evidence"
        for run in runs:
            if not isinstance(run, dict):
                return "ERROR", f"{name}: malformed trial"
            if run.get("status") == "skipped":
                return "SKIPPED", f"{name}: trial skipped"
            if run.get("status") not in statuses or run.get("error_msg"):
                return "ERROR", f"{name}: trial did not complete successfully"
            verdicts = run.get("validations")
            if not isinstance(verdicts, dict) or not verdicts:
                return "ERROR", f"{name}: no executed grader verdicts"
            if contract is not None:
                declared = contract["tasks"].get(name)
                if not isinstance(declared, dict):
                    return "ERROR", f"{name}: undeclared task"
                for grader, kind in declared.items():
                    observed = verdicts.get(grader)
                    if not isinstance(observed, dict) or observed.get("type") != kind:
                        return "ERROR", f"{name}: missing or mismatched declared grader {grader}"
            for verdict in verdicts.values():
                if not isinstance(verdict, dict) or type(verdict.get("passed")) is not bool:
                    return "ERROR", f"{name}: malformed grader verdict"
                if "judge returned no verdict" in str(verdict.get("feedback", "")).lower():
                    return "ERROR", f"{name}: judge returned no verdict"
            if run.get("status") == "passed" and any(not v["passed"] for v in verdicts.values()):
                return "ERROR", f"{name}: passed trial contains a failed grader"
            if run.get("status") == "failed" and all(v["passed"] for v in verdicts.values()):
                return "ERROR", f"{name}: failed trial has no failed grader evidence"
    if contract is not None and seen != set(contract["tasks"]):
        return "ERROR", "task IDs disagree with declared contract"
    if statuses != {"passed": passed, "failed": failed}:
        return "ERROR", "task status counts disagree with summary"
    if exit_code != int(failed > 0):
        return "ERROR", "Waza exit code disagrees with grader evidence"
    return ("RAN/FAIL" if failed else "RAN/PASS"), f"{passed} passed, {failed} failed"


def calibration_result(data: dict) -> tuple[bool, str]:
    """Accept only the known control pair, with explicit independent judge verdicts."""
    tasks = {task["test_id"]: task for task in data["tasks"]}
    expected = {"waza-calibration-known-good": True,
                "waza-calibration-deliberate-failure": False}
    if set(tasks) != set(expected) or data["config"]["runs_per_test"] != 1:
        return False, "wrong control pair or trial count"
    for task_id, should_pass in expected.items():
        task = tasks[task_id]
        run = task["runs"][0]
        if task["status"] != ("passed" if should_pass else "failed"):
            return False, f"{task_id}: unexpected task status"
        if str(run.get("final_output", "")).strip() != "WAZA_CALIBRATION_42":
            return False, f"{task_id}: actor output did not match the control"
        verdicts = run["validations"]
        text = verdicts.get("actor_output_control", {})
        judge = verdicts.get("independent_judge", {})
        if text.get("passed") is not True or judge.get("passed") is not should_pass:
            return False, f"{task_id}: unexpected control verdict"
        details = judge.get("details", {})
        if not isinstance(details, dict):
            return False, f"{task_id}: missing judge details"
        prompt = details.get("prompt", "")
        if not isinstance(prompt, str) or not all(mark in prompt for mark in
                ("## Task input", "## Candidate output", "WAZA_CALIBRATION_42")):
            return False, f"{task_id}: missing candidate evidence in judge prompt"
        verdict = details.get("passes" if should_pass else "failures")
        if not verdict:
            return False, f"{task_id}: no explicit judge verdict recorded"
    return True, "known-good passed and deliberate failure failed for the expected reason"


def cell_evidence(data: object, contract: dict | None, status: str, reason: str,
                  exit_code: int, calibration: bool = False) -> dict:
    """Small normalized evidence index; raw Waza JSON/JUnit remain authoritative."""
    data = data if isinstance(data, dict) else {}
    config = data.get("config") or {}
    config = config if isinstance(config, dict) else {}
    contract = contract or {}
    usage = _usage(data) or {}
    models = usage.get("model_metrics")
    model = config.get("model_id")
    tier = next((m["tier"] for m in MODEL_REGISTRY["models"] if m["id"] == model), "unknown")
    observed = sorted(models) if isinstance(models, dict) else []
    result = {
        "schema_version": 1, "kind": "calibration" if calibration else "catalog",
        "execution_status": status, "reason": reason, "waza_exit_code": exit_code,
        "skill": contract.get("skill"), "suite_sha256": contract.get("suite_sha256"),
        "task_sha256": contract.get("task_sha256"), "commit_sha": os.environ.get("GITHUB_SHA"),
        "engine": config.get("engine_type"), "engine_version": os.environ.get("WAZA_VERSION_OBSERVED"),
        "model": model, "judge_model": config.get("judge_model"),
        "observed_usage_models": observed, "tier": tier, "trials": config.get("runs_per_test"),
        "timestamp": data.get("timestamp"), "ai_credits": ai_credits(data),
        "usage": {key: usage.get(key) for key in
                  ("input_tokens", "output_tokens", "cache_read_tokens", "cache_write_tokens")},
        "run_url": ("https://github.com/" + os.environ["GITHUB_REPOSITORY"] + "/actions/runs/" +
                    os.environ["GITHUB_RUN_ID"]) if os.environ.get("GITHUB_REPOSITORY") and
                    os.environ.get("GITHUB_RUN_ID") else None,
        "tasks": [],
    }
    # Invalid or omitted evidence must not be transformed into skill-quality scores.
    if status not in ("RAN/PASS", "RAN/FAIL"):
        return result
    for task in data["tasks"]:
        runs = task["runs"]
        grader_counts = {}
        for run in runs:
            for name, verdict in run["validations"].items():
                counts = grader_counts.setdefault(name, {"passed": 0, "failed": 0})
                counts["passed" if verdict["passed"] else "failed"] += 1
        passed = sum(run["status"] == "passed" for run in runs)
        result["tasks"].append({"id": task["test_id"], "status": task["status"],
                                "passed_trials": passed, "trials": len(runs),
                                "pass_rate": passed / len(runs), "graders": grader_counts})
    return result


def collect_evidence(results_root: Path) -> list[dict]:
    cells = []
    for directory in sorted(p for p in results_root.iterdir() if p.is_dir()) if results_root.is_dir() else []:
        path = directory / "evidence-status.json"
        try:
            item = json.loads(path.read_text(encoding="utf-8"))
            if not isinstance(item, dict):
                raise ValueError("invalid cell")
        except (OSError, ValueError):
            item = {"execution_status": "INCOMPLETE" if not path.exists() else "ERROR",
                    "reason": "no completed cell evidence" if not path.exists() else "unreadable normalized cell"}
        cells.append({"cell": path.parent.name, "raw_result": str(path.relative_to(results_root).parent / "results.json"),
                      **item})
    return cells


def render_task_evidence(cells: list[dict]) -> str:
    if not cells:
        return ""
    lines = ["", "## Per-cell execution and task evidence", "",
             "| Cell | Actor | Judge | Status | Task | Passed/trials | AI Credits (cell total) |",
             "| --- | --- | --- | --- | --- | ---: | ---: |"]
    for cell in cells:
        tasks = cell.get("tasks") or [{}]
        for index, task in enumerate(tasks):
            counts = f"{task['passed_trials']}/{task['trials']}" if "passed_trials" in task else "not measured"
            credits = cell.get("ai_credits")
            cost = f"{credits:.6g}" if index == 0 and credits is not None else ""
            fields = (cell.get("cell"), cell.get("model"), cell.get("judge_model"),
                      cell.get("execution_status"), task.get("id"), counts, cost)
            lines.append("| " + " | ".join(str(value or "").replace("|", "&#124;").replace("\n", " ") for value in fields) + " |")
    lines += ["", "Calibration cells are evaluator controls, not skill quality; single-trial rates are smoke evidence."]
    return "\n".join(lines) + "\n"


def _cmd_evidence(args: argparse.Namespace) -> int:
    try:
        data = json.loads(Path(args.report).read_text(encoding="utf-8"))
    except (OSError, ValueError):
        data = None
    contract = None
    if args.contract:
        try:
            contract = json.loads(Path(args.contract).read_text(encoding="utf-8"))
            if not isinstance(contract, dict):
                raise ValueError("invalid contract")
        except (OSError, ValueError):
            print("Evidence status: ERROR (missing or invalid declared contract)")
            return 1
    status, reason = evidence_status(data, args.exit_code, contract)
    if status in ("RAN/PASS", "RAN/FAIL") and args.junit:
        try:
            root = ET.parse(args.junit).getroot()
            summary = data["summary"]
            if root.tag != "testsuites" or any(int(root.attrib[key]) != summary[field] for key, field in
                (("tests", "total_tests"), ("failures", "failed"), ("errors", "errors"))):
                raise ValueError("JUnit counts disagree")
        except (OSError, ET.ParseError, KeyError, ValueError):
            status, reason = "ERROR", "missing, malformed or inconsistent JUnit report"
    print(f"Evidence status: {status} ({reason})")
    if args.status_output:
        payload = cell_evidence(data, contract, status, reason, args.exit_code, args.calibration)
        if args.calibration:
            payload["calibration_passed"] = status == "RAN/FAIL" and calibration_result(data)[0]
        Path(args.status_output).write_text(json.dumps(payload, indent=2) + "\n", encoding="utf-8")
    if args.calibration:
        if status != "RAN/FAIL":
            print("Calibration: ERROR (expected a completed deliberate failure)")
            return 1
        ok, why = calibration_result(data)
        print(f"Calibration: {'PASS' if ok else 'FAIL'} ({why})")
        return 0 if ok else 1
    return 0 if status in ("RAN/PASS", "RAN/FAIL") else 1


def available_models(inventory: object) -> set[str]:
    if not isinstance(inventory, list):
        raise ValueError("SDK model inventory must be a list")
    return {item["id"] for item in inventory if isinstance(item, dict)
            and isinstance(item.get("id"), str)
            and (not isinstance(item.get("policy"), dict) or
                 item["policy"].get("state") not in {"disabled", "blocked", "unavailable"})}


def _cmd_available(args: argparse.Namespace) -> int:
    try:
        available = available_models(json.loads(Path(args.inventory).read_text(encoding="utf-8")))
    except (OSError, ValueError):
        print("::error::cannot parse SDK model inventory", file=sys.stderr)
        return 2
    missing = [model for model in args.models if model not in ALLOWED_MODELS or model not in available]
    if missing:
        print("::error::selected model(s) unavailable or not allowlisted: " + ", ".join(missing),
              file=sys.stderr)
        return 2
    return 0


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest="cmd", required=True)
    sel = sub.add_parser("select")
    sel.add_argument("--event", required=True)
    sel.add_argument("--suite", default="")
    sel.add_argument("--force-all", default="false")
    sel.add_argument("--default-branch", default="main")
    sel.add_argument("--artifacts-json", default="")
    sel.add_argument("--root", default=str(ROOT))
    summ = sub.add_parser("summary")
    summ.add_argument("results_root")
    summ.add_argument("--model", default="")
    summ.add_argument("--evidence-json")
    guard = sub.add_parser("guard")
    guard.add_argument("results_root")
    guard.add_argument("--cap", type=float, required=True)
    guard.add_argument("--require-headroom", action="store_true")
    available = sub.add_parser("available")
    available.add_argument("inventory")
    available.add_argument("models", nargs="+")
    model = sub.add_parser("model")
    model.add_argument("id", nargs="?")
    model.add_argument("--default-actor", action="store_true")
    evidence = sub.add_parser("evidence")
    evidence.add_argument("report")
    evidence.add_argument("--exit-code", type=int, required=True)
    evidence.add_argument("--contract")
    evidence.add_argument("--junit")
    evidence.add_argument("--calibration", action="store_true")
    evidence.add_argument("--status-output")
    args = parser.parse_args(argv)
    if args.cmd == "select":
        return _cmd_select(args)
    if args.cmd == "guard":
        return _cmd_guard(args)
    if args.cmd == "available":
        return _cmd_available(args)
    if args.cmd == "model":
        if args.default_actor:
            print(DEFAULT_ACTOR)
            return 0
        if args.id not in ALLOWED_MODELS:
            print(f"::error::model {args.id!r} is not in the evaluation registry", file=sys.stderr)
            return 2
        return 0
    if args.cmd == "evidence":
        return _cmd_evidence(args)
    root = Path(args.results_root)
    cells = collect_evidence(root)
    if args.evidence_json:
        Path(args.evidence_json).write_text(json.dumps({"schema_version": 1, "cells": cells}, indent=2) + "\n", encoding="utf-8")
    sys.stdout.write(render_summary(root, args.model) + render_task_evidence(cells))
    return 0


if __name__ == "__main__":
    sys.exit(main())
