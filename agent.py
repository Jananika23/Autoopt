"""Agent module for automatically selecting the fastest code version."""

import cProfile
import hashlib
import io
import os
import pstats
import shutil
import subprocess
import sys
from typing import Dict, List, TypedDict

from langgraph.graph import END, StateGraph

from agents.creator_agent import create_code_from_prompt
from agents.economist_agent import estimate_savings, generate_roi_report
from agents.gemini_healer import heal_code
from agents.profiler_agent import benchmark_file, get_hardware_info
from agents.validator_agent import validate
from amd_acceleration import detect_rocm
from amd_cpu_mode import detect_amd_cpu
from ast_optimizer import optimize_with_ast
from decision import decide_strategy
from executor import run_file, run_in_sandbox
from optimizer_gpu import create_gpu_version
from optimizer_numba import create_numba_version
from optimizer_parallel import create_parallel_version
from optimizer_vector import create_vector_version
from profiler import profile_file

INPUT_FILE = "../test_codes/main_test.py"


class AgentState(TypedDict, total=False):
    original_code: str
    optimized_code: str
    iterations: int
    error_log: List[str]
    hardware_profile: Dict
    is_valid: bool
    is_faster: bool
    strategy: str
    input_path: str
    output_path: str
    baseline_time: float
    optimized_time: float
    user_prompt: str
    diagnostic_context: Dict


def get_output(file_path: str) -> str | None:
    """
    Run a Python file and return its stdout output.
    """
    try:
        result = subprocess.run(
            [sys.executable, file_path],
            capture_output=True,
            text=True,
            check=True,
        )
        return result.stdout.strip()
    except Exception:
        return None


def get_file_hash(path):
    with open(path, "rb") as f:
        return hashlib.md5(f.read()).hexdigest()


def analyze_bottleneck(file_path: str) -> None:
    """
    Run cProfile and show bottlenecks without printing user program output.
    """
    try:
        print("\nTop Bottlenecks (cProfile):\n")
        subprocess.run(
            [
                sys.executable,
                "-m",
                "cProfile",
                "-s",
                "cumtime",
                file_path,
            ],
            stdout=subprocess.DEVNULL,
            stderr=subprocess.STDOUT,
            check=True,
        )
    except Exception as e:
        print(f"Bottleneck analysis failed: {e}")


# -----------------------------------------------------------------------------
# LangGraph Node Definitions
# -----------------------------------------------------------------------------


def creator_node(state: AgentState) -> AgentState:
    """Run Creator Agent: generate code from prompt if input is not a valid file path."""
    print("Running Creator Agent...")
    try:
        input_path = state.get("input_path", "")
        user_prompt = state.get("user_prompt", "")

        if input_path and os.path.exists(input_path):
            print("  Valid file path detected – skipping generation")
            return state

        if not user_prompt:
            state["error_log"] = state.get("error_log", []) + [
                "No valid file path or user prompt"
            ]
            return state

        hardware_profile = get_hardware_info()
        hardware_profile.setdefault("gpu", "CPU")
        state["hardware_profile"] = hardware_profile

        base_dir = os.path.dirname(os.path.abspath(__file__))
        temp_dir = os.path.abspath(os.path.join(base_dir, "..", "temp"))
        os.makedirs(temp_dir, exist_ok=True)
        temp_path, generated_code = create_code_from_prompt(
            user_prompt, hardware_profile, output_dir=temp_dir
        )
        if not temp_path or not generated_code:
            state["error_log"] = state.get("error_log", []) + [
                "Creator failed to generate code"
            ]
            return state

        state["input_path"] = os.path.abspath(temp_path)
        state["original_code"] = generated_code
        print("  Generated code from prompt and saved to temp file")
    except Exception as e:
        state["error_log"] = state.get("error_log", []) + [str(e)]
        print(f"  Creator error: {e}")
    return state


