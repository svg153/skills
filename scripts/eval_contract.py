#!/usr/bin/env python3
"""Read the declared catalog task and grader identities before model execution."""

import argparse
import json
import hashlib
from pathlib import Path

import yaml


def read_mapping(path: Path) -> dict:
    data = yaml.safe_load(path.read_text(encoding="utf-8"))
    if not isinstance(data, dict):
        raise ValueError(f"{path}: expected a YAML mapping")
    return data


def grader_map(items) -> dict[str, str]:
    if not isinstance(items, list):
        raise ValueError("graders must be a list")
    result = {}
    for item in items:
        if not isinstance(item, dict):
            raise ValueError("malformed grader")
        name, kind = item.get("name"), item.get("type")
        if not isinstance(name, str) or not name or not isinstance(kind, str) or not kind or name in result:
            raise ValueError("missing or duplicate grader identity")
        result[name] = kind
    return result


def declared_contract(path: Path, actor=None, judge=None, trial_override=0, fallback=None) -> dict:
    spec = read_mapping(path)
    config = spec.get("config")
    if not isinstance(config, dict):
        raise ValueError("missing eval config")
    trials = trial_override or config.get("trials_per_task", 1)
    model = actor or config.get("model") or fallback
    judge_model = judge or config.get("judge_model") or model
    if type(trials) is not int or trials < 1:
        raise ValueError("invalid trial count")
    if spec.get("tasks") != ["tasks/*.yaml"]:
        raise ValueError("catalog contract requires tasks/*.yaml")
    common = grader_map(spec.get("graders", []))
    tasks = {}
    task_hashes = {}
    grader_models = set()
    for grader in spec.get("graders", []):
        if grader.get("type") == "prompt" and isinstance(grader.get("config"), dict) and grader["config"].get("model"):
            grader_models.add(grader["config"]["model"])
    for task_path in sorted(path.parent.glob("tasks/*.yaml")):
        task = read_mapping(task_path)
        task_id = task.get("id")
        if not isinstance(task_id, str) or not task_id or task_id in tasks:
            raise ValueError("missing or duplicate task ID")
        if task.get("checkpoints"):
            raise ValueError("checkpoint evidence is not yet supported by the catalog contract")
        own = grader_map(task.get("graders", []))
        for grader in task.get("graders", []):
            if grader.get("type") == "prompt" and isinstance(grader.get("config"), dict) and grader["config"].get("model"):
                grader_models.add(grader["config"]["model"])
        if common.keys() & own.keys():
            raise ValueError("duplicate task/eval grader identity")
        effective = {**common, **own}
        if not effective:
            raise ValueError("no declared grader")
        tasks[task_id] = effective
        task_hashes[task_id] = hashlib.sha256(task_path.read_bytes()).hexdigest()
    if not tasks:
        raise ValueError("no declared tasks")
    return {"trials": trials, "tasks": tasks, "model": model, "judge_model": judge_model,
            "grader_models": sorted(grader_models), "skill": spec.get("skill"),
            "suite_sha256": hashlib.sha256(path.read_bytes()).hexdigest(),
            "task_sha256": task_hashes}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("spec", type=Path)
    parser.add_argument("--actor")
    parser.add_argument("--judge")
    parser.add_argument("--fallback")
    parser.add_argument("--trials", type=int, default=0)
    args = parser.parse_args()
    print(json.dumps(declared_contract(args.spec, args.actor, args.judge, args.trials, args.fallback)))


if __name__ == "__main__":
    main()
