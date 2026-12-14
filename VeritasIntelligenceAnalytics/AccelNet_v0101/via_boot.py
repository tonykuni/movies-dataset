"""Constant-time, process-local bootstrap for CPU budgets."""

import os
from functools import lru_cache

THREADS = (
    "OMP_NUM_THREADS",
    "MKL_NUM_THREADS",
    "OPENBLAS_NUM_THREADS",
    "POLARS_MAX_THREADS",
)


@lru_cache(maxsize=1)
def activate() -> dict:
    """Apply the small-job budget before importing compute or transport dependencies."""
    budget = min(4, max(1, (os.cpu_count() or 2) // 2))
    for key in THREADS:
        try:
            prior = int(os.environ.get(key, budget))
        except ValueError:
            prior = budget
        os.environ[key] = str(min(budget, max(1, prior)))
    return {k: int(os.environ[k]) for k in THREADS}
