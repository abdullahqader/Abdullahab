import os
import pandas as pd
import requests

TELEGRAM_TOKEN = os.getenv("TELEGRAM_TOKEN", "9230317554:AAF4l6HNuXQ79jezTyKHJghy0J6PDFK0ux0")
CHAT_ID = os.getenv("CHAT_ID", "5227445877")
API_KEY = os.getenv("TWELVE_API_KEY", "462b3769b87b47e49419df51b07cf367")

SYMBOL = "XAU/USD"
INTERVAL = "5min"

def send_telegram(msg):
    url = f"https://api.telegram.org/bot{TELEGRAM_TOKEN}/sendMessage"
    requests.post(url, json={"chat_id": CHAT_ID, "5227445877": msg}, timeout=15)

def get_candles():
    url = (
        f"https://api.twelvedata.com/time_series"
        f"?symbol={SYMBOL}&interval={INTERVAL}&outputsize=60&apikey={API_KEY}"
    )
    res = requests.get(url, timeout=15).json()
    if "values" not in res:
        print("وەڵامی API:", res)
        return None
    df = pd.DataFrame(res["values"])
    df["close"] = df["close"].astype(float)
    df = df.iloc[::-1].reset_index(drop=True)
    return df

df = get_candles()
if df is not None and len(df) >= 25:
    df["ema9"] = df["close"].ewm(span=9, adjust=False).mean()
    df["ema21"] = df["close"].ewm(span=21, adjust=False).mean()

    prev_9, prev_21 = df["ema9"].iloc[-3], df["ema21"].iloc[-3]
    curr_9, curr_21 = df["ema9"].iloc[-2], df["ema21"].iloc[-2]
    price = df["close"].iloc[-2]

    if prev_9 <= prev_21 and curr_9 > curr_21:
        send_telegram(
            f"🟢 سیگناڵی BUY (5m)\n"
            f"جووت: {SYMBOL}\n"
            f"نرخ: {price}\n"
            f"بڕۆکەر: JustMarkets"
        )
        print("سیگناڵی BUY نێردرا.")
    elif prev_9 >= prev_21 and curr_9 < curr_21:
        send_telegram(
            f"🔴 سیگناڵی SELL (5m)\n"
            f"جووت: {SYMBOL}\n"
            f"نرخ: {price}\n"
            f"بڕۆکەر: JustMarkets"
        )
        print("سیگناڵی SELL نێردرا.")
    else:
        print("هیچ یەکتربڕینێکی نوێ لە تایم فرێمی 5min نییە.")
