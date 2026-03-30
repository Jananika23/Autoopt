"""AMD ROCm acceleration detection module."""

try:
    import torch
except ImportError:
    torch = None


def detect_rocm() -> tuple[bool, str | None]:
    """
    Detect if AMD ROCm is available via torch (HIP/ROCm support).

    Returns:
        (True, device_name) if AMD GPU detected, else (False, None).
    """
    if torch is None:
        return False, None

    if hasattr(torch.version, "hip") and torch.version.hip:
        return True, "ROCm"

    return False, None
