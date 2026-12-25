"""A problem is something the researcher should know about a file. It is reported and stored, never repaired silently."""
from dataclasses import dataclass


@dataclass(frozen=True)
class Problem:
    code: str
    message: str
    severity: str = "warning"          # info, warning, error
    start: int | None = None           # code points in the main layer, end excluded
    end: int | None = None
    page: str | None = None
    count: int = 1
