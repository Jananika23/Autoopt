"""Executor module for running Python files and measuring execution time."""

import os
import subprocess
import sys
import time
from typing import Any, Dict

try:
    import docker
except ImportError:
    docker = None  # type: ignore


def run_in_sandbox(script_path: str) -> Dict[str, Any]:
    """
    Execute script in Docker container simulating AWS g5.xlarge.

    Returns DiagnosticContext:
        stdout, stderr, duration, ram_usage, library_versions, success, error
    """
    empty_diag: Dict[str, Any] = {
        "stdout": "",
        "stderr": "",
        "duration": 0.0,
        "ram_usage": 0.0,
        "library_versions": {},
        "success": False,
        "error": "",
        "execution_time": None,
    }

    if not docker:
        empty_diag["error"] = "Docker SDK not installed"
        return empty_diag

    script_path = os.path.abspath(script_path)
    script_dir = os.path.dirname(script_path)
    script_name = os.path.basename(script_path)

    try:
        client = docker.from_env()
        start_time = time.time()

        output = client.containers.run(
            image="autoopt-sandbox",
            command=["python", script_name],
            volumes={script_dir: {"bind": "/workspace", "mode": "ro"}},
            working_dir="/workspace",
            mem_limit="16g",
            nano_cpus=4_000_000_000,
            detach=False,
            remove=True,
        )

        duration = time.time() - start_time
        logs = output.decode() if isinstance(output, bytes) else str(output)

        return {
            "stdout": logs,
            "stderr": "",
            "duration": duration,
            "ram_usage": 0.0,
            "library_versions": {},
            "success": True,
            "error": "",
            "execution_time": duration,
        }
    except docker.errors.ImageNotFound:
        empty_diag["error"] = (
            "Image autoopt-sandbox not found. Build with: docker build -t autoopt-sandbox ."
        )
        return empty_diag
    except Exception as e:
        empty_diag["error"] = str(e)
        return empty_diag


def run_file(file_path: str, use_sandbox: bool | None = None) -> dict:
    """
    Run Python file and return structured result.

    Returns:
        Dict with success, error, execution_time.
        When use_sandbox=True, uses run_in_sandbox only (no local fallback).
    """
    if use_sandbox is None:
        use_sandbox = os.environ.get("AUTOOPT_USE_SANDBOX", "").strip() in (
            "1",
            "true",
            "yes",
        )

    if use_sandbox and docker:
        diag = run_in_sandbox(file_path)
        return {
            "success": diag.get("success", False),
            "error": diag.get("error", ""),
            "execution_time": diag.get("execution_time"),
            "stdout": diag.get("stdout", ""),
            "stderr": diag.get("stderr", ""),
            "diagnostic": diag,
        }

    try:
        start = time.time()
        result = subprocess.run(
            [sys.executable, file_path],
            stdout=subprocess.DEVNULL,
            stderr=subprocess.PIPE,
            text=True,
            timeout=60,
        )
        end = time.time()
        if result.returncode != 0:
            return {
                "success": False,
                "error": result.stderr or "",
                "execution_time": None,
            }
        return {
            "success": True,
            "error": "",
            "execution_time": end - start,
        }
    except subprocess.TimeoutExpired as e:
        return {
            "success": False,
            "error": str(e) or "Execution timed out",
            "execution_time": None,
        }
    except Exception as e:
        return {
            "success": False,
            "error": str(e),
            "execution_time": None,
        }


if __name__ == "__main__":
    result = run_file("../test_codes/test1.py")
    print(result)
