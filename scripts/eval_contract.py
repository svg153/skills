#!/usr/bin/env python3
"""Read the declared catalog task and grader identities before model execution."""

import argparse
import json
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


def declared_contract(path: Path) -> dict:
    spec = read_mapping(path)
    config = spec.get("config")
    if not isinstance(config, dict):
        raise ValueError("missing eval config")
    trials = config.get("trials_per_task", 1)
    if type(trials) is not int or trials < 1:
        raise ValueError("invalid trial count")
    if spec.get("tasks") != ["tasks/*.yaml"]:
        raise ValueError("catalog contract requires tasks/*.yaml")
    common = grader_map(spec.get("graders", []))
    tasks = {}
    for task_path in sorted(path.parent.glob("tasks/*.yaml")):
        task = read_mapping(task_path)
        task_id = task.get("id")
        if not isinstance(task_id, str) or not task_id or task_id in tasks:
            raise ValueError("missing or duplicate task ID")
        if task.get("checkpoints"):
            raise ValueError("checkpoint evidence is not yet supported by the catalog contract")
        own = grader_map(task.get("graders", []))
        if common.keys() & own.keys():
            raise ValueError("duplicate task/eval grader identity")
        effective = {**common, **own}
        if not effective:
            raise ValueError("no declared grader")
        tasks[task_id] = effective
    if not tasks:
        raise ValueError("no declared tasks")
    return {"trials": trials, "tasks": tasks, "model": config.get("model")}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("spec", type=Path)
    args = parser.parse_args()
    print(json.dumps(declared_contract(args.spec)))


if __name__ == "__main__":
    main()
