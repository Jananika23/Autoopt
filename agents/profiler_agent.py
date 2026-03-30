"""Profiler Agent for AutoOpt - hardware info and file benchmarking."""

import os
import platform
import subprocess
import sys
import time

import psutil


def get_hardware_info() -> dict:
    """
    Return system hardware details.

    Returns:
        Dictionary with cpu_cores, ram_gb, and os.
    """
    ram_bytes = psutil.virtual_memory().total
    ram_gb = round(ram_bytes / (1024 ** 3), 2)
    return {
        "cpu_cores": os.cpu_count(),
        "ram_gb": ram_gb,
        "os": platform.system(),
    }


def benchmark_file(file_path: str) -> float | None:
    """
    Run a Python file and measure real execution time.

    Args:
        file_path: Path to the Python file to execute.

    Returns:
        Execution time in seconds, or None if execution fails or times out.
    """
    try:
        start = time.perf_counter()
        subprocess.run(
            [sys.executable, file_path],
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
            timeout=60,
            check=True,
        )
        end = time.perf_counter()
        return end - start
    except (subprocess.TimeoutExpired, subprocess.CalledProcessError, Exception):
        return None


if __name__ == "__main__":
    info = get_hardware_info()
    print("Hardware:", info)
