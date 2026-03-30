"""Architect Agent for AutoOpt - strategy selection based on workload and hardware."""


def choose_strategies(exec_time: float | None, hardware_info: dict) -> list[str]:
    """
    Decide which optimization strategies to try based on execution time and hardware.

    Args:
        exec_time: Measured execution time in seconds, or None.
        hardware_info: Dictionary from profiler_agent (cpu_cores, ram_gb, os).

    Returns:
        List of strategies in priority order.
    """
    if exec_time is None:
        return ["skip"]

    if exec_time < 0.5:
        return ["skip"]

    strategies = []

    if exec_time >= 0.5:
        strategies.append("vector")

    if exec_time >= 1.0:
        strategies.append("numba")

    cpu_cores = hardware_info.get("cpu_cores") or 0
    if cpu_cores >= 6:
        strategies.append("parallel")

    strategies.append("gpu")

    return strategies


if __name__ == "__main__":
    hardware = {"cpu_cores": 8, "ram_gb": 16, "os": "Darwin"}
    print(choose_strategies(2.5, hardware))
