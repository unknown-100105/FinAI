"""FinAI's repository-owned intelligence package.

An explicit package initializer prevents an unrelated installed distribution
with the same top-level name from shadowing this repository's namespace
package in clean CI and user environments.
"""
from .model_selection import PROFILES, TASKS, select_engine
from .amio import AMIO

__all__ = ["AMIO", "PROFILES", "TASKS", "select_engine"]
