"""Cloud Economist Agent for AutoOpt - ROI reporting via Gemini 2.5 Pro with Search Grounding."""

from typing import Optional

try:
    from google import genai
    from google.genai import types
except ImportError:
    genai = None  # type: ignore
    types = None  # type: ignore

try:
    from utils.config import GEMINI_API_KEY
except ImportError:
    try:
        from backend.utils.config import GEMINI_API_KEY
    except ImportError:
        GEMINI_API_KEY = ""


def estimate_savings(
    original_time: Optional[float],
    optimized_time: Optional[float],
) -> float:
    """
    Estimate monthly cloud savings.

    Assumptions:
    AWS instance cost = $0.17 per hour (c6i.xlarge)
    Workload runs 10,000 times per month

    Returns:
        Estimated monthly savings in USD
    """
    if original_time is None or optimized_time is None:
        return 0.0

    if optimized_time >= original_time:
        return 0.0

    time_saved_per_run = original_time - optimized_time
    hourly_cost = 0.17
    monthly_runs = 10000
    savings = time_saved_per_run * monthly_runs * (hourly_cost / 3600)
    return round(savings, 2)


def generate_roi_report(
    instance_type: str,
    baseline_time: float,
    optimized_time: float,
) -> str:
    """
    Generate enterprise ROI report using Gemini 2.5 Pro with Search Grounding.

    Fetches AWS 2026 pricing, computes speedup and savings.

    Returns:
        Structured markdown report. Empty string on failure.
    """
    if not genai or not GEMINI_API_KEY:
        return ""

    prompt = f"""
Fetch live AWS 2026 pricing for instance type {instance_type}.

Baseline execution time: {baseline_time}
Optimized execution time: {optimized_time}

Calculate:
- Percent speedup
- Monthly projected savings (USD)

Produce structured Markdown:

## Monthly Savings Report
Instance: {instance_type}
Speedup: [X]%
Projected Monthly Savings: $[amount]
Executive Summary: [2-3 sentences]
"""

    try:
        client = genai.Client(api_key=GEMINI_API_KEY)

        config = None
        if types and hasattr(types, "Tool") and hasattr(types, "GoogleSearch"):
            try:
                grounding_tool = types.Tool(google_search=types.GoogleSearch())
                config = types.GenerateContentConfig(tools=[grounding_tool])
            except Exception:
                pass

        response = client.models.generate_content(
            model="gemini-2.5-pro",
            contents=prompt,
            config=config,
        )

        raw = ""
        if hasattr(response, "text"):
            raw = response.text or ""
        elif hasattr(response, "candidates") and response.candidates:
            parts = response.candidates[0].content.parts
            if parts:
                raw = getattr(parts[0], "text", str(parts[0])) or ""
        return raw
    except Exception:
        try:
            client = genai.Client(api_key=GEMINI_API_KEY)
            response = client.models.generate_content(
                model="gemini-2.5-pro",
                contents=prompt,
            )
            if hasattr(response, "text"):
                return response.text or ""
        except Exception:
            pass
        return ""


if __name__ == "__main__":
    print(estimate_savings(10, 3))
