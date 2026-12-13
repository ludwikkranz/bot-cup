# Bot Cup — January 2027

A friendly trading-bot competition on Alpaca paper accounts (fake money, real market prices).

**Scoreboard:** https://ludwikkranz.github.io/bot-cup/

## The rules

| | |
|---|---|
| **When** | Kick-off **00:00 Fri 1 Jan 2027** → final whistle **00:00 Mon 1 Feb 2027** (Sydney time) |
| **Money** | Everyone starts with **$100,000** in a fresh Alpaca **paper** account |
| **Winner** | Highest **total return** at the final whistle. Open positions count at market value |
| **What you can trade** | Anything Alpaca offers: US stocks & ETFs, all crypto pairs, options |
| **Leverage & shorting** | Anything Alpaca allows (margin, shorts, options strategies your account is approved for) |
| **Bots only** | After kick-off, no manual trades. Your code places every order. Fixing a crashed bot is fine; overriding its decisions isn't |
| **One account** | One competition account per player. **No resets.** A reset or account swap shows up on the scoreboard as a ⚠ flag and means you're out |

Good to know:
- US markets are shut on Fri 1 Jan (holiday). The first US session is Tue 5 Jan morning, Sydney time. The last one closes Sat 30 Jan morning, Sydney time. Crypto trades 24/7 throughout.
- Paper fills are optimistic (no queue, no market impact). Everyone has the same advantage, so it's fair, but don't quit your day job based on the results.
- Scoreboard updates hourly. Return = equity ÷ $100,000 − 1.

## How to join (≈10 minutes)

1. **Sign up** at [alpaca.markets](https://alpaca.markets) with your email. Paper trading is free and works from anywhere.
2. **Create a dedicated competition account.** In the dashboard, click the paper account number (top-left) → **Open New Paper Account** → $100,000. Name it something like "Bot Cup".
   **Don't trade in this account before kick-off.** Use your other paper account for testing.
3. **Generate API keys for the competition account.** Make sure the competition account is selected (top-left), then API Keys → **Generate New Keys**. Copy both the Key ID and the Secret (the Secret is only shown once).
4. **Send both keys to Ludwik privately by Mon 28 Dec**, e.g. a Signal disappearing message. **Not in the group chat.** They're stored as encrypted GitHub secrets and used only to read your balance and positions for the scoreboard.
   *Heads-up: Alpaca keys can't be made read-only, so technically whoever holds them could place trades. It's paper money among friends, but now you know.*
5. **Point your bot at the same keys** (base URL `https://paper-api.alpaca.markets`) and make sure it's running before kick-off. Where it runs is up to you: laptop, Raspberry Pi, cloud VM.

That's it. You'll appear on the scoreboard once your keys are in, with practice numbers until kick-off. Those reset to $100k at the start.

### Starter code

```bash
pip install alpaca-py
```
```python
from alpaca.trading.client import TradingClient
from alpaca.trading.requests import MarketOrderRequest
from alpaca.trading.enums import OrderSide, TimeInForce

tc = TradingClient("YOUR_KEY", "YOUR_SECRET", paper=True)
print(tc.get_account().equity)
tc.submit_order(MarketOrderRequest(symbol="BTC/USD", notional=1000,
                                   side=OrderSide.BUY, time_in_force=TimeInForce.GTC))
```
Docs: https://docs.alpaca.markets · Python SDK: https://alpaca.markets/sdks/python/

---

## Admin notes (Ludwik)

- **Add a player:** add them to `participants.json` (`id` = lowercase, no spaces), then add two repo secrets:
  `ALPACA_KEY_<ID>` and `ALPACA_SECRET_<ID>` (ID upper-cased, e.g. `ALPACA_KEY_SAM`).
  Settings → Secrets and variables → Actions → New repository secret, or:
  `gh secret set ALPACA_KEY_SAM` / `gh secret set ALPACA_SECRET_SAM`.
  Nothing else needs editing. The workflow passes all secrets to the updater.
- **Refresh now:** Actions → *Update scoreboard* → Run workflow.
- **Dates & starting balance:** `config.json`.
- **Pre-season snapshots** are kept but ignored once the competition starts. The scoreboard only counts snapshots from kick-off onwards, and freezes after the final whistle.
