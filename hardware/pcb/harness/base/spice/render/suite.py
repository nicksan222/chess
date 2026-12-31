"""Execute board pytest checks and retain machine-readable coverage evidence.

The simulations take long, so every test file has a pytest process of its own, and as many run at
once as there are processors. What they write is joined into one log and one report.
"""

import json
import os
import subprocess
import sys
import xml.etree.ElementTree as ET
from collections.abc import Iterable, Sequence
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass
from pathlib import Path
from tempfile import TemporaryDirectory
from time import monotonic

# Generous, for a slow or busy machine: every simulation has a short limit of its own.
LIMIT_SECONDS = 1800
TEST_FILES = ("*_test.py", "test_*.py")


@dataclass(frozen=True)
class _FileRun:
    """One test file, and where its pytest process writes."""

    tests: Path
    log: Path
    junit: Path

    def passed(self, end: float) -> bool:
        """Write each result to the log as it comes, so that a stopped run names its test.

        A file without tests does not pass: pytest says so with an exit code.
        """
        command = (
            *(sys.executable, "-u", "-m", "pytest", str(self.tests), "-v", "-rA"),
            *("-p", "no:cacheprovider", f"--junitxml={self.junit}"),
            *("-o", f"python_files={' '.join(TEST_FILES)}"),
        )
        with self.log.open("w") as output:
            result = subprocess.run(
                command,
                stdout=output,
                stderr=subprocess.STDOUT,
                check=False,
                timeout=max(0.0, end - monotonic()),
            )
        return result.returncode == 0


def run_suite(tests: Path, directory: Path) -> dict[str, object]:
    """Run collected pytest cases; failures, skips and empty suites cannot pass."""
    files = sorted({file for pattern in TEST_FILES for file in tests.rglob(pattern)})
    if not files:
        raise ValueError(f"no test files in {tests}")
    directory.mkdir(parents=True, exist_ok=True)
    log = directory / "tests.log"
    with TemporaryDirectory(prefix="board-tests-") as scratch:
        runs = [
            _FileRun(
                file, Path(scratch, f"{number}.log"), Path(scratch, f"{number}.xml")
            )
            for number, file in enumerate(files)
        ]
        try:
            all_passed = _run_together(runs)
        finally:
            log.write_text("".join(_logs(runs)))
        report = _joined_reports(runs)
    ET.ElementTree(report).write(directory / "junit.xml", "utf-8", xml_declaration=True)
    cases = _cases(report)
    passed = sum(case["status"] == "passed" for case in cases.values())
    summary: dict[str, object] = {
        "planned": len(cases),
        "passed": passed,
        "blocked": sum(case["status"] == "blocked" for case in cases.values()),
        "failed": sum(case["status"] == "failed" for case in cases.values()),
        "complete": all_passed and bool(cases) and passed == len(cases),
        "cases": cases,
    }
    (directory / "results.json").write_text(json.dumps(summary, indent=2) + "\n")
    if not all_passed:
        raise ValueError(f"electrical tests failed:\n{log.read_text()}")
    return summary


def _run_together(runs: Sequence[_FileRun]) -> bool:
    end = monotonic() + LIMIT_SECONDS
    with ThreadPoolExecutor(os.cpu_count()) as pool:
        waiting = [pool.submit(run.passed, end) for run in runs]
        try:
            return all(run.result() for run in waiting)
        except subprocess.TimeoutExpired as error:
            pool.shutdown(cancel_futures=True)
            last_lines = [log.rstrip().rpartition("\n")[2] for log in _logs(runs)]
            stopped = [line for line in last_lines if line and not line.startswith("=")]
            raise TimeoutError(
                f"electrical tests took longer than {LIMIT_SECONDS} s; stopped in:\n"
                + "\n".join(stopped)
            ) from error


def _logs(runs: Iterable[_FileRun]) -> list[str]:
    """What every process wrote that has begun."""
    return [run.log.read_text() for run in runs if run.log.exists()]


def _joined_reports(runs: Iterable[_FileRun]) -> ET.Element:
    joined = ET.Element("testsuites")
    for run in runs:
        if run.junit.exists():
            joined.extend(ET.parse(run.junit).getroot())
    return joined


def _cases(report: ET.Element) -> dict[str, dict[str, str]]:
    cases: dict[str, dict[str, str]] = {}
    for case in report.iter("testcase"):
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
    return cases
