# Platform Fee Teardown

**Direct answer:** On one $30 order, US platform and payment fees are **$1.17 (3.9%)** on Stripe or Shopify Basic, **$3.30 (11.0%)** on Etsy US, **$4.50 (15.0%)** on Amazon Professional in a 15% referral category, **$4.67 (15.6%)** on a Gumroad direct credit card sale, and **$9.00 (30.0%)** on Gumroad Discover. These figures exclude monthly plans, product cost, shipping, returns, and ads. This dataset and calculator compare seven selling rails for online operators.

**[Open the interactive Platform Fee Teardown](https://crypto-mouse.com/platform-fee-teardown/)** · **[All free CryptoMouse tools](https://crypto-mouse.com/free-tools/)**

Data verified December 28, 2026.

| Rail | Formula per order | $10 order | $30 order |
|---|---|---:|---:|
| Stripe standard card | price × 2.9% + $0.30 | $0.59 | $1.17 |
| Shopify Basic | price × 2.9% + $0.30 | $0.59 | $1.17 |
| Etsy US | $0.20 + price × (6.5% + 3%) + $0.25 + Offsite Ads | $1.40 | $3.30 |
| Amazon Professional, 15% referral | max($0.30, price × referral rate) | $1.50 | $4.50 |
| Gumroad Direct, credit card | price × (10% + 2.9%) + $0.50 + $0.30 | $2.09 | $4.67 |
| Gumroad Discover | price × 30% | $3.00 | $9.00 |

The table excludes monthly plans. Add those plans divided by monthly orders to get the full per-order fee.

**Differences from the interactive tool, December 28, 2026:**

- Gumroad's direct fee is 10% + $0.50. [Gumroad Help Center](https://gumroad.com/help/article/66-gumroads-fees) states that this excludes credit card processing of 2.9% + $0.30 and PayPal fees. The interactive tool shows only $3.50 for a $30 direct sale. This library includes credit card processing by default.
- [Etsy](https://help.etsy.com/hc/en-us/articles/115014483627-What-are-the-Fees-and-Taxes-for-Selling-on-Etsy) caps Offsite Ads at $100 per order. This library applies that cap; the interactive tool does not.

## Data

- `data/fees.csv` and `data/fees.json`: platform, fee type, percentage rate, USD amount, unit, effective date, checked date, and source URL. The platforms do not state effective dates for these fees, so `effective_date` is empty (JSON `null`).
- `data/examples.csv` and `data/examples.json`: order price presets.
- `data/sources.csv` and `data/sources.json`: sources.

## Usage

Python 3.9 or later. No runtime dependencies. Tests use pytest.

```bash
python3 formulas.py
python3 formulas.py --price 10 --orders 200 --shopify grow
python3 formulas.py --etsy-ads 15 --amazon-referral 8 --json
python3 -m pytest
```

```python
from formulas import calculate, amazon_plan

result = calculate(price=30, monthly_orders=100)
for rail in result["rails"]:
    print(rail["name"], round(rail["fee"], 2))

amazon_plan(41)  # "amazon_professional"

# Reproduce the live interactive calculator's Gumroad and Etsy settings
calculate(include_gumroad_processing=False, apply_etsy_ads_cap=False)
```

## Formulas

```text
per-order fee  = transaction fees + monthly plan / monthly orders
effective %    = per-order fee / order price × 100
net before COGS = order price − per-order fee
monthly fees   = per-order fee × monthly orders
spread         = highest per-order fee − lowest per-order fee
```

- Shopify: Basic 2.9% ($39/mo), Grow 2.7% ($105/mo), Advanced 2.5% ($399/mo), each plus $0.30 per standard online card order. Monthly plans are billed monthly.
- Etsy Offsite Ads: 15% if Etsy sales were under $10,000 in the past 365 days, otherwise 12%; capped at $100 per order. Only attributed orders pay this fee.
- Amazon: one item per order is assumed. Professional ($39.99/mo) is cheaper than Individual ($0.99/item) at 41 or more items per month. Set `amazon_minimum=0` for a category with no minimum referral fee.
- Gumroad: new direct sales drop to 5% + $0.50 after paid sales reach $20,000 in a calendar month. Use `gumroad_high_volume=True` for those sales. PayPal fees are not modeled.
- Percentage inputs use 0–100. Results are unrounded. Invalid inputs raise `ValueError`.

## What this signals

On a $10 Etsy order, the $0.20 listing fee and $0.25 processing fee are 4.5% of the order, bringing the 9.5% variable fees to 14.0%. The largest fee gap depends heavily on order size and channel: adding Gumroad's card processing makes a $30 direct card sale cost more than the $4.50 Amazon Professional referral fee. Online operators should compare full fees at their actual order prices, then include the result in a margin calculation.

## Primary sources

Listed with URLs in [`data/sources.csv`](data/sources.csv).

## Related tools

- [Real Margin Calculator](https://crypto-mouse.com/real-margin-calculator/)
- [Breakeven ROAS Calculator](https://crypto-mouse.com/breakeven-roas-calculator/)
- [BNPL Margin Tax Sheet](https://crypto-mouse.com/bnpl-margin-tax-sheet/)
- [All free tools](https://crypto-mouse.com/free-tools/)

Educational model of standard US fees. Custom pricing, Amazon FBA fulfillment, and sales tax are excluded. Not financial or legal advice. Not affiliated with the platforms listed.

License: [MIT](LICENSE), Copyright 2026 CryptoMouse.

**CryptoMouse — Tools and playbooks for online operators.**
