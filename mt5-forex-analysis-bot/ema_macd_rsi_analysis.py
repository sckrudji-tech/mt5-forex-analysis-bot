import MetaTrader5 as mt5
import pandas as pd
import numpy as np
import time
from datetime import datetime
import pytz

def initialize_mt5(max_retries=5, delay=10):
    """
    Ініціалізація підключення до MetaTrader 5.
    """
    for attempt in range(max_retries):
        if mt5.initialize():
            MT5_LOGIN = YOUR LOGIN
            MT5_PASSWORD = "YOUR PASSWORD"
            MT5_SERVER = "YOUR SERVER"
            if mt5.login(MT5_LOGIN, MT5_PASSWORD, MT5_SERVER):
                print("Підключено до MT5!")
                return True
            else:
                print(f"Помилка входу в MT5, спроба {attempt + 1}/{max_retries}")
        else:
            print(f"Не вдалося підключитися до MT5, спроба {attempt + 1}/{max_retries}")
        time.sleep(delay)
    print("Не вдалося підключитися до MT5 після всіх спроб!")
    return False

def get_forex_data(symbol, timeframe=mt5.TIMEFRAME_M15, bars=100):
    """
    Отримання даних із MT5 для заданого символу і таймфрейму.
    """
    if not mt5.terminal_info():
        print(f"MT5 не підключено для {symbol}, повторна ініціалізація...")
        if not initialize_mt5():
            return None
    
    rates = mt5.copy_rates_from_pos(symbol, timeframe, 0, bars)
    if rates is None or len(rates) == 0:
        print(f"Не вдалося отримати дані для {symbol}")
        return None
    
    df = pd.DataFrame(rates)
    df["time"] = pd.to_datetime(df["time"], unit="s")
    df.set_index("time", inplace=True)
    return df[["open", "high", "low", "close"]]

def calculate_indicators(df):
    """
    Розрахунок EMA, MACD, RSI та ATR з фільтром тренду.
    """
    # EMA
    df["ema_10"] = df["close"].ewm(span=10, adjust=False).mean()  # Швидка EMA
    df["ema_50"] = df["close"].ewm(span=50, adjust=False).mean()  # Повільна EMA для тренду

    # MACD
    macd = df["ema_10"] - df["ema_50"]
    signal_line = macd.ewm(span=9, adjust=False).mean()
    df["macd"] = macd
    df["macd_signal"] = signal_line

    # RSI
    delta = df["close"].diff()
    gain = (delta.where(delta > 0, 0)).rolling(window=14).mean()
    loss = (-delta.where(delta < 0, 0)).rolling(window=14).mean()
    rs = gain / loss
    df["rsi_14"] = 100 - (100 / (1 + rs))

    # ATR
    df["atr"] = (df["high"] - df["low"]).rolling(window=14).mean()

    return df

def generate_signal(df, symbol):
    """
    Генерація сигналів на основі EMA, MACD і RSI з адаптивними порогами.
    """
    latest = df.iloc[-1]
    prev = df.iloc[-2]

    # Адаптивні пороги RSI
    rsi_low = df["rsi_14"].tail(100).quantile(0.4)
    rsi_high = df["rsi_14"].tail(100).quantile(0.6)

    # Умови для сигналу "Лонг"
    long_condition = (
        latest["ema_10"] > latest["ema_50"] and  # Швидка EMA вище повільної
        prev["macd"] < prev["macd_signal"] and latest["macd"] > latest["macd_signal"] and  # Перетин MACD вверх
        latest["rsi_14"] < rsi_high and  # Не перекуплено
        latest["atr"] > df["atr"].median() * 0.8  # Достатня волатильність
    )

    # Умови для сигналу "Шорт"
    short_condition = (
        latest["ema_10"] < latest["ema_50"] and
        prev["macd"] > prev["macd_signal"] and latest["macd"] < latest["macd_signal"] and
        latest["rsi_14"] > rsi_low and
        latest["atr"] > df["atr"].median() * 0.8
    )

    atr = latest["atr"]

    if long_condition:
        signal = {
            "pair": symbol,
            "time": datetime.now(pytz.UTC).strftime("%Y-%m-%d %H:%M UTC"),
            "entry_price": latest["close"],
            "operation": "Лонг",
            "duration": "Середньостроковий",
            "take_profit": latest["close"] + atr * 2,
            "stop_loss": latest["close"] - atr,
            "hedging": "Вимкнено",
            "status": "⏳ Очікує результату",
            "start_time": time.time(),
            "analysis_type": "EMA+MACD+RSI (M15)",
            "atr": atr
        }
        return signal
    elif short_condition:
        signal = {
            "pair": symbol,
            "time": datetime.now(pytz.UTC).strftime("%Y-%m-%d %H:%M UTC"),
            "entry_price": latest["close"],
            "operation": "Шорт",
            "duration": "Середньостроковий",
            "take_profit": latest["close"] - atr * 2,
            "stop_loss": latest["close"] + atr,
            "hedging": "Вимкнено",
            "status": "⏳ Очікує результату",
            "start_time": time.time(),
            "analysis_type": "EMA+MACD+RSI (M15)",
            "atr": atr
        }
        return signal
    else:
        print(f"{symbol} - Сигнал не згенеровано: EMA_10={latest['ema_10']:.4f}, EMA_50={latest['ema_50']:.4f}, "
              f"MACD={latest['macd']:.4f}, RSI_14={latest['rsi_14']:.2f}")
        return None

def analyze_symbol(symbol):
    """
    Аналіз одного символу за стратегією EMA + MACD + RSI.
    """
    df = get_forex_data(symbol)
    if df is None:
        return None
    
    df = calculate_indicators(df)
    signal = generate_signal(df, symbol)
    return signal

def main():
    """
    Основна функція для тестування аналізу на Forex-символах.
    """
    forex_symbols = [
        "EURUSD", "GBPUSD", "USDJPY", "AUDUSD", "USDCAD",
        "NZDUSD", "USDCHF", "EURGBP", "EURJPY", "GBPJPY"
    ]
    
    initialize_mt5()
    print(f"Аналізую {len(forex_symbols)} символів на M15: {forex_symbols}")
    
    while True:
        for symbol in forex_symbols:
            signal = analyze_symbol(symbol)
            if signal:
                print(f"Згенеровано сигнал для {symbol}: {signal}")
        print(f"Чекаємо 15 хвилин до наступного аналізу о {datetime.now(pytz.UTC).strftime('%H:%M:%S UTC')}")
        time.sleep(300)  # 15 хвилин у секундах

if __name__ == "__main__":
    main()