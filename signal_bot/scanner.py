from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
from typing import Dict, List

import ccxt
import pandas as pd
import requests

from strategies import LiquiditySweepEmaStrategy, SignalResult


@dataclass
class Alert:
    exchange: str
    symbol: str
    timeframe: str
    signal: SignalResult


class SignalScanner:
    def __init__(self, config: Dict):
        self.config = config
        self.runtime_cfg = config["runtime"]
        self.market_cfg = config["market"]
        self.strategy_cfg = config["strategy"]
        self.scoring_cfg = config["scoring"]
        self.telegram_cfg = config["telegram"]
        self.risk_cfg = config["risk"]

        self.strategy = LiquiditySweepEmaStrategy(self.strategy_cfg, self.scoring_cfg)
        self.cooldown = timedelta(minutes=int(self.strategy_cfg["cooldown_minutes"]))
        self.last_alert_at: Dict[str, datetime] = {}

    def _create_exchange(self, name: str):
        cls = getattr(ccxt, name)
        exchange = cls({"enableRateLimit": True})
        exchange.load_markets()
        return exchange

    def _get_symbols(self, exchange) -> List[str]:
        quote = self.market_cfg["quote_asset"]
        max_symbols = int(self.market_cfg["max_symbols_per_exchange"])
        min_qv = float(self.market_cfg["min_quote_volume_24h"])

        candidates = []
        for symbol, market in exchange.markets.items():
            if not market.get("active", False):
                continue
            if market.get("quote") != quote:
                continue
            if not market.get("spot", False) and not market.get("swap", False):
                continue
            quote_volume = float(market.get("info", {}).get("quoteVolume", 0) or 0)
            candidates.append((symbol, quote_volume))

        candidates.sort(key=lambda x: x[1], reverse=True)
        picked = [s for s, qv in candidates if qv >= min_qv][:max_symbols]

        # Fallback if exchange metadata misses quote volume.
        if not picked:
            picked = [s for s, _ in candidates][:max_symbols]

        return picked

    def _fetch_candles(self, exchange, symbol: str) -> pd.DataFrame | None:
        timeframe = self.runtime_cfg["timeframe"]
        limit = int(self.runtime_cfg["lookback_limit"])

        try:
            ohlcv = exchange.fetch_ohlcv(symbol=symbol, timeframe=timeframe, limit=limit)
        except Exception:
            return None

        if not ohlcv:
            return None

        frame = pd.DataFrame(ohlcv, columns=["timestamp", "open", "high", "low", "close", "volume"])
        return frame

    def _is_on_cooldown(self, key: str) -> bool:
        last = self.last_alert_at.get(key)
        if not last:
            return False
        return datetime.now(timezone.utc) - last < self.cooldown

    def _mark_alert(self, key: str):
        self.last_alert_at[key] = datetime.now(timezone.utc)

    def _send_telegram(self, message: str):
        if not self.telegram_cfg.get("enabled"):
            print("[ALERT]", message)
            return

        token = self.telegram_cfg.get("bot_token")
        chat_id = self.telegram_cfg.get("chat_id")
        if not token or not chat_id:
            print("[WARN] Telegram enabled nhưng thiếu bot_token/chat_id")
            print("[ALERT]", message)
            return

        url = f"https://api.telegram.org/bot{token}/sendMessage"
        payload = {"chat_id": chat_id, "text": message}
        try:
            requests.post(url, data=payload, timeout=10)
        except Exception as exc:
            print(f"[WARN] Telegram send failed: {exc}")
            print("[ALERT]", message)

    def _format_alert(self, alert: Alert) -> str:
        signal = alert.signal
        reasons = ", ".join(signal.reasons)
        risk_pct = self.risk_cfg["risk_percent_per_trade"]

        return (
            f"🔔 Signal {signal.direction} | {alert.exchange.upper()} {alert.symbol} ({alert.timeframe})\n"
            f"Score: {signal.score}/100\n"
            f"Entry zone: {signal.entry_zone}\n"
            f"SL: {signal.stop_loss:.6f}\n"
            f"TP1: {signal.take_profit_1:.6f} | TP2: {signal.take_profit_2:.6f}\n"
            f"Reasons: {reasons}\n"
            f"Risk suggestion: max {risk_pct}% account per trade"
        )

    def run_scan_once(self) -> List[Alert]:
        alerts: List[Alert] = []
        min_score = int(self.strategy_cfg["min_score_to_alert"])

        for exchange_name in self.market_cfg["exchanges"]:
            try:
                exchange = self._create_exchange(exchange_name)
            except Exception as exc:
                print(f"[WARN] Cannot init {exchange_name}: {exc}")
                continue

            symbols = self._get_symbols(exchange)
            for symbol in symbols:
                key = f"{exchange_name}:{symbol}:{self.runtime_cfg['timeframe']}"
                if self._is_on_cooldown(key):
                    continue

                candles = self._fetch_candles(exchange, symbol)
                if candles is None or candles.empty:
                    continue

                signal = self.strategy.analyze(
                    candles=candles,
                    rr_tp1=float(self.risk_cfg["reward_to_risk_tp1"]),
                    rr_tp2=float(self.risk_cfg["reward_to_risk_tp2"]),
                )
                if signal is None or signal.score < min_score:
                    continue

                alert = Alert(
                    exchange=exchange_name,
                    symbol=symbol,
                    timeframe=self.runtime_cfg["timeframe"],
                    signal=signal,
                )
                message = self._format_alert(alert)
                self._send_telegram(message)
                self._mark_alert(key)
                alerts.append(alert)

        return alerts