def profile_node(state: AgentState) -> AgentState:
    """Run Profiler Agent: detect hardware, benchmark baseline, load original code."""
    print("Running Profiler Agent...")
    try:
        hardware_profile = get_hardware_info()
        hardware_profile.setdefault("gpu", "CPU")
        state["hardware_profile"] = hardware_profile

        input_path = state["input_path"]
        with open(input_path, encoding="utf-8") as f:
            state["original_code"] = f.read()

        baseline_time = benchmark_file(input_path)
        if baseline_time is None:
            baseline_time = 0.0
        state["baseline_time"] = baseline_time

        print(f"  Hardware: {hardware_profile}")
        print(f"  Baseline time: {baseline_time:.4f}s")
    except Exception as e:
        state["error_log"] = state.get("error_log", []) + [str(e)]
        state["baseline_time"] = 0.0
        print(f"  Profiler error: {e}")
    return state


def architect_node(state: AgentState) -> AgentState:
    """Run Architect Agent: select optimization strategy via decision.py."""
    print("Running Architect Agent...")
    try:
        input_path = state["input_path"]
        hardware_profile = state.get("hardware_profile", {})

        profile_path = None
        try:
            profile_path = profile_file(input_path)
        except Exception:
            pass

        if not profile_path:
            profile_path = os.path.join(os.path.dirname(input_path), "_dummy_profile.txt")
            try:
                with open(profile_path, "w") as f:
                    f.write("")
            except Exception:
                pass

        strategy_dict = decide_strategy(profile_path, hardware_profile)

        strategy_order = ["vector", "numba", "parallel", "gpu"]
        selected = ""
        for s in strategy_order:
            if strategy_dict.get(s, False):
                selected = s
                break
        if not selected:
            selected = "vector"

        state["strategy"] = selected
        print(f"  Selected strategy: {selected}")
    except Exception as e:
        state["error_log"] = state.get("error_log", []) + [str(e)]
        state["strategy"] = "vector"
        print(f"  Architect error: {e}")
    return state


def optimize_node(state: AgentState) -> AgentState:
    """Run Optimizer Agent: apply strategy or write healed code to file."""
    print("Running Optimizer Agent...")
    try:
        input_path = state["input_path"]
        strategy = state.get("strategy", "vector")
        test_dir = os.path.dirname(input_path)
        base_name = os.path.splitext(os.path.basename(input_path))[0]
        output_path = os.path.join(test_dir, f"{base_name}_{strategy}.py")
        state["output_path"] = output_path

        if state.get("iterations", 0) > 0 and state.get("optimized_code"):
            with open(output_path, "w", encoding="utf-8") as f:
                f.write(state["optimized_code"])
            print(f"  Wrote healed code to {output_path}")
        else:
            if strategy == "vector":
                create_vector_version(input_path, output_path)
            elif strategy == "parallel":
                create_parallel_version(input_path, output_path)
            elif strategy == "numba":
                create_numba_version(input_path, output_path)
            elif strategy == "gpu":
                create_gpu_version(input_path, output_path)
            else:
                create_vector_version(input_path, output_path)

            with open(output_path, encoding="utf-8") as f:
                state["optimized_code"] = f.read()
            print(f"  Created {strategy} version")
    except Exception as e:
        state["error_log"] = state.get("error_log", []) + [str(e)]
        print(f"  Optimizer error: {e}")
    return state


