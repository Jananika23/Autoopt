"""Gemini-powered code healer for AutoOpt - uses Gemini 2.5 Pro."""

import re
from typing import Any, Dict

try:
    from google import genai
except ImportError:
    genai = None  # type: ignore

try:
    from utils.config import GEMINI_API_KEY
except ImportError:
    try:
        from backend.utils.config import GEMINI_API_KEY
    except ImportError:
        GEMINI_API_KEY = ""


def _strip_markdown_fences(text: str) -> str:
    """Remove markdown code fences from LLM output."""
    if not text:
        return ""
    match = re.search(r"```(?:python)?\s*\n(.*?)```", text, re.DOTALL)
    if match:
        return match.group(1).strip()
    return text.strip()


def heal_code(state: Dict[str, Any]) -> str | None:
    """
    Use Gemini 2.5 Pro to fix failed optimized code.

    Receives: optimized_code, full traceback, RAM usage, GPU info,
    library versions, selected strategy.

    Returns healed Python code string, or None on failure.
    """
    if not genai or not GEMINI_API_KEY:
        return None

    optimized_code = state.get("optimized_code", state.get("current_code", ""))
    traceback = state.get("traceback", state.get("last_error", ""))
    ram_usage = state.get("ram_usage", 0.0)
    gpu_info = state.get("gpu_info", state.get("hardware", ""))
    library_versions = state.get("library_versions", {})
    strategy = state.get("strategy", "")
    original_code = state.get("original_code", "")

    prompt = f"""
You are a senior Python performance engineer.

Original Code:
{original_code}

Failed Optimized Code:
{optimized_code}

Strategy Used: {strategy}

Full Traceback:
{traceback}

RAM Usage: {ram_usage}
GPU Info: {gpu_info}
Library Versions: {library_versions}

Identify whether the failure is:
- logic bug
- typing error
- parallelization issue
- out-of-memory
- GPU mismatch

Fix the issue while preserving the optimization strategy.

Return ONLY corrected Python code. No markdown. No explanations.
"""

    try:
        client = genai.Client(api_key=GEMINI_API_KEY)
        response = client.models.generate_content(
            model="gemini-2.5-pro",
            contents=prompt,
        )
        raw = ""
        if hasattr(response, "text"):
            raw = response.text or ""
        elif hasattr(response, "candidates") and response.candidates:
            parts = response.candidates[0].content.parts
            if parts:
                raw = getattr(parts[0], "text", str(parts[0])) or ""
        return _strip_markdown_fences(raw) if raw else None
    except Exception:
        return None
