
import os
import requests
import pandas as pd

TWELVE_API_KEY = os.environ.get("462b3769b87b47e49419df51b07cf367", "462b3769b87b47e49419df51b07cf367")
TELEGRAM_TOKEN = os.environ.get("9230317554:AAF4l6HNuXQ79jezTyKHJghy0J6PDFK0ux0", "9230317554:AAF4l6HNuXQ79jezTyKHJghy0J6PDFK0ux0")
CHAT_ID = os.environ.get("5227445877", "5227445877")

SYMBOL = "XAU/USD"
INTERVAL = "5min"


def send_telegram(message: str) -> None:
    url = f"https://api.telegram.org/bot{TELEGRAM_TOKEN}/sendMessage"
    payload = {
        "chat_id": CHAT_ID,
        "text": message,
        "parse_mode": "HTML",
    }
    resp = requests.post(url, json=payload, timeout=15)
    print("دۆخی تلیگرام:", resp.status_code, resp.text)


def fetch_candles() -> pd.DataFrame:
    url = "https://api.twelvedata.com/time_series"
    params = {
        "symbol": SYMBOL,
        "interval": INTERVAL,
        "outputsize": 120,
        "apikey": TWELVE_API_KEY,
    }
    resp = requests.get(url, params=params, timeout=20)
    data = resp.json()

    if "values" not in data:
        print("وەڵامی API:", data)
        raise RuntimeError("نەتوانرا داتای مۆمەکان وەربگیرێت")

    df = pd.DataFrame(data["values"])
    df["datetime"] = pd.to_datetime(df["datetime"])
    df = df.sort_values("datetime").reset_index(drop=True)

    for col in ["open", "high", "low", "close"]:
        df[col] = df[col].astype(float)

    return df


def add_indicators(df: pd.DataFrame) -> pd.DataFrame:
    df["ema_9"] = df["close"].ewm(span=9, adjust=False).mean()
    df["ema_21"] = df["close"].ewm(span=21, adjust=False).mean()
    df["ema_50"] = df["close"].ewm(span=50, adjust=False).mean()

    delta = df["close"].diff()
    gain = delta.clip(lower=0)
    loss = -delta.clip(upper=0)

    avg_gain = gain.ewm(alpha=1 / 14, min_periods=14, adjust=False).mean()
    avg_loss = loss.ewm(alpha=1 / 14, min_periods=14, adjust=False).mean()

    rs = avg_gain / avg_loss.replace(0, pd.NA)
    df["rsi_14"] = 100 - (100 / (1 + rs))
    df["rsi_14"] = df["rsi_14"].fillna(50)

    return df


def main() -> None:
    df = fetch_candles()
    df = add_indicators(df)

    # بەکارهێنانی مۆمی داخراوی کۆتایی (iloc[-1]) و مۆمی پێشتر (iloc[-2])
    prev = df.iloc[-2]
    curr = df.iloc[-1]

    buy_cross = (prev["ema_9"] <= prev["ema_21"]) and (curr["ema_9"] > curr["ema_21"])
    sell_cross = (prev["ema_9"] >= prev["ema_21"]) and (curr["ema_9"] < curr["ema_21"])

    buy_signal = (
        buy_cross
        and (curr["close"] > curr["ema_50"])
        and (50 <= curr["rsi_14"] <= 70)
    )

    sell_signal = (
        sell_cross
        and (curr["close"] < curr["ema_50"])
        and (30 <= curr["rsi_14"] <= 50)
    )

    if buy_signal:
        msg = (
            f"🟢 <b>سیگناڵی BUY (5m) - {SYMBOL}</b>\n"
            f"نرخی داخستن: <code>{curr['close']:.2f}</code>\n"
            f"EMA 9 / 21: <code>{curr['ema_9']:.2f}</code> / <code>{curr['ema_21']:.2f}</code>\n"
            f"EMA 50: <code>{curr['ema_50']:.2f}</code>\n"
            f"RSI (14): <code>{curr['rsi_14']:.1f}</code>\n"
            f"کات: <code>{curr['datetime']}</code>"
        )
        send_telegram(msg)
    elif sell_signal:
        msg = (
            f"🔴 <b>سیگناڵی SELL (5m) - {SYMBOL}</b>\n"
            f"نرخی داخستن: <code>{curr['close']:.2f}</code>\n"
            f"EMA 9 / 21: <code>{curr['ema_9']:.2f}</code> / <code>{curr['ema_21']:.2f}</code>\n"
            f"EMA 50: <code>{curr['ema_50']:.2f}</code>\n"
            f"RSI (14): <code>{curr['rsi_14']:.1f}</code>\n"
            f"کات: <code>{curr['datetime']}</code>"
        )
        send_telegram(msg)
    else:
        print(
            f"هیچ سیگناڵێک نییە | Close={curr['close']:.2f}, "
            f"EMA9={curr['ema_9']:.2f}, EMA21={curr['ema_21']:.2f}, "
            f"EMA50={curr['ema_50']:.2f}, RSI={curr['rsi_14']:.1f}"
        )


if __name__ == "__main__":
    main()
