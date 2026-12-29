import contextlib
import io
import json

import pytest

import formulas


def fees(**kwargs):
    return {r["id"]: r for r in formulas.calculate(**kwargs)["rails"]}


def test_thirty_dollar_order_excluding_plans():
    r = fees(price=30, include_plans=False)
    expected = {
        "stripe": 1.17, "shopify": 1.17, "etsy": 3.30, "gumroad_direct": 4.67,
        "amazon_professional": 4.50, "amazon_individual": 5.49, "gumroad_discover": 9.00,
    }
    for key, value in expected.items():
        assert r[key]["fee"] == pytest.approx(value)
    assert r["etsy"]["effective_pct"] == pytest.approx(11)


def test_plans_are_amortized():
    r = fees(price=30, monthly_orders=100)
    assert r["shopify"]["fee"] == pytest.approx(1.56)
    assert r["amazon_professional"]["fee"] == pytest.approx(4.8999)
    assert r["amazon_professional"]["monthly_fees"] == pytest.approx(489.99)
    assert r["shopify"]["net_before_cogs"] == pytest.approx(28.44)


@pytest.mark.parametrize("plan,expected", [("basic", 1.56), ("grow", 2.16), ("advanced", 5.04)])
def test_shopify_plans(plan, expected):
    assert fees(shopify_plan=plan)["shopify"]["fee"] == pytest.approx(expected)


@pytest.mark.parametrize("plan,rate,monthly", [("basic", 2.9, 39), ("grow", 2.7, 105), ("advanced", 2.5, 399)])
def test_shopify_plan_components(plan, rate, monthly):
    d = formulas.load_data()
    assert d[f"shopify_{plan}_card"]["rate_pct"] == rate
    assert d[f"shopify_{plan}_monthly"]["amount_usd"] == monthly
    assert fees(price=100, monthly_orders=10, shopify_plan=plan)["shopify"]["fee"] == pytest.approx(rate + .30 + monthly / 10)


def test_low_ticket_etsy_order():
    r = fees(price=10)["etsy"]
    assert r["fee"] == pytest.approx(1.40)
    assert r["effective_pct"] == pytest.approx(14)


@pytest.mark.parametrize("rate", [12, 15])
def test_etsy_offsite_ads_and_cap(rate):
    base = fees()["etsy"]["fee"]
    assert fees(etsy_offsite_ads_pct=rate)["etsy"]["fee"] == pytest.approx(base + 30 * rate / 100)
    capped = fees(price=2000, etsy_offsite_ads_pct=rate)["etsy"]["fee"]
    assert capped == pytest.approx(fees(price=2000)["etsy"]["fee"] + 100)
    uncapped = fees(price=2000, etsy_offsite_ads_pct=rate, apply_etsy_ads_cap=False)["etsy"]["fee"]
    assert uncapped == pytest.approx(fees(price=2000)["etsy"]["fee"] + 20 * rate)


def test_gumroad_processing_and_volume_discount():
    assert fees(include_gumroad_processing=False)["gumroad_direct"]["fee"] == pytest.approx(3.50)
    assert fees(gumroad_high_volume=True)["gumroad_direct"]["fee"] == pytest.approx(1.50 + .50 + .87 + .30)
    assert fees(include_gumroad_processing=False)["gumroad_discover"]["fee"] == pytest.approx(9)


def test_amazon_minimum_and_override():
    assert fees(price=1, include_plans=False)["amazon_professional"]["fee"] == pytest.approx(.30)
    assert fees(price=1, include_plans=False, amazon_minimum=0)["amazon_professional"]["fee"] == pytest.approx(.15)
    assert fees(include_plans=False, amazon_referral_pct=8)["amazon_professional"]["fee"] == pytest.approx(2.40)
    assert fees(include_plans=False, amazon_referral_pct=0)["amazon_professional"]["fee"] == pytest.approx(.30)


@pytest.mark.parametrize("count,winner", [(1, "amazon_individual"), (40, "amazon_individual"), (41, "amazon_professional"), (100, "amazon_professional")])
def test_amazon_plan_threshold(count, winner):
    assert formulas.amazon_plan(count) == winner
    assert formulas.calculate(monthly_orders=count)["amazon_cheaper_plan"] == winner


def test_sorting_and_spread():
    r = formulas.calculate()
    values = [x["fee"] for x in r["rails"]]
    assert len(values) == 7 and values == sorted(values)
    assert r["lowest"] == "stripe" and r["highest"] == "gumroad_discover"
    assert r["spread_per_order"] == pytest.approx(7.83)
    assert r["monthly_spread"] == pytest.approx(783)


@pytest.mark.parametrize("kwargs", [
    {"price": 0}, {"price": -1}, {"price": float("nan")}, {"monthly_orders": 0},
    {"monthly_orders": 1.5}, {"shopify_plan": "plus"}, {"amazon_referral_pct": -1},
    {"etsy_offsite_ads_pct": float("inf")},
])
def test_invalid_inputs(kwargs):
    with pytest.raises(ValueError):
        formulas.calculate(**kwargs)


def test_every_fee_has_source():
    for row in formulas.load_data().values():
        assert row["source_url"].startswith("https://")
        assert row["checked_date"] == "2026-12-28"
        assert row["rate_pct"] is not None or row["amount_usd"] is not None


def test_cli():
    out = io.StringIO()
    with contextlib.redirect_stdout(out):
        formulas.main(["--price", "10", "--exclude-plans", "--json"])
    assert json.loads(out.getvalue()) == formulas.calculate(price=10, include_plans=False)
    with contextlib.redirect_stdout(io.StringIO()) as text:
        formulas.main([])
    assert "$30.00 order" in text.getvalue()

import csv
import json

def test_data_files_match():
    sources = json.loads((formulas.DATA / "sources.json").read_text(encoding="utf-8"))["sources"]
    urls = {s["url"] for s in sources}
    assert urls and all(u.startswith("https://") for u in urls)
    for path in sorted(formulas.DATA.glob("*.json")):
        name = path.stem
        rows = json.loads(path.read_text(encoding="utf-8"))[name]
        with (formulas.DATA / f"{name}.csv").open(encoding="utf-8", newline="") as f:
            csv_rows = list(csv.DictReader(f))
        assert [{k: "" if v is None else str(v) for k, v in r.items()} for r in rows] == csv_rows
        for row in rows:
            for key in ("source_url", "additional_source_urls"):
                value = row.get(key)
                if value:
                    for u in value.split(" | "):
                        assert u in urls, (name, u)
