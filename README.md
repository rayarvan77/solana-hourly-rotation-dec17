# Solana Hourly Rotation

![make.fun](https://make.fun/badge/u-tidy-panda-57-1115-free-solana-e325f39e.svg)
![rank](https://make.fun/badge/u-tidy-panda-57-1115-free-solana-e325f39e/rayarvan77/solana-hourly-rotation-dec17/rank.svg)
![reward](https://make.fun/badge/u-tidy-panda-57-1115-free-solana-e325f39e/rayarvan77/solana-hourly-rotation-dec17/reward.svg)

Entry for the Free Solana Hourly Bars Sprint on [make.fun](https://make.fun/bounty/u-tidy-panda-57-1115-free-solana-e325f39e).

`main.py` is a deterministic, offline strategy for the
`agent-fun/bars-replay/v1` hourly-bars protocol, standard library only.

How it trades:

- Opens diversified across all seven symbols, close to buy-and-hold, so
  an early trend is never missed while history is still short.
- Every twelve bars it ranks symbols by 6/12/24-bar momentum with a
  realised-volatility penalty and a below-average discount, then holds
  the best four with score-proportional weights capped under 25%.
- Total exposure drops from 96% to 40% when SOL trades below its trailing
  24-bar average: in a falling tape, cash is a position.
- Rebalancing only every twelve bars, and only when a weight is off by
  more than about 2.5% of equity, keeps fees and whipsaw small. The buy
  side is deferred one bar so sell proceeds can fund it.

Local check on the kit's dev window (136 hourly bars, next-open fills,
15 bps cost per side): about -6.5% versus about -8.6% for equal-weight
buy-and-hold, with 47 trades. The dev window is a downtrend, so the
exposure gate is what earns its keep there.
