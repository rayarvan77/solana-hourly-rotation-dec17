"""Solana hourly bars: slow momentum rotation with a trend exposure gate.

Start diversified (close to buy-and-hold, so an early trend is not missed),
then every twelve bars rank the seven symbols by multi-horizon momentum
penalised for realised volatility, hold the best four, and scale total
exposure down when SOL itself trades below its trailing average. Twelve
bars between rebalances keeps fees and whipsaw small over a 72-bar window.
"""
import json
import math
import sys

history = {}    # symbol -> [close, ...] as floats (ratios only)
scales = {}     # symbol -> (price_scale, qty_scale)
seq_no = 0
started = False
pending_targets = None  # buys deferred one bar: sell proceeds land then


def momentum(closes):
    def ret(k):
        return closes[-1] / closes[-1 - k] - 1.0 if len(closes) > k else 0.0
    window = closes[-25:]
    steps = [math.log(window[i] / window[i - 1])
             for i in range(1, len(window)) if window[i - 1] > 0]
    vol = math.sqrt(sum(s * s for s in steps) / len(steps)) if steps else 0.0
    score = ret(6) + 0.7 * ret(12) + 0.4 * ret(24) - 2.0 * vol
    if len(closes) >= 12 and closes[-1] < sum(closes[-12:]) / 12:
        score -= 0.02
    return score


def main():
    global seq_no, started, pending_targets
    hello = None
    for line in sys.stdin:
        if not line.strip():
            continue
        msg = json.loads(line)
        kind = msg.get("type")
        if kind == "hello":
            hello = msg
            for s in msg["symbols"]:
                scales[s["symbol"]] = (s["price_scale"], s["qty_scale"])
                history[s["symbol"]] = []
            continue
        if kind == "done":
            return
        if kind != "batch" or hello is None:
            continue
        for bar in msg.get("bars", []):
            if bar["symbol"] in history:
                history[bar["symbol"]].append(float(bar["c"]))
        account = msg.get("account", {})
        cash = int(account.get("cash_quote_units") or 0)
        equity = int(account.get("equity_quote_units") or cash)
        positions = {p["symbol"]: int(p["qty"])
                     for p in account.get("positions", [])
                     if int(p.get("qty") or 0) > 0}
        quote_scale = hello["capital"]["quote_scale"]
        warmup = int(hello.get("warmup_bars") or 0)
        orders = []

        def send(side, symbol, key, amount):
            global seq_no
            if amount <= 0 or len(orders) >= hello["caps"]["max_orders_per_bar"]:
                return
            seq_no += 1
            orders.append({"side": side, "client_id": "o%d" % seq_no,
                           "symbol": symbol, key: str(int(amount)),
                           "max_slippage_bps": 300})

        def value(symbol, qty):
            closes = history.get(symbol) or [0.0]
            ps, qs = scales[symbol]
            return qty * closes[-1] * 10 ** quote_scale / 10 ** (ps + qs)

        traded_bar = msg["seq"] - warmup
        if traded_bar >= 0 and not started:
            # Diversified opening book, one equal slice per symbol.
            started = True
            names = [s for s in history if history[s]]
            if names:
                slice_units = int(equity * 0.96 / len(names))
                for name in names:
                    send("buy", name, "notional_quote_units",
                         min(slice_units, cash // max(1, len(names))))
        elif traded_bar >= 12 and traded_bar % 12 == 0:
            ranked = sorted((s for s in history if len(history[s]) >= 7),
                            key=lambda s: -momentum(history[s]))
            chosen = [s for s in ranked[:4]
                      if momentum(history[s]) > -0.005] or ranked[:2]
            sol = history.get("SOL") or []
            look = sol[-24:]
            risk_on = bool(look) and sol[-1] >= sum(look) / len(look)
            exposure = 0.96 if risk_on else 0.40
            weights = {s: max(momentum(history[s]), 0.002) for s in chosen}
            total = sum(weights.values()) or 1.0
            target = {s: min(0.24, exposure * weights[s] / total) * equity
                      for s in chosen}
            # Sells first; their proceeds only fund buys from the next bar,
            # so size buys against cash already in hand.
            for symbol, qty in positions.items():
                now = value(symbol, qty)
                goal = target.get(symbol, 0.0)
                if now - goal > 0.025 * equity and now > 0:
                    sell_qty = qty if goal <= 0 else int(
                        qty * (now - goal) / now)
                    send("sell", symbol, "qty", sell_qty)
            # Defer the buy side one bar so sell proceeds can fund it.
            pending_targets = target
        elif pending_targets:
            room = cash
            for symbol, goal in pending_targets.items():
                now = value(symbol, positions.get(symbol, 0))
                gap = goal - now
                if gap > 0.02 * equity and room > 0:
                    amount = int(min(gap, room))
                    if amount >= int(hello["fees"]["min_notional_quote_units"]):
                        send("buy", symbol, "notional_quote_units", amount)
                        room -= amount
            pending_targets = None
        sys.stdout.write(json.dumps(
            {"type": "reply", "seq": msg["seq"], "orders": orders},
            separators=(",", ":")) + "\n")
        sys.stdout.flush()


if __name__ == "__main__":
    main()