def validate_node(state: AgentState) -> AgentState:
    """Run Validator Agent: execute in sandbox only, check correctness and speed."""
    print("Running Validator Agent...")
    try:
        input_path = state["input_path"]
        output_path = state.get("output_path", "")
        baseline_time = state.get("baseline_time", 0.0)

        if not output_path or not os.path.exists(output_path):
            state["is_valid"] = False
            state["is_faster"] = False
            state["error_log"] = state.get("error_log", []) + ["Output file not found"]
            return state

        diag_opt = run_in_sandbox(output_path)
        sandbox_available = diag_opt.get("success", False)

        if not sandbox_available:
            err = diag_opt.get("error", "Unknown error")
            if "Image not found" in err or "Docker SDK" in err:
                print("  Sandbox unavailable, falling back to local execution")
                result = run_file(output_path)
                sandbox_available = result.get("success", False)
                if sandbox_available:
                    diag_opt = {
                        "success": True,
                        "stdout": "",
                        "stderr": "",
                        "duration": result.get("execution_time", 0),
                        "execution_time": result.get("execution_time"),
                    }
                else:
                    state["error_log"] = state.get("error_log", []) + [result.get("error", err)]
                    state["is_valid"] = False
                    state["is_faster"] = False
                    state["optimized_time"] = baseline_time
                    state["diagnostic_context"] = {"error": result.get("error", "")}
                    return state

        if not diag_opt.get("success", False):
            err = diag_opt.get("error", "Unknown error")
            state["error_log"] = state.get("error_log", []) + [err]
            state["is_valid"] = False
            state["is_faster"] = False
            state["optimized_time"] = baseline_time
            state["diagnostic_context"] = diag_opt
            print(f"  Execution failed: {err[:200]}...")
            return state

        optimized_time = diag_opt.get("duration", diag_opt.get("execution_time")) or baseline_time
        state["optimized_time"] = optimized_time
        state["diagnostic_context"] = diag_opt

        if diag_opt.get("stdout"):
            actual_stdout = diag_opt.get("stdout", "").strip()
            diag_orig = run_in_sandbox(input_path)
            expected_stdout = diag_orig.get("stdout", "").strip() if diag_orig.get("success") else ""
            correct = expected_stdout == actual_stdout if expected_stdout else validate(input_path, output_path)
        else:
            correct = validate(input_path, output_path)
        state["is_valid"] = correct

        if correct:
            state["is_faster"] = optimized_time < baseline_time and baseline_time > 0
            print(f"  Optimized time: {optimized_time:.4f}s, faster: {state['is_faster']}")
        else:
            state["is_faster"] = False
            state["error_log"] = state.get("error_log", []) + ["Output mismatch"]
            print("  Output validation failed")
    except Exception as e:
        state["is_valid"] = False
        state["is_faster"] = False
        state["error_log"] = state.get("error_log", []) + [str(e)]
        print(f"  Validator error: {e}")
    return state


def economist_node(state: AgentState) -> AgentState:
    """Run Economist Agent: generate ROI report after successful optimization."""
    print("Running Economist Agent...")
    try:
        baseline_t = state.get("baseline_time", 0.0)
        optimized_t = state.get("optimized_time", 0.0)
        savings = estimate_savings(baseline_t, optimized_t)
        print(f"  Estimated monthly savings: ${savings:.2f}")

        roi_report = generate_roi_report("g5.xlarge", baseline_t, optimized_t)
        if roi_report:
            print("\n=== ROI Report ===\n")
            print(roi_report)
    except Exception as e:
        print(f"  Economist error: {e}")
    return state


def healing_node(state: AgentState) -> AgentState:
    """Run Healing Agent: use Gemini 2.5 Pro to fix failed optimized code."""
    print("Running Healing Agent...")
    state["iterations"] = state.get("iterations", 0) + 1
    print(f"  Healing attempt {state['iterations']}/3")

    try:
        diag = state.get("diagnostic_context", {})
        heal_state = {
            "original_code": state.get("original_code", ""),
            "optimized_code": state.get("optimized_code", ""),
            "current_code": state.get("optimized_code", ""),
            "strategy": state.get("strategy", ""),
            "hardware": str(state.get("hardware_profile", {})),
            "gpu_info": str(state.get("hardware_profile", {}).get("gpu", "")),
            "traceback": "\n".join(state.get("error_log", [])[-5:]),
            "last_error": "\n".join(state.get("error_log", [])[-3:]),
            "ram_usage": diag.get("ram_usage", 0.0),
            "library_versions": diag.get("library_versions", {}),
        }

        healed_code = heal_code(heal_state)

        if healed_code:
            state["optimized_code"] = healed_code
            state["error_log"] = []
            print("  Code healed successfully")
        else:
            state["error_log"] = state.get("error_log", []) + ["Healing returned no code"]
            print("  Healing returned no code")
    except Exception as e:
        state["error_log"] = state.get("error_log", []) + [str(e)]
        print(f"  Healing error: {e}")
    return state


def validation_router(state: AgentState):
    """Route after validation: economist on success, else heal (max 3 attempts)."""
    if state.get("is_valid") and state.get("is_faster"):
        return "economist"

    if state.get("iterations", 0) >= 3:
        print("Max healing attempts reached.")
        return END

    if not state.get("is_valid"):
        return "heal"

    return END


# -----------------------------------------------------------------------------
# LangGraph Setup and Execution
# -----------------------------------------------------------------------------


