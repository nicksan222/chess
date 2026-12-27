"""Execute board pytest checks and retain machine-readable coverage evidence."""

import json
import subprocess
import sys
import xml.etree.ElementTree as ET
from pathlib import Path

# Generous, for a slow or busy machine: every simulation has a short limit of its own.
LIMIT_SECONDS = 900


def run_suite(tests: Path, directory: Path) -> dict[str, object]:
    """Run collected pytest cases; failures, skips and empty suites cannot pass."""
    directory.mkdir(parents=True, exist_ok=True)
    junit, log = directory / "junit.xml", directory / "tests.log"
    returncode = _run_pytest(tests, junit, log)
    cases: dict[str, dict[str, str]] = {}
    if junit.exists():
        for case in ET.parse(junit).iter("testcase"):
            name = f"{case.get('classname', '')}.{case.get('name', '')}"
            failure = case.find("failure")
            error = case.find("error")
            skip = case.find("skipped")
            problem = failure if failure is not None else error
            if problem is not None:
                cases[name] = {"status": "failed", "reason": problem.get("message", "")}
            elif skip is not None:
                cases[name] = {"status": "blocked", "reason": skip.get("message", "")}
            else:
                cases[name] = {"status": "passed"}
    passed = sum(case["status"] == "passed" for case in cases.values())
    summary: dict[str, object] = {
        "planned": len(cases),
        "passed": passed,
        "blocked": sum(case["status"] == "blocked" for case in cases.values()),
        "failed": sum(case["status"] == "failed" for case in cases.values()),
        "complete": returncode == 0 and bool(cases) and passed == len(cases),
        "cases": cases,
    }
    (directory / "results.json").write_text(json.dumps(summary, indent=2) + "\n")
    if returncode:
        raise ValueError(f"electrical tests failed:\n{log.read_text()}")
    return summary


def _run_pytest(tests: Path, junit: Path, log: Path) -> int:
    """Write each result to the log as it comes, so that a stopped run names its test."""
    command = (
        *(sys.executable, "-u", "-m", "pytest", str(tests), "-v", "-rA"),
        *("-o", "python_files=*_test.py test_*.py", f"--junitxml={junit}"),
    )
    with log.open("w") as output:
        try:
            result = subprocess.run(
                command,
                stdout=output,
                stderr=subprocess.STDOUT,
                check=False,
                timeout=LIMIT_SECONDS,
            )
        except subprocess.TimeoutExpired as error:
            # The caller may delete the log with everything else that failed.
            last_lines = "\n".join(log.read_text().splitlines()[-5:])
            raise TimeoutError(
                f"electrical tests took longer than {LIMIT_SECONDS} s; "
                f"{log} ends with:\n{last_lines}"
            ) from error
    return result.returncode
