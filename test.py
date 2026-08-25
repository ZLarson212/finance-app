import sqlite3

conn = sqlite3.connect("app.db")
cursor = conn.cursor()

cursor.execute("SELECT * FROM saved_selections")
print(cursor.fetchall())

conn.close()


# import yfinance as yf
# import pandas as pd

# msft = yf.Ticker('MSFT')

# # Get the latest price
# latest_price = round(msft.fast_info.last_price, 2)
# print(latest_price)

# ticks = yf.Tickers(['AAPL', 'MSFT', 'GOOG'])
# prices = {ticker: round(ticks.tickers[ticker].history(period="1d")["Close"].iloc[-1], 2) for ticker in ticks.tickers}
# print(prices)
# print(prices['AAPL'])

# change = [0.265718,
# 0.272535,
# -0.108898,
# 0.045248,
# 0.154788,
# 0.319538,
# 0.121229,
# -0.072473,
# 0.100101]

# neg = [c for c in change if c < 0]
# neg_fit = [n/2 + 0.5 for n in neg] if neg else []
# neg_norm = [((n - min(neg)) / (max(neg) - min(neg))) for n in neg_fit] if len(neg)>1 else []
# print(neg)
# print(neg_fit)

# pos = [c for c in change if c >= 0]
# pos_norm = [((p) / (max(pos))) for p in pos] if len(pos)>1 else []
# pos_fit = [p/2 + 0.5 for p in pos_norm] if pos else []
# print(pos)
# print(pos_norm)
# print(pos_fit)

# print(sorted(neg_fit+pos_fit))
