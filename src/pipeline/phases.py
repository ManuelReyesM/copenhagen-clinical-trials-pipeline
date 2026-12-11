"""Phase handling. The API gives a list such as ["PHASE1", "PHASE2"] for combined trials.

DECISION (document it in the README): a combined trial counts at its HIGHEST phase.
"""
_ORDER = {"EARLY_PHASE1": 1, "PHASE1": 1, "PHASE2": 2, "PHASE3": 3, "PHASE4": 4}


def max_phase(phases: list[str] | None) -> int | None:
    """Highest numeric phase in the list; None for NA / empty (e.g. device or behavioural studies)."""
    values = [_ORDER[p] for p in (phases or []) if p in _ORDER]
    return max(values) if values else None
