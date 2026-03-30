"""Creator Agent for AutoOpt - hardware-aware code generation via Gemini 2.5 Flash."""

import re
import tempfile
import time
from pathlib import Path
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

_client: Any = None


def _get_client() -> Any:
    """Lazy-init genai client."""
    global _client
    if _client is None and genai and GEMINI_API_KEY:
        _client = genai.Client(api_key=GEMINI_API_KEY)
    return _client


def _strip_markdown_fences(text: str) -> str:
    """Remove markdown code fences from LLM output."""
    if not text:
        return ""
    match = re.search(r"```(?:python)?\s*\n(.*?)```", text, re.DOTALL)
    if match:
        return match.group(1).strip()
    return text.strip()


def generate_optimized_code(
    user_prompt: str,
    hardware_profile: Dict[str, Any],
) -> str:
    """
    Generate hardware-aware optimized Python code.

    Returns:
        Generated Python code string. Empty string on failure.
    """
    client = _get_client()
    if not client:
        return ""

    system_prompt = f"""
You are a senior Python performance engineer.

Generate high-performance Python code strictly optimized for this hardware:

{hardware_profile}

MANDATORY RULES (you MUST follow):
- If CPU cores > 1: use multiprocessing or Numba parallel=True.
- If NVIDIA GPU detected: use torch.cuda.
- If Apple GPU (MPS): use torch.device("mps").
- Use NumPy vectorization instead of Python loops.
- Minimize memory overhead.
- Avoid unnecessary Python object allocations.
- Include if __name__ == "__main__" guard if required.
- Return ONLY valid Python code.
- No markdown formatting.
- No explanations.
- No triple backticks.
"""

    try:
        response = client.models.generate_content(
            model="gemini-2.5-flash",
            contents=system_prompt + "\n\nUser Request:\n" + user_prompt,
        )
        raw = ""
        if hasattr(response, "text"):
            raw = response.text or ""
        elif hasattr(response, "candidates") and response.candidates:
            parts = response.candidates[0].content.parts
            if parts:
                raw = getattr(parts[0], "text", str(parts[0])) or ""
        return _strip_markdown_fences(raw) if raw else ""
    except Exception:
        return ""


def create_code_from_prompt(
    user_prompt: str,
    hardware_profile: Dict[str, Any],
    output_dir: str | Path | None = None,
) -> tuple[str, str]:
    """
    Generate optimized code and save to temp/generated_<timestamp>.py.

    Returns:
        (file_path, generated_code). Empty path/code on failure.
    """
    code = generate_optimized_code(user_prompt, hardware_profile)
    if not code:
        return "", ""

    try:
        base = Path(output_dir) if output_dir else Path(tempfile.gettempdir()) / "autoopt"
        base.mkdir(parents=True, exist_ok=True)
        ts = int(time.time())
        path = base / f"generated_{ts}.py"
        path.write_text(code, encoding="utf-8")
        return str(path), code
    except Exception:
        return "", code
