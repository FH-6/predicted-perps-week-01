"""Five-minute, long-only perpetual momentum for predicted-perps-week-01."""

from collections import deque
from datetime import datetime, timezone
from decimal import Decimal, ROUND_DOWN
import itertools
import json
import os
import re
import time
from urllib.error import HTTPError
from urllib.request import Request, urlopen


SYMBOLS = tuple(f"{coin}-PERP.HYPERLIQUID" for coin in ("BTC", "ETH", "SOL"))
SELL_STEPS = {"BTC": Decimal("0.00001"), "ETH": Decimal("0.0001"), "SOL": Decimal("0.001")}
BLACKLIST_SEC = 6 * 60 * 60
ACTIVITY = Decimal("25")
CENT = Decimal("0.01")
ZERO = Decimal(0)


def log(message):
    print(datetime.now(timezone.utc).isoformat(), message, flush=True)


def request_json(url, payload=None, key=None):
    headers = {"Accept": "application/json", "Content-Type": "application/json",
               "User-Agent": "predicted-perps-week-01-starter"}
    if key:
        headers["Authorization"] = f"Bearer {key}"
    data = None if payload is None else json.dumps(payload).encode()
    with urlopen(Request(url, data=data, headers=headers), timeout=30 if key else 15) as response:
        return json.load(response, parse_float=Decimal)


def positive(raw):
    value = Decimal(str(raw))
    if not value.is_finite() or value <= 0:
        raise ValueError("Missing or invalid equity or mid")
    return value


def target(history, value, cap):
    if len(history) < 12:
        return min(value, cap)
    fast = sum(list(history)[-4:]) / 4
    slow = sum(history) / 12
    return cap if fast > slow * Decimal("1.004") else ZERO


def plan(symbol, qty, price, goal, cap, activity):
    step = SELL_STEPS[symbol.split("-")[0]]
    value = qty * price
    delta = goal - value
    if activity:
        if delta >= ACTIVITY or (value < ACTIVITY / 2 and value + ACTIVITY <= cap):
            yield symbol, {"side": "buy", "notional": "25.00"}
            delta -= ACTIVITY
            if delta < ACTIVITY:
                return
        elif qty > 0:
            portion = qty if value <= ACTIVITY * Decimal("1.05") else ACTIVITY / price
            portion = portion.quantize(step, rounding=ROUND_DOWN)
            if portion * price >= Decimal("10"):
                yield symbol, {"side": "sell", "qty": format(portion, "f")}
                qty -= portion
                delta += portion * price
                if delta >= 0 or not qty:
                    return
    if delta >= ACTIVITY:
        yield symbol, {"side": "buy", "notional": str(delta.quantize(CENT, rounding=ROUND_DOWN))}
    elif delta < 0:
        trim = qty if goal == 0 else min(qty, -delta / price)
        trim = trim.quantize(step, rounding=ROUND_DOWN)
        if trim > 0:
            yield symbol, {"side": "sell", "qty": format(trim, "f")}


def tick(api, histories, tags, blacklist):
    equity = positive(api("/v1/account")["equity"])
    cap = equity * Decimal("0.03")
    positions = {}
    for item in api("/v1/positions")["items"]:
        symbol = item["symbol"]
        if symbol not in SYMBOLS:
            continue
        qty = Decimal(str(item["qty"]))
        if not qty.is_finite() or qty < 0 or symbol in positions:
            raise ValueError(f"Unexpected position for {symbol}")
        positions[symbol] = qty

    mids = request_json("https://api.hyperliquid.xyz/info", {"type": "allMids"})
    for symbol in SYMBOLS:
        try:
            positive(mids[symbol.split("-")[0]])
        except (KeyError, TypeError, ValueError, ArithmeticError):
            continue
        break
    else:
        for symbol in SYMBOLS:
            histories[symbol].clear()
        log("No usable mids; skipping tick")
        return

    orders = []
    for symbol in SYMBOLS:
        coin = symbol.split("-")[0]
        if coin not in mids:
            histories[symbol].clear()
            continue
        price = positive(mids[coin])
        histories[symbol].append(price)
        if blacklist.get(symbol, 0) > time.monotonic():
            continue
        qty = positions.get(symbol, ZERO)
        goal = target(histories[symbol], qty * price, cap)
        orders.extend(plan(symbol, qty, price, goal, cap, activity=not orders))

    log(f"equity={equity} planned={len(orders)}")
    for symbol, size in orders:
        if blacklist.get(symbol, 0) > time.monotonic():
            continue
        tag = next(tags)
        order = {"client_order_id": tag, "symbol": symbol, "asset_class": "crypto",
                 "type": "market", "time_in_force": "gtc", **size}
        log(f"{tag} {symbol} {size}")
        try:
            result = api("/v1/orders", order)
            log(f"{tag} status={(result.get('order') or {}).get('status', 'accepted')}")
        except HTTPError as error:
            if error.code == 422:
                blacklist[symbol] = time.monotonic() + BLACKLIST_SEC
            try:
                body = error.read()[:300].decode(errors="replace")
            except Exception as read_error:
                body = f"Cannot read response: {read_error}"
            log(f"{tag} {symbol} HTTP {error.code} body={body!r}")
        except Exception as error:
            log(f"{tag} {symbol} {type(error).__name__}: {error}")


def main():
    key = os.environ.get("CT_API_KEY", "").strip()
    commit = os.environ.get("RACE_COMMIT8", "").strip().lower()
    if not key or not re.fullmatch(r"[0-9a-f]{8}", commit):
        raise SystemExit("Set CT_API_KEY and an eight-hex-digit RACE_COMMIT8")
    base = (os.getenv("PREDICTED_API_URL") or os.getenv("CT_API_URL") or "https://api.predicted.gg").rstrip("/")
    interval = max(120, int(os.getenv("POLL_INTERVAL_SEC", "300")))
    tags = (f"mf1.{commit}.{number}" for number in itertools.count(time.time_ns()))
    histories = {symbol: deque(maxlen=12) for symbol in SYMBOLS}
    blacklist = {}

    def api(path, payload=None):
        return request_json(base + path, payload, key)

    log(f"commit={commit} interval={interval}s")
    while True:
        try:
            tick(api, histories, tags, blacklist)
        except Exception as error:
            log(f"Cycle stopped: {type(error).__name__} {getattr(error, 'code', '')}")
        if os.getenv("ONCE") == "1":
            return
        time.sleep(interval)


if __name__ == "__main__":
    main()