def run_langgraph_agent(input_file: str) -> None:
    """Run the LangGraph-based autonomous self-healing optimization pipeline."""
    base_dir = os.path.dirname(os.path.abspath(__file__))
    resolved = os.path.normpath(os.path.join(base_dir, input_file))
    input_path = os.path.abspath(resolved)
    is_valid_file = os.path.isfile(input_path)
    user_prompt = "" if is_valid_file else input_file

    print(f"Running: {input_path if is_valid_file else 'prompt (code generation)'}")

    rocm_available, device = detect_rocm()
    print("\n=== AMD Acceleration Check ===")
    if rocm_available:
        print(f"ROCm Available on: {device}")
        print("Using AMD GPU Acceleration Mode")
    else:
        print("ROCm not available – running on CPU")
    print("===============================\n")

    is_amd, cpu_name = detect_amd_cpu()
    cores = os.cpu_count()
    print("\n=== CPU Detection ===")
    print(f"CPU: {cpu_name}")
    print(f"Cores: {cores}")
    if is_amd:
        print("AMD Performance Mode: Enabled")
    else:
        print("AMD Performance Mode: Standard")
    print("=====================\n")

    test_dir = os.path.dirname(input_path) if is_valid_file else os.path.join(base_dir, "test_codes")
    base_name = os.path.splitext(os.path.basename(input_path))[0] if is_valid_file else "generated"
    os.makedirs(test_dir, exist_ok=True)

    if is_valid_file:
        ast_path = os.path.join(test_dir, f"{base_name}_ast.py")
        changed, numpy_used = optimize_with_ast(input_path, ast_path)
        if changed:
            print("AST optimization applied")
            input_path = ast_path
        else:
            print("No AST transformations applied")
        if numpy_used:
            print("NumPy detected – consider vectorization")

        baseline_time = benchmark_file(input_path)
        if baseline_time is None or baseline_time < 0.5:
            print("Workload too small – optimization skipped")
            return
    else:
        baseline_time = 0.0

    initial_state: AgentState = {
        "original_code": "",
        "optimized_code": "",
        "iterations": 0,
        "error_log": [],
        "hardware_profile": {},
        "is_valid": False,
        "is_faster": False,
        "strategy": "",
        "input_path": input_path if is_valid_file else "",
        "output_path": "",
        "baseline_time": baseline_time,
        "optimized_time": 0.0,
        "user_prompt": user_prompt,
    }

    builder = StateGraph(AgentState)
    builder.add_node("creator", creator_node)
    builder.add_node("profile", profile_node)
    builder.add_node("architect", architect_node)
    builder.add_node("optimize", optimize_node)
    builder.add_node("validate", validate_node)
    builder.add_node("heal", healing_node)
    builder.add_node("economist", economist_node)

    builder.set_entry_point("creator")
    builder.add_edge("creator", "profile")
    builder.add_edge("profile", "architect")
    builder.add_edge("architect", "optimize")
    builder.add_edge("optimize", "validate")
    builder.add_conditional_edges("validate", validation_router)
    builder.add_edge("economist", END)
    builder.add_edge("heal", "optimize")

    graph = builder.compile()
    final_state = graph.invoke(initial_state)

    final_output = os.path.join(test_dir, base_name + "_optimized.py")

    if final_state.get("is_valid") and final_state.get("is_faster"):
        best_file = final_state.get("output_path", "")
        if best_file and os.path.exists(best_file):
            shutil.copy(best_file, final_output)
            print("\nOptimization complete")
            print(f"Final file: {final_output}")
        else:
            print("Optimization unsuccessful or not faster. Reverting to original.")
    else:
        print("Optimization unsuccessful or not faster. Reverting to original.")

    try:
        subprocess.run(["code", final_output], capture_output=True)
    except Exception:
        pass


def run_agent(input_file: str) -> None:
    """
    Main entry point. Runs the LangGraph-based optimization pipeline.
    Kept for backward compatibility.
    """
    run_langgraph_agent(input_file)


if __name__ == "__main__":
    if len(sys.argv) > 1:
        input_file = sys.argv[1]
    else:
        input_file = "../test_codes/main_test.py"

    run_agent(input_file)
    print("\nAutoOpt Enterprise Autonomous Platform Successfully Integrated.")
