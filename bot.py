import requests

# تۆکن و Chat IDـی تلیگرامی خۆت لێرە دابنێ
TELEGRAM_TOKEN = "9230317554:AAF4l6HNuXQ79jezTyKHJghy0J6PDFK0ux0"
CHAT_ID = "5227445877"


def main():
  url = f"https://api.telegram.org/bot{TELEGRAM_TOKEN}/sendMessage"
  payload = {
      "chat_id": CHAT_ID,
      "text": (
          "🟡 <b>تاقیکردنەوەی سەرکەوتوو - XAU/USD</b>\nپەیوەندیی بۆتی زێڕ لە"
          " GitHub Actions بۆ تلیگرام بە ڕێکی کار دەکات."
      ),
      "parse_mode": "HTML",
  }
  res = requests.post(url, json=payload, timeout=20)
  print("دۆخی تلیگرام:", res.status_code)
  print("وەڵامی تلیگرام:", res.text)


if __name__ == "__main__":
  main()
