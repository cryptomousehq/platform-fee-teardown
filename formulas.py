#!/usr/bin/env python3
"""Compare US selling platform fees. Standard library only.

Interactive tool: https://crypto-mouse.com/platform-fee-teardown/
"""
import argparse
import json
import math
from pathlib import Path

DATA = Path(__file__).resolve().parent / "data"


def load_data():
    with (DATA / "fees.json").open(encoding="utf-8") as f:
        return {r["id"]: r for r in json.load(f)["fees"]}


def _num(name, value, minimum=0.0):
    try:
        n = float(value)
    except (TypeError, ValueError):
        raise ValueError(f"{name} must be a number.") from None
    if not math.isfinite(n) or n < minimum:
        raise ValueError(f"{name} must be a finite number >= {minimum}.")
    return n


def amazon_plan(monthly_items):
    """Cheaper Amazon plan, assuming the same category referral fee."""
    d = load_data()
    n = _num("monthly_items", monthly_items)
    pro = d["amazon_professional"]["amount_usd"]
    individual = d["amazon_individual"]["amount_usd"] * n
    if pro < individual:
        return "amazon_professional"
    if individual < pro:
        return "amazon_individual"
    return "tie"


def calculate(price=30, monthly_orders=100, shopify_plan="basic", amazon_referral_pct=None,
              etsy_offsite_ads_pct=0, include_plans=True, include_gumroad_processing=True,
              gumroad_high_volume=False, apply_etsy_ads_cap=True, amazon_minimum=None):
    """Compare seven rails. Percentages use 0-100. One item per order is assumed."""
    d = load_data()
    price = _num("price", price, 0.01)
    volume = _num("monthly_orders", monthly_orders, 1)
    if not volume.is_integer():
        raise ValueError("monthly_orders must be a whole number.")
    volume = int(volume)
    if shopify_plan not in ("basic", "grow", "advanced"):
        raise ValueError("shopify_plan must be basic, grow, or advanced.")
    if amazon_referral_pct is None:
        amazon_referral_pct = d["amazon_referral"]["rate_pct"]
    amazon_rate = _num("amazon_referral_pct", amazon_referral_pct) / 100
    etsy_ads = _num("etsy_offsite_ads_pct", etsy_offsite_ads_pct) / 100

    def fee(key):
        r = d[key]
        return price * (r["rate_pct"] or 0) / 100 + (r["amount_usd"] or 0)

    shop_month = d[f"shopify_{shopify_plan}_monthly"]["amount_usd"]
    amz_month = d["amazon_professional"]["amount_usd"]
    ads = price * etsy_ads
    if apply_etsy_ads_cap:
        ads = min(ads, d["etsy_offsite_cap"]["amount_usd"])
    gumroad = fee("gumroad_direct_high" if gumroad_high_volume else "gumroad_direct")
    if include_gumroad_processing:
        gumroad += fee("gumroad_card")
    minimum = d["amazon_minimum"]["amount_usd"] if amazon_minimum is None else _num("amazon_minimum", amazon_minimum)
    referral = max(minimum, price * amazon_rate)

    rails = [
        ("stripe", "Stripe standard card", fee("stripe_card"), 0),
        ("shopify", f"Shopify {shopify_plan.title()}", fee(f"shopify_{shopify_plan}_card"), shop_month),
        ("etsy", "Etsy US", fee("etsy_listing") + fee("etsy_transaction") + fee("etsy_processing") + ads, 0),
        ("gumroad_direct", "Gumroad Direct", gumroad, 0),
        ("amazon_professional", "Amazon Professional", referral, amz_month),
        ("amazon_individual", "Amazon Individual", referral + fee("amazon_individual"), 0),
        ("gumroad_discover", "Gumroad Discover", fee("gumroad_discover"), 0),
    ]
    if not include_plans:
        rails = [(k, n, f, 0) for k, n, f, _ in rails]
    rows = []
    for key, name, transaction, monthly in rails:
        total = transaction + monthly / volume
        rows.append({
            "id": key,
            "name": name,
            "fee": total,
            "effective_pct": total / price * 100,
            "net_before_cogs": price - total,
            "monthly_fees": total * volume,
        })
    rows.sort(key=lambda r: r["fee"])
    spread = rows[-1]["fee"] - rows[0]["fee"]
    return {
        "price": price,
        "monthly_orders": volume,
        "rails": rows,
        "lowest": rows[0]["id"],
        "highest": rows[-1]["id"],
        "spread_per_order": spread,
        "monthly_spread": spread * volume,
        "amazon_cheaper_plan": amazon_plan(volume),
    }


def main(argv=None):
    p = argparse.ArgumentParser(description="Compare US selling platform fees.")
    p.add_argument("--price", type=float, default=30)
    p.add_argument("--orders", type=int, default=100, help="Monthly orders, one item each")
    p.add_argument("--shopify", choices=["basic", "grow", "advanced"], default="basic")
    p.add_argument("--amazon-referral", type=float, default=None, help="Amazon referral percent; default 15")
    p.add_argument("--etsy-ads", type=float, default=0, help="Etsy Offsite Ads percent")
    p.add_argument("--exclude-plans", action="store_true", help="Exclude monthly plan fees")
    p.add_argument("--exclude-gumroad-processing", action="store_true", help="Exclude Gumroad direct card processing")
    p.add_argument("--gumroad-high-volume", action="store_true")
    p.add_argument("--json", action="store_true")
    a = p.parse_args(argv)
    try:
        r = calculate(a.price, a.orders, a.shopify, a.amazon_referral, a.etsy_ads,
                      include_plans=not a.exclude_plans,
                      include_gumroad_processing=not a.exclude_gumroad_processing,
                      gumroad_high_volume=a.gumroad_high_volume)
    except ValueError as e:
        p.error(str(e))
    if a.json:
        print(json.dumps(r, indent=2))
        return
    print(f"${r['price']:.2f} order, {r['monthly_orders']} orders/month")
    for row in r["rails"]:
        print(f"{row['name']}: ${row['fee']:.2f} ({row['effective_pct']:.1f}%), "
              f"net before COGS ${row['net_before_cogs']:.2f}, monthly ${row['monthly_fees']:.2f}")
    print(f"Spread: ${r['spread_per_order']:.2f} per order, ${r['monthly_spread']:.2f} per month")


if __name__ == "__main__":
    main()
