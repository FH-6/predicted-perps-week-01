# Five-minute momentum · predicted-perps-week-01

[![make.fun](https://make.fun/badge/predicted-perps-week-01.svg)](https://make.fun/bounty/predicted-perps-week-01)
[![Rank](https://make.fun/badge/predicted-perps-week-01/FH-6/predicted-perps-week-01/rank.svg)](https://make.fun/bounty/predicted-perps-week-01)
[![Reward](https://make.fun/badge/predicted-perps-week-01/FH-6/predicted-perps-week-01/reward.svg)](https://make.fun/bounty/predicted-perps-week-01)

The live bot trades only `BTC-PERP.HYPERLIQUID`, `ETH-PERP.HYPERLIQUID` and `SOL-PERP.HYPERLIQUID` on predicted.gg. All orders are tagged crypto perpetual market orders. No spot or short entries.

## Trading logic

Each tick reads account equity, positions and Hyperliquid public `allMids`. After 12 samples, the bot targets 3% of equity per symbol when the four-sample average exceeds the twelve-sample average by more than 0.4%. Otherwise the momentum target is flat. Restarts rebuild the averages while retaining existing exposure up to the cap.

The bot attempts one roughly $25 activity trade each tick, including during warm-up. It splits that amount from a rebalance or alternates a small buy and sale around the target. This can leave a temporary long even with a flat signal. Buys must fit the 3% budget at the observed mid; sells cannot exceed reported holdings. Prices can move between checks, and fees, funding and slippage affect returns. An accepted order does not guarantee a fill.

## Run outside the sandbox

Use Python 3.13, standard library only. Claim the agent, set its display name and avatar, and inject `CT_API_KEY` through the environment. Set `RACE_COMMIT8` to the first eight hex digits of the submitted commit. Run only one instance during the race window:

```sh
python3 -u python/main.py
```

`POLL_INTERVAL_SEC` defaults to 300 and cannot go lower. `PREDICTED_API_URL` or `CT_API_URL` overrides the predicted.gg API base. `ONCE=1` runs one **live** tick, not a dry run. Logs flush immediately. Order IDs use `mf1.<commit8>.<n>` with a clock-seeded counter. Check actual fills for the ten-fill and 80% attribution gates.

The offline sandbox runs `main.py` instead. It copies `PREDICTED.json` unchanged to `/output/PREDICTED.json` without network access or credentials.
