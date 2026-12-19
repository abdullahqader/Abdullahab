import json
import os
from datetime import datetime, timezone
import pandas as pd
import requests

TWELVE_API_KEY = os.environ.get("TWELVE_API_KEY", "462b3769b87b47e49419df51b07cf367")
TELEGRAM_TOKEN = os.environ.get("TELEGRAM_TOKEN", "9230317554:AAF4l6HNuXQ79jezTyKHJghy0J6PDFK0ux0")
CHAT_ID = os.environ.get("CHAT_ID", "5227445877")

SYMBOL = "XAU/USD"
INTERVAL = "5min"
STATE_FILE = "last_signal.json"

# کەمترین جووڵەی نرخ بۆ زێڕ لە نێوان دوو مۆمدا (بۆ ڕێگری لە نرخی چەسپاو)
MIN_PRICE_MOVE = 0.25


def is_market_open_utc() -> bool:
    """پشکنینی سەرەتایی کراوەیی بازاڕی فۆرێکس/زێڕ (دووشەممە تا هەینی)."""
    now = datetime.now(timezone.utc)
    weekday = now.weekday()  # 0=Mon ... 4=Fri, 5=Sat, 6=Sun

    if weekday in (5, 6):
        return False
    return True


def load_last_signal() -> dict:
    if os.path.exists(STATE_FILE):
        try:
            with open(STATE_FILE, "r", encoding="utf-8") as f:
                return json.load(f)
        except Exception:
            return {}
    return {}


def save_last_signal(signal_type: str, candle_time: str) -> None:
    try:
        with open(STATE_FILE, "w", encoding="utf-8") as f:
            json.dump(
                {"type": signal_type, "candle_time": candle_time},
                f,
                ensure_ascii=False,
                indent=2,
            )
    except Exception as e:
        print("تێبینی: نەتوانرا فایلی دۆخ پاشەکەوت بکرێت:", e)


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
    if not is_market_open_utc():
        print("بازاڕ داخراوە (کۆتایی هەفتە). هیچ سیگناڵێک نانێردرێت.")
        return

    df = fetch_candles()
    df = add_indicators(df)

    # بەکارهێنانی دوو مۆمی جێگیرتر بۆ کەمکردنەوەی دەنگی مۆمی کراوە
    prev = df.iloc[-3]
    curr = df.iloc[-2]

    price_move = abs(curr["close"] - prev["close"])
    if price_move < MIN_PRICE_MOVE:
        print(
            f"جووڵەی نرخ زۆر کەمە ({price_move:.2f} < {MIN_PRICE_MOVE}). سیگناڵ ڕاگیرا."
        )
        return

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

    candle_time = str(curr["datetime"])
    last = load_last_signal()

    if buy_signal:
        if last.get("type") == "BUY" and last.get("candle_time") == candle_time:
            print("ئەم سیگناڵەی BUY پێشتر نێردراوە.")
            return

        msg = (
            f"🟢 <b>سیگناڵی BUY (5m) - {SYMBOL}</b>\n"
            f"نرخی داخستن: <code>{curr['close']:.2f}</code>\n"
            f"EMA 9 / 21: <code>{curr['ema_9']:.2f}</code> / <code>{curr['ema_21']:.2f}</code>\n"
            f"EMA 50: <code>{curr['ema_50']:.2f}</code>\n"
            f"RSI (14): <code>{curr['rsi_14']:.1f}</code>\n"
            f"کات: <code>{candle_time}</code>"
        )
        send_telegram(msg)
        save_last_signal("BUY", candle_time)

    elif sell_signal:
        if last.get("type") == "SELL" and last.get("candle_time") == candle_time:
            print("ئەم سیگناڵەی SELL پێشتر نێردراوە.")
            return

        msg = (
            f"🔴 <b>سیگناڵی SELL (5m) - {SYMBOL}</b>\n"
            f"نرخی داخستن: <code>{curr['close']:.2f}</code>\n"
            f"EMA 9 / 21: <code>{curr['ema_9']:.2f}</code> / <code>{curr['ema_21']:.2f}</code>\n"
            f"EMA 50: <code>{curr['ema_50']:.2f}</code>\n"
            f"RSI (14): <code>{curr['rsi_14']:.1f}</code>\n"
            f"کات: <code>{candle_time}</code>"
        )
        send_telegram(msg)
        save_last_signal("SELL", candle_time)

    else:
        print(
            f"هیچ سیگناڵێک نییە | Close={curr['close']:.2f}, "
            f"EMA9={curr['ema_9']:.2f}, EMA21={curr['ema_21']:.2f}, "
            f"EMA50={curr['ema_50']:.2f}, RSI={curr['rsi_14']:.1f}"
        )


if __name__ == "__main__":
    main()
