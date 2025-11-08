"""ICN 공항 기준 최저가 항공권 조회 패키지."""

from __future__ import annotations

from .cli import main as cli_main

try:
    from .gui import main as gui_main
except Exception:  # pragma: no cover - GUI 환경이 없는 경우 대비
    gui_main = None  # type: ignore[assignment]

__all__ = ["cli_main", "gui_main"]
