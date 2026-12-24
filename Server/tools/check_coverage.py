"""Fail when the tests cover less than the target share of the server's lines, branches or functions (ToDo item 9).

    .venv/bin/python -m pytest -q -n auto --cov --cov-report=json:/tmp/cov.json && .venv/bin/python tools/check_coverage.py /tmp/cov.json

Functions come from coverage.py's per-function report; one counts as covered when any of its lines ran. Interface stubs
(only `raise NotImplementedError`) have nothing to run and are left out.
"""
import json
import sys

TARGET = 90.0


def figures(report: dict) -> dict[str, float]:
    t = report["totals"]
    ran = [f["summary"]["covered_lines"] > 0 for v in report["files"].values() for name, f in v["functions"].items()
           if name and f["summary"]["num_statements"]]
    return {"lines": 100 * t["covered_lines"] / t["num_statements"], "branches": 100 * t["covered_branches"] / t["num_branches"],
            "functions": 100 * sum(ran) / len(ran)}


if __name__ == "__main__":
    with open(sys.argv[1]) as f:
        got = figures(json.load(f))
    print("Server coverage: " + ", ".join(f"{k} {v:.1f}%" for k, v in got.items()) + f" (each must be over {TARGET:g}%)")
    sys.exit(any(v <= TARGET for v in got.values()))
