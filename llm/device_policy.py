"""Portable device selection for optional FinAI embedding workloads."""
from __future__ import annotations

import os


def _cuda_available() -> bool:
    try:
        import torch
    except (ImportError, OSError):
        return False
    try:
        return bool(torch.cuda.is_available())
    except Exception:
        return False


def resolve_embedding_device(
    preference: str | None = None,
    *,
    cuda_available: bool | None = None,
) -> str:
    """Resolve auto/cpu/cuda; injectable CUDA state keeps tests dependency-free.

    FINAI_EMBEDDING_DEVICE accepts auto (default), cpu, or cuda. Explicit cuda
    is rejected when CUDA is not available instead of failing later during model
    execution.
    """
    requested = (
        preference
        if preference is not None
        else os.getenv("FINAI_EMBEDDING_DEVICE", "auto")
    )
    requested = str(requested).strip().lower()

    if requested in {"", "auto"}:
        available = _cuda_available() if cuda_available is None else bool(cuda_available)
        return "cuda" if available else "cpu"

    if requested == "cpu":
        return "cpu"

    if requested == "cuda":
        available = _cuda_available() if cuda_available is None else bool(cuda_available)
        if not available:
            raise RuntimeError(
                "FINAI_EMBEDDING_DEVICE=cuda was requested, but CUDA is unavailable."
            )
        return "cuda"

    raise ValueError("FINAI_EMBEDDING_DEVICE must be auto, cpu, or cuda.")
