"""Validator Agent for AutoOpt - output correctness validation."""

import subprocess
import sys


def run_and_capture(file_path: str) -> str | None:
    """
    Runs a Python file and returns its stdout output as a string.
    If execution fails or times out, return None.
    """
    try:
        result = subprocess.run(
            [sys.executable, file_path],
            capture_output=True,
            text=True,
            timeout=10,
        )
        if result.returncode != 0:
            return None
        return result.stdout.strip()
    except Exception:
        return None


def validate(original_file: str, optimized_file: str) -> bool:
    """
    Compare outputs of original and optimized files.
    Return True if outputs match.
    Otherwise return False.
    """
    out1 = run_and_capture(original_file)
    out2 = run_and_capture(optimized_file)

    if out1 is None or out2 is None:
        return False

    return out1 == out2


if __name__ == "__main__":
    print("Validator Agent ready")
