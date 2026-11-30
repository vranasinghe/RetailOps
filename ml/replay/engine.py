"""Replay clock. Sales after the clock are not returned."""

from __future__ import annotations

from dataclasses import dataclass

import pandas as pd


class FutureSalesBlocked(RuntimeError):
    """The query asked for a sale dated after the replay clock."""


@dataclass
class ReplayState:
    clock: str
    step: str
    speed: float
    paused: bool
    scenario: str
    synthetic: bool
    overlay_id: str
    shock: str


class ReplayEngine:
    """Release a copy of history up to a simulated clock.

    `speed` of 0 advances with no sleep so tests stay deterministic. The same
    start, step, and scenario produce the same clock after the same number of advances.
    """

    def __init__(
        self,
        history: pd.DataFrame,
        *,
        start: str,
        step: str = "daily",
        speed: float = 0.0,
        scenario: str = "stable",
        overlay_id: str = "synthetic:stable",
        shock: str = "none",
    ) -> None:
        if step not in {"daily", "weekly"}:
            raise ValueError("replay step must be daily or weekly")
        self._frame = history.copy()
        self._clock = pd.Timestamp(start)
        self.step = step
        self.speed = speed
        self.paused = False
        self.scenario = scenario
        self.synthetic = True
        self.overlay_id = overlay_id
        self.shock = shock
        self._frame["synthetic_scenario"] = scenario
        self._frame["synthetic_overlay"] = overlay_id

    def state(self) -> ReplayState:
        return ReplayState(
            clock=self._clock.date().isoformat(),
            step=self.step,
            speed=self.speed,
            paused=self.paused,
            scenario=self.scenario,
            synthetic=True,
            overlay_id=self.overlay_id,
            shock=self.shock,
        )

    def pause(self) -> None:
        self.paused = True

    def resume(self) -> None:
        self.paused = False

    def advance(self) -> str:
        """Move the clock by one day or one week. A paused clock stays put."""
        if not self.paused:
            days = 7 if self.step == "weekly" else 1
            self._clock = self._clock + pd.Timedelta(days=days)
        return str(self._clock.date().isoformat())

    def visible(self) -> pd.DataFrame:
        """Rows on or before the clock. Later sales are excluded."""
        dates = pd.to_datetime(self._frame["date"])
        return self._frame.loc[dates <= self._clock].copy()

    def sale_on(self, day: str) -> pd.DataFrame:
        """Read one day. A day after the clock raises and returns nothing."""
        asked = pd.Timestamp(day)
        if asked > self._clock:
            clock = self._clock.date().isoformat()
            asked_day = asked.date().isoformat()
            raise FutureSalesBlocked(f"sale date {asked_day} is after replay clock {clock}")
        dates = pd.to_datetime(self._frame["date"])
        return self._frame.loc[dates == asked].copy()
