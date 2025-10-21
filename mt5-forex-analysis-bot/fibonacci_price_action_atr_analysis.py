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

def get_forex_data(symbol, timeframe=mt5.TIMEFRAME_H1, bars=100):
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

def calculate_fibonacci_levels(df):
    """
    Розрахунок рівнів Фібоначчі на основі останнього значного руху (swing high/low).
    """
    # Знаходимо останній значний рух (наприклад, за 20 барів)
    lookback = 50
    recent_df = df[-lookback:]
    
    swing_high = recent_df["high"].max()
    swing_low = recent_df["low"].min()
    diff = swing_high - swing_low

    # Рівні Фібоначчі
    fib_levels = {
        "0.0": swing_low,
        "23.6": swing_low + diff * 0.236,
        "38.2": swing_low + diff * 0.382,
        "50.0": swing_low + diff * 0.50,
        "61.8": swing_low + diff * 0.618,
        "100.0": swing_high
    }

    return fib_levels

def calculate_atr(df):
    """
    Розрахунок ATR для TP/SL.
    """
    df["atr"] = (df["high"] - df["low"]).rolling(window=14).mean()
    return df

def detect_price_action(df):
    """
    Виявлення свічкових патернів Price Action (бичачий/ведмежий розворот).
    """
    latest = df.iloc[-1]  # Останній бар
    prev = df.iloc[-2]    # Передостанній бар

    # Бичій розворот (поглинання або молот)
    bullish_reversal = (
        (latest["close"] > latest["open"] and prev["close"] < prev["open"] and
         latest["close"] > prev["open"] and latest["open"] < prev["close"]) or  # Поглинання
        (latest["low"] < prev["low"] and latest["close"] > latest["open"] and
         (latest["high"] - latest["close"]) < (latest["close"] - latest["open"]) * 2)  # Молот
    )

    # Ведмежий розворот (поглинання або падаюча зірка)
    bearish_reversal = (
        (latest["close"] < latest["open"] and prev["close"] > prev["open"] and
         latest["close"] < prev["open"] and latest["open"] > prev["close"]) or  # Поглинання
        (latest["high"] > prev["high"] and latest["close"] < latest["open"] and
         (latest["close"] - latest["low"]) < (latest["open"] - latest["close"]) * 2)  # Падаюча зірка
    )

    return bullish_reversal, bearish_reversal

def generate_signal(df, symbol):
    """
    Генерація сигналів на основі Fibonacci, Price Action і ATR.
    """
    latest = df.iloc[-1]  # Останній бар
    fib_levels = calculate_fibonacci_levels(df)
    bullish_reversal, bearish_reversal = detect_price_action(df)
    atr = latest["atr"]

    # Умови для сигналу "Лонг"
    long_condition = (
        latest["close"] >= fib_levels["23.6"] and latest["close"] <= fib_levels["61.8"] and  # Ціна в зоні відскоку
        bullish_reversal  # Підтвердження бичого розвороту
    )

    # Умови для сигналу "Шорт"
    short_condition = (
        latest["close"] <= fib_levels["61.8"] and latest["close"] >= fib_levels["23.6"] and  # Ціна в зоні відскоку
        bearish_reversal  # Підтвердження ведмежого розвороту
    )

    if long_condition:
        signal = {
            "pair": symbol,
            "time": datetime.now(pytz.UTC).strftime("%Y-%m-%d %H:%M UTC"),
            "entry_price": latest["close"],
            "operation": "Лонг",
            "duration": "Довгостроковий",  # H1 для довшого терміну
            "take_profit": latest["close"] + atr * 2,
            "stop_loss": latest["close"] - atr * 1.2,
            "hedging": "Вимкнено",
            "status": "⏳ Очікує результату",
            "start_time": time.time(),
            "analysis_type": "Fibonacci+PriceAction+ATR (H1)",
            "atr": atr
        }
        return signal
    elif short_condition:
        signal = {
            "pair": symbol,
            "time": datetime.now(pytz.UTC).strftime("%Y-%m-%d %H:%M UTC"),
            "entry_price": latest["close"],
            "operation": "Шорт",
            "duration": "Довгостроковий",
            "take_profit": latest["close"] - atr * 2,
            "stop_loss": latest["close"] + atr * 1.2,
            "hedging": "Вимкнено",
            "status": "⏳ Очікує результату",
            "start_time": time.time(),
            "analysis_type": "Fibonacci+PriceAction+ATR (H1)",
            "atr": atr
        }
        return signal
    else:
        print(f"{symbol} - Сигнал не згенеровано: Close={latest['close']:.4f}, "
              f"Fib_38.2={fib_levels['38.2']:.4f}, Fib_61.8={fib_levels['61.8']:.4f}, "
              f"Bullish_reversal={bullish_reversal}, Bearish_reversal={bearish_reversal}")
        return None

def analyze_symbol(symbol):
    """
    Аналіз одного символу за стратегією Fibonacci + Price Action + ATR.
    """
    df = get_forex_data(symbol)
    if df is None:
        return None
    
    df = calculate_atr(df)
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
    print(f"Аналізую {len(forex_symbols)} символів на H1: {forex_symbols}")
    
    while True:
        for symbol in forex_symbols:
            signal = analyze_symbol(symbol)
            if signal:
                print(f"Згенеровано сигнал для {symbol}: {signal}")
        print(f"Чекаємо 1 годину до наступного аналізу о {datetime.now(pytz.UTC).strftime('%H:%M:%S UTC')}")
        time.sleep(300)  # 1 година у секундах

if __name__ == "__main__":
    main()