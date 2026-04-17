from __future__ import annotations

from dataclasses import dataclass
from typing import Dict, List

import pandas as pd


@dataclass
class SignalResult:
    direction: str
    score: int
    reasons: List[str]
    entry_zone: str
    stop_loss: float
    take_profit_1: float
    take_profit_2: float


class LiquiditySweepEmaStrategy:
    """Liquidity sweep + EMA trend + volume confirmation strategy."""

    def __init__(self, strategy_cfg: Dict, scoring_cfg: Dict):
        self.ema_fast = int(strategy_cfg["ema_fast"])
        self.ema_slow = int(strategy_cfg["ema_slow"])
        self.pivot_window = int(strategy_cfg["pivot_window"])
        self.volume_ma_window = int(strategy_cfg["volume_ma_window"])
        self.volume_spike_multiplier = float(strategy_cfg["volume_spike_multiplier"])
        self.weights = {
            "ema_trend": int(scoring_cfg["ema_trend"]),
            "liquidity_sweep": int(scoring_cfg["liquidity_sweep"]),
            "volume_confirmation": int(scoring_cfg["volume_confirmation"]),
        }

    def analyze(self, candles: pd.DataFrame, rr_tp1: float, rr_tp2: float) -> SignalResult | None:
        if len(candles) < max(self.ema_slow + 5, self.pivot_window + 5):
            return None

        df = candles.copy()
        df["ema_fast"] = df["close"].ewm(span=self.ema_fast, adjust=False).mean()
        df["ema_slow"] = df["close"].ewm(span=self.ema_slow, adjust=False).mean()
        df["vol_ma"] = df["volume"].rolling(window=self.volume_ma_window).mean()

        last = df.iloc[-1]
        prev = df.iloc[-2]
        prior_slice = df.iloc[-(self.pivot_window + 1) : -1]

        swing_low = prior_slice["low"].min()
        swing_high = prior_slice["high"].max()

        ema_bullish = float(last["ema_fast"]) > float(last["ema_slow"])
        ema_bearish = float(last["ema_fast"]) < float(last["ema_slow"])

        sweep_low = float(last["low"]) < float(swing_low) and float(last["close"]) > float(swing_low)
        sweep_high = float(last["high"]) > float(swing_high) and float(last["close"]) < float(swing_high)

        vol_ok = float(last["volume"]) >= float(last["vol_ma"] or 0) * self.volume_spike_multiplier

        long_score = 0
        short_score = 0
        long_reasons: List[str] = []
        short_reasons: List[str] = []

        if ema_bullish:
            long_score += self.weights["ema_trend"]
            long_reasons.append("EMA trend bullish")
        if ema_bearish:
            short_score += self.weights["ema_trend"]
            short_reasons.append("EMA trend bearish")

        if sweep_low:
            long_score += self.weights["liquidity_sweep"]
            long_reasons.append("Liquidity sweep low + close reclaim")
        if sweep_high:
            short_score += self.weights["liquidity_sweep"]
            short_reasons.append("Liquidity sweep high + close rejection")

        if vol_ok:
            if ema_bullish or sweep_low:
                long_score += self.weights["volume_confirmation"]
                long_reasons.append("Volume spike confirms move")
            if ema_bearish or sweep_high:
                short_score += self.weights["volume_confirmation"]
                short_reasons.append("Volume spike confirms move")

        if long_score <= 0 and short_score <= 0:
            return None

        if long_score >= short_score:
            direction = "LONG"
            score = long_score
            reasons = long_reasons
            reference = float(last["close"])
            stop_loss = min(float(last["low"]), float(prev["low"]))
            risk = max(reference - stop_loss, reference * 0.002)
            tp1 = reference + risk * rr_tp1
            tp2 = reference + risk * rr_tp2
            entry_zone = f"{reference * 0.998:.6f} - {reference * 1.002:.6f}"
        else:
            direction = "SHORT"
            score = short_score
            reasons = short_reasons
            reference = float(last["close"])
            stop_loss = max(float(last["high"]), float(prev["high"]))
            risk = max(stop_loss - reference, reference * 0.002)
            tp1 = reference - risk * rr_tp1
            tp2 = reference - risk * rr_tp2
            entry_zone = f"{reference * 0.998:.6f} - {reference * 1.002:.6f}"

        return SignalResult(
            direction=direction,
            score=score,
            reasons=reasons,
            entry_zone=entry_zone,
            stop_loss=stop_loss,
            take_profit_1=tp1,
            take_profit_2=tp2,
        )
