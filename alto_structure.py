"""Pure-Python mirror of the ALTO v3.1.4 finalized-swing calculations.

Input candles must be chronological (oldest first) and completed.
This module performs calculations only: no orders, trading, or messaging.
"""
from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, timezone
from typing import Iterable, Mapping, Sequence, Any


@dataclass(frozen=True)
class Candle:
    time: int
    open: float
    high: float
    low: float
    close: float


@dataclass(frozen=True)
class Swing:
    kind: str  # "HIGH" or "LOW"
    price: float
    time: int


@dataclass(frozen=True)
class StructureResult:
    swings: tuple[Swing, ...]
    state: str
    reason: str
    sequence: tuple[str, ...]


def _get(row: Any, key: str) -> Any:
    if isinstance(row, Mapping):
        return row[key]
    if hasattr(row, key):
        return getattr(row, key)
    return row[key]


def normalize_candles(rows: Iterable[Any]) -> list[Candle]:
    """Convert MT5 structured rows or mappings to ascending-time candles."""
    candles = [
        Candle(
            time=int(_get(row, "time")),
            open=float(_get(row, "open")),
            high=float(_get(row, "high")),
            low=float(_get(row, "low")),
            close=float(_get(row, "close")),
        )
        for row in rows
    ]
    candles.sort(key=lambda candle: candle.time)
    if any(a.time == b.time for a, b in zip(candles, candles[1:])):
        raise ValueError("Duplicate candle timestamps supplied to ALTO structure engine")
    return candles


def _is_high(candles: Sequence[Candle], i: int, left: int, right: int) -> bool:
    candidate = candles[i].high
    return (
        all(candidate > candles[i - k].high for k in range(1, left + 1))
        and all(candidate > candles[i + k].high for k in range(1, right + 1))
    )


def _is_low(candles: Sequence[Candle], i: int, left: int, right: int) -> bool:
    candidate = candles[i].low
    return (
        all(candidate < candles[i - k].low for k in range(1, left + 1))
        and all(candidate < candles[i + k].low for k in range(1, right + 1))
    )


def build_structure(
    rows: Iterable[Any],
    *,
    bars_left: int = 2,
    bars_right: int = 2,
    history_bars: int = 3000,
    digits: int = 5,
) -> StructureResult:
    """Mirror BuildStructure/FormatSequence in ALTO_MultiSymbol_Monitor_v3_1_4.mq5.

    The input contains completed candles only. The MQL5 source includes the
    currently forming candle in CopyRates, but its pivot loop excludes it from
    the two newer-candle comparisons. Therefore the same eligible completed
    pivots are obtained from completed candles alone.
    """
    if bars_left < 1 or bars_right < 1 or history_bars < 100:
        raise ValueError("Invalid ALTO input parameters")

    candles = normalize_candles(rows)[-max(0, history_bars - 1):]
    if len(candles) <= bars_left + bars_right + 10:
        return StructureResult((), "INSUFFICIENT", "history loading/insufficient", ())

    swings: list[Swing] = []
    have_candidate = False
    candidate_kind = ""
    candidate_price = 0.0
    candidate_time = 0

    # Oldest eligible candidate to newest, matching the MQL series-array walk.
    for i in range(bars_left, len(candles) - bars_right):
        high = _is_high(candles, i, bars_left, bars_right)
        low = _is_low(candles, i, bars_left, bars_right)
        if high and low:
            continue
        if not high and not low:
            continue

        new_kind = "HIGH" if high else "LOW"
        new_price = candles[i].high if high else candles[i].low
        new_time = candles[i].time

        if not have_candidate:
            have_candidate = True
            candidate_kind = new_kind
            candidate_price = new_price
            candidate_time = new_time
            continue

        if new_kind == candidate_kind:
            more_extreme = (
                (new_kind == "HIGH" and new_price > candidate_price)
                or (new_kind == "LOW" and new_price < candidate_price)
            )
            if more_extreme:
                candidate_price = new_price
                candidate_time = new_time
        else:
            swings.append(Swing(candidate_kind, candidate_price, candidate_time))
            if len(swings) > 6:
                swings.pop(0)
            candidate_kind = new_kind
            candidate_price = new_price
            candidate_time = new_time

    if len(swings) < 4:
        return StructureResult(
            tuple(swings), "INSUFFICIENT",
            f"waiting for 4 finalized swings ({len(swings)}/4)", ()
        )

    recent = swings[-4:]
    highs = [s.price for s in recent if s.kind == "HIGH"]
    lows = [s.price for s in recent if s.kind == "LOW"]
    if len(highs) < 2 or len(lows) < 2:
        return StructureResult(
            tuple(swings), "INSUFFICIENT",
            "four swings do not contain two highs and two lows", ()
        )

    if highs[-1] > highs[-2] and lows[-1] > lows[-2]:
        state = "BULLISH"
    elif highs[-1] < highs[-2] and lows[-1] < lows[-2]:
        state = "BEARISH"
    else:
        state = "MIXED"

    sequence: list[str] = []
    offset = len(swings) - 4
    for local_index, swing in enumerate(recent):
        index = offset + local_index
        if index < 2 or swing.kind != swings[index - 2].kind:
            classification = "H (BASELINE)" if swing.kind == "HIGH" else "L (BASELINE)"
        elif swing.kind == "HIGH":
            classification = "HH" if swing.price > swings[index - 2].price else "LH"
        else:
            classification = "HL" if swing.price > swings[index - 2].price else "LL"
        sequence.append(f"{classification} {swing.price:.{digits}f} @ {format_stamp(swing.time)}")

    return StructureResult(tuple(swings), state, "", tuple(sequence))


def format_stamp(epoch: int) -> str:
    if epoch <= 0:
        return "n/a"
    return datetime.fromtimestamp(epoch, tz=timezone.utc).strftime("%Y.%m.%d %H:%M")


def alignment_state(h1: str, h4: str, valid: bool = True) -> str:
    if not valid:
        return "UNAVAILABLE"
    if h1 == "BULLISH" and h4 == "BULLISH":
        return "BULLISH"
    if h1 == "BEARISH" and h4 == "BEARISH":
        return "BEARISH"
    return "WAIT / NOT ALIGNED"


def crossed_swing_level(
    previous_close: float,
    current_close: float,
    swing_high: float,
    swing_low: float,
) -> tuple[str, float] | None:
    """Return the v3.1.4 close-confirmed crossing, if any."""
    if swing_high > 0 and previous_close <= swing_high and current_close > swing_high:
        return "BULLISH_SWING_BREAK", swing_high
    if swing_low > 0 and previous_close >= swing_low and current_close < swing_low:
        return "BEARISH_SWING_BREAK", swing_low
    return None
