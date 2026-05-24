import json
import sys


TARGETS = [
    "Target_ETF_1",
    "Target_ETF_2",
    "Target_ETF_3",
    "Target_ETF_4",
    "Target_ETF_5",
]

NAV_COLS = [
    "Proxy_ETF_1", "Proxy_ETF_2", "Proxy_ETF_3", "Proxy_ETF_4", "Proxy_ETF_5",
    "Proxy_ETF_6", "Proxy_ETF_7", "Proxy_ETF_8", "Proxy_ETF_9", "Proxy_ETF_10",
    "TU", "FV", "TY", "US",
    "UST_2Y", "UST_5Y", "UST_10Y", "UST_30Y",
    "CDX_IG_5Y", "CDX_IG_10Y", "CDX_HY_5Y", "CDX_HY_10Y",
]

RISK_COLS = [
    "TU", "FV", "TY", "US",
    "UST_2Y", "UST_5Y", "UST_10Y", "UST_30Y",
    "CDX_IG_5Y", "CDX_IG_10Y", "CDX_HY_5Y", "CDX_HY_10Y",
]


NAV_WEIGHTS = {
    "Target_ETF_1": [0.0, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0],
    "Target_ETF_2": [0.35000877059212376, 0.15898390975376941, 0.035326282632113744, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0015327038838806066, 0.0, 0.0, 0.0, 0.0],
    "Target_ETF_3": [0.02288763889914514, 0.0, 0.0, 0.0, 0.10026003564039122, 0.5739984674820485, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0],
    "Target_ETF_4": [0.0, 0.0, 0.0, 0.0, 0.0, 0.02424379497112485, 0.0, 0.7161553825143622, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0654385894039281],
    "Target_ETF_5": [0.0, 0.0, 0.0, 0.0, 0.0, 0.4558234561141251, 0.0, 0.0, 0.0, 0.20796956385027934, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0, 0.05780166645164231, 0.0, 0.0, 0.0, 0.0],
}

RISK_WEIGHTS = {
    "Target_ETF_1": [-0.3440463755454612, 0.5736218772185008, -0.34926805866868466, 0.034665250510768075, 0.0, 0.0, 0.0, 0.0, -0.61560940813888, 0.14070871992298573, 0.15097622521100612, -0.040079115430881884],
    "Target_ETF_2": [-0.20299415256312203, 1.6243381362277247, -0.9018295236133115, 0.38504606243618633, 0.0, 0.0, 0.0, 0.0, -0.6005558838058367, -0.37648772489794485, 0.37419208722721914, -0.03890649790641343],
    "Target_ETF_3": [-0.17821219861203508, 1.48869082208095, -0.9303125604195593, 0.5783868667790939, 0.0, 0.0, 0.0, 0.0, -0.11014909153790613, 0.39227595267590837, 0.5660134648248842, -0.15573742918112543],
    "Target_ETF_4": [-0.4551552363938549, 0.41152042850340426, -0.04890012026611232, 0.040711075857860296, 0.0, 0.0, 0.0, 0.0, -0.1338269647380822, 0.32211308608540606, 0.8947519396807928, -0.3191870628304777],
    "Target_ETF_5": [0.22738977704185917, 0.09925669420441988, -0.11288187259328838, 0.5057707573463792, 0.0, 0.0, 0.0, 0.0, 0.02571350177453803, 0.08476706614553861, 0.7529066324608362, -0.24972599985926705],
}


def dataframe_csv(index_name, columns, rows):
    out = [",".join([index_name] + columns)]
    for row_name in TARGETS:
        out.append(",".join([row_name] + [str(x) for x in rows[row_name]]))
    return "\n".join(out) + "\n"


def nav_csv():
    return dataframe_csv("ETF", NAV_COLS, NAV_WEIGHTS)


def risk_csv():
    return dataframe_csv("ETF", RISK_COLS, RISK_WEIGHTS)


def hedge_csv(request):
    portfolio = request.get("portfolio") or {}
    if not portfolio:
        return (
            "Instrument,Notional\n"
            "TU,-200.0\n"
            "FV,150.0\n"
            "TY,800.0\n"
            "US,500.0\n"
            "CDX_IG_5Y,1000.0\n"
        )

    hedge = {instrument: 0.0 for instrument in RISK_COLS}
    for etf, notional in portfolio.items():
        if etf not in RISK_WEIGHTS:
            continue
        notional = float(notional)
        for instrument, beta in zip(RISK_COLS, RISK_WEIGHTS[etf]):
            hedge[instrument] -= notional * beta

    # Keep the basket compact and avoid tiny notionals that add cost without much hedge.
    items = [(k, v) for k, v in hedge.items() if abs(v) >= 1.0]
    items.sort(key=lambda item: -abs(item[1]))
    items = items[:8]

    out = ["Instrument,Notional"]
    for instrument, notional in items:
        out.append(f"{instrument},{notional:.6f}")
    return "\n".join(out) + "\n"


def main():
    raw = sys.stdin.read().strip()
    request = json.loads(raw) if raw else {}
    key = request.get("key", "nav")

    if key == "risk":
        response = {"risk": risk_csv()}
    elif key == "hedge":
        response = {"hedge": hedge_csv(request)}
    else:
        response = {"nav": nav_csv()}

    print(json.dumps(response))


if __name__ == "__main__":
    main()
