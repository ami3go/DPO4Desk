#!/usr/bin/env python3
"""Run the Linux jobs of .github/workflows/ci.yml locally, offline, in throwaway venvs.

Jobs: quality, wheel, driver-extra (same steps as CI). The hosted Windows job cannot be
reproduced here. With ``--docker`` the jobs run inside a clean ubuntu:24.04 container that
installs the same Qt system libraries as CI, which catches missing-library failures.

Usage: python scripts/local_ci.py [--jobs quality,wheel,driver-extra] [--docker] [--keep]

Never opens VISA or touches an instrument. A local pass is not hardware evidence.
"""

from __future__ import annotations

import argparse
import os
import shutil
import subprocess
import sys
import tempfile
import venv
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
ALL_JOBS = ("quality", "wheel", "driver-extra")
QT_LIBS = "libegl1 libgl1 libxkbcommon0 libfontconfig1 libdbus-1-3 libglib2.0-0t64"
ENV = {**os.environ, "QT_QPA_PLATFORM": "offscreen"}
REQUIRED_WHEEL_FILES = (
    "dpo4desk/ui/assets/theme.qss",
    "dpo4desk/workflows/logger/producer.py",
    "dpo4desk/workflows/automation/triggered.py",
)


def _bin(env: Path, name: str) -> str:
    return str(env / ("Scripts" if sys.platform == "win32" else "bin") / name)


def _run(*cmd: str, cwd: Path = ROOT) -> None:
    print(f"$ {' '.join(cmd)}", flush=True)
    subprocess.run(cmd, cwd=cwd, env=ENV, check=True)


def _new_venv(path: Path) -> str:
    venv.EnvBuilder(with_pip=True).create(path)
    py = _bin(path, "python")
    _run(py, "-m", "pip", "install", "--quiet", "--upgrade", "pip")
    return py


def _smoke(py: str, cwd: Path = ROOT) -> None:
    _run(py, "-m", "dpo4desk.app", "--simulator", "--startup-check", cwd=cwd)


def job_quality(work: Path) -> None:
    py = _new_venv(work / "quality")
    _run(py, "-m", "pip", "install", "--quiet", "-e", ".[dev]")
    _run(_bin(work / "quality", "ruff"), "check", "dpo4desk", "tests")
    _run(_bin(work / "quality", "ruff"), "format", "--check", "dpo4desk", "tests")
    _run(py, "-m", "pip", "check")
    _run(py, "-m", "pytest", "-q")
    _smoke(py)


def job_wheel(work: Path) -> None:
    py = _new_venv(work / "build")
    _run(py, "-m", "pip", "install", "--quiet", "build")
    dist = work / "dist"
    _run(py, "-m", "build", "--wheel", "--outdir", str(dist))
    wheel = next(dist.glob("*.whl"))
    check = (
        "import sys; from zipfile import ZipFile; names=set(ZipFile(sys.argv[1]).namelist()); "
        f"missing=sorted(set({REQUIRED_WHEEL_FILES!r})-names); "
        "sys.exit(f'wheel is missing: {missing}') if missing else None; "
        "sys.exit('wheel lacks LICENSE') if not any("
        "n.endswith('.dist-info/licenses/LICENSE') for n in names) else None; "
        "print(len(names), 'files')"
    )
    _run(py, "-c", check, str(wheel))
    wpy = _new_venv(work / "wheel-venv")
    _run(wpy, "-m", "pip", "install", "--quiet", str(wheel))
    _run(wpy, "-m", "pip", "check")
    _smoke(wpy, cwd=work)  # outside the checkout so the source tree cannot shadow the wheel


def job_driver_extra(work: Path) -> None:
    py = _new_venv(work / "driver")
    _run(py, "-m", "pip", "install", "--quiet", "-e", ".[driver,dev]")
    _run(py, "-m", "pip", "check")
    _run(py, "-m", "pytest", "-q", "tests/test_driver_extra_compatibility.py")
    _run(py, "-m", "pytest", "-q")
    _smoke(py)


JOBS = {"quality": job_quality, "wheel": job_wheel, "driver-extra": job_driver_extra}


def _in_docker(jobs: str) -> int:
    if not shutil.which("docker"):
        print("docker not found")
        return 2
    inner = (
        "apt-get update -qq >/dev/null && "
        f"apt-get install -y -qq python3 python3-venv git {QT_LIBS} >/dev/null && "
        f"cp -r /src /w && cd /w && python3 scripts/local_ci.py --jobs {jobs}"
    )
    cmd = ["docker", "run", "--rm", "-v", f"{ROOT}:/src:ro", "ubuntu:24.04", "bash", "-c", inner]
    return subprocess.run(cmd, check=False).returncode


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--jobs", default=",".join(ALL_JOBS))
    parser.add_argument("--docker", action="store_true", help="run in a clean ubuntu:24.04")
    parser.add_argument("--keep", action="store_true", help="keep the temporary directory")
    args = parser.parse_args(argv)
    jobs = [j.strip() for j in args.jobs.split(",") if j.strip()]
    unknown = sorted(set(jobs) - set(JOBS))
    if unknown:
        parser.error(f"unknown jobs: {unknown}; choose from {ALL_JOBS}")
    if args.docker:
        return _in_docker(",".join(jobs))

    work = Path(tempfile.mkdtemp(prefix="dpo4desk-local-ci-"))
    results: dict[str, str] = {}
    try:
        for job in jobs:
            print(f"\n=== {job} ===", flush=True)
            try:
                JOBS[job](work)
                results[job] = "PASS"
            except subprocess.CalledProcessError as exc:
                results[job] = f"FAIL (exit {exc.returncode})"
                break
    finally:
        if args.keep:
            print(f"work directory kept: {work}")
        else:
            shutil.rmtree(work, ignore_errors=True)
    print("\nLocal CI summary (offline, no hardware):")
    for job in jobs:
        print(f"  {job}: {results.get(job, 'NOT RUN')}")
    return 0 if len(results) == len(jobs) and set(results.values()) == {"PASS"} else 1


if __name__ == "__main__":
    raise SystemExit(main())
