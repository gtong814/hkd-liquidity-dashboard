import json
import os
from datetime import datetime, timezone, timedelta
import urllib.request

LIQUIDITY_API = (
    "https://api.hkma.gov.hk/public/market-data-and-statistics/"
    "daily-monetary-statistics/daily-figures-interbank-liquidity?pagesize=180"
)
FX_API = (
    "https://api.hkma.gov.hk/public/market-data-and-statistics/"
    "monthly-statistical-bulletin/er-ir/er-eeri-daily?pagesize=180"
)

def fetch_json(url):
    req = urllib.request.Request(url, headers={"User-Agent": "HKD-Monitor-Bot/1.0"})
    with urllib.request.urlopen(req, timeout=20) as resp:
        return json.loads(resp.read().decode("utf-8"))

def to_float(val):
    if val is None or val == "":
        return None
    try:
        return float(str(val).replace(",", ""))
    except ValueError:
        return None

def main():
    liq_records = fetch_json(LIQUIDITY_API)["result"]["records"]
    fx_records = fetch_json(FX_API)["result"]["records"]

    # 以日期為 key 建立港滙字典
    fx_map = {}
    for r in fx_records:
        date = r.get("end_of_day")
        if date:
            fx_map[date] = {
                "usd_hkd": to_float(r.get("usd")),
                "twi": to_float(r.get("neeri_2020_trade_wgt")),
            }

    # 合併銀行體系總結餘與匯率
    merged = []
    for r in liq_records:
        date = r.get("end_of_date")
        bal = to_float(r.get("closing_balance"))
        if not date or bal is None:
            continue

        fx = fx_map.get(date, {})
        merged.append({
            "date": date,
            "closing_balance": bal,  # 單位：百萬港元
            "forecast_t1": to_float(r.get("forecast_aggregate_bal_t1")),
            "hibor_1m": to_float(r.get("hibor_fixing_1m")),
            "hibor_on": to_float(r.get("hibor_overnight")),
            "usd_hkd": fx.get("usd_hkd"),
            "twi": fx.get("twi"),
        })

    # 按日期由舊至新排序，方便繪圖
    merged.sort(key=lambda x: x["date"])

    # 填補最近一日可能尚未公佈的匯率（取前一個交易日作顯示）
    last_fx = None
    for row in merged:
        if row["usd_hkd"] is not None:
            last_fx = row["usd_hkd"]
        elif last_fx is not None:
            row["usd_hkd"] = last_fx

    hkt = timezone(timedelta(hours=8))
    output = {
        "updated_at_hkt": datetime.now(hkt).strftime("%Y-%m-%d %H:%M:%S HKT"),
        "records": merged,
    }

    os.makedirs("data", exist_ok=True)
    with open("data/dashboard_data.json", "w", encoding="utf-8") as f:
        json.dump(output, f, ensure_ascii=False, indent=2)

    print(f"Saved {len(merged)} records to data/dashboard_data.json")

if __name__ == "__main__":
    main()
