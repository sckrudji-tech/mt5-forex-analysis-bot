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

def get_forex_data(symbol, timeframe=mt5.TIMEFRAME_M30, bars=100):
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
    Розрахунок Bollinger Bands, RSI та ATR для DataFrame з додаванням EMA для тренду.
    """
    # Bollinger Bands (20 періодів, 2 стандартних відхилення)
    df["sma_20"] = df["close"].rolling(window=20).mean()
    df["std_20"] = df["close"].rolling(window=20).std()
    df["bb_upper"] = df["sma_20"] + 2 * df["std_20"]
    df["bb_lower"] = df["sma_20"] - 2 * df["std_20"]

    # RSI (14 періодів)
    delta = df["close"].diff()
    gain = (delta.where(delta > 0, 0)).rolling(window=14).mean()
    loss = (-delta.where(delta < 0, 0)).rolling(window=14).mean()
    rs = gain / loss
    df["rsi_14"] = 100 - (100 / (1 + rs))

    # ATR для TP/SL
    df["atr"] = (df["high"] - df["low"]).rolling(window=14).mean()

    # EMA 50 для фільтру тренду
    df["ema_50"] = df["close"].ewm(span=50, adjust=False).mean()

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
    Генерація сигналів на основі Bollinger Bands, RSI і Price Action з фільтром тренду.
    """
    latest = df.iloc[-1]  # Останній бар
    prev = df.iloc[-2]    # Передостанній бар

    bullish_reversal, bearish_reversal = detect_price_action(df)

    # Адаптивні пороги RSI на основі останніх 100 барів
    rsi_low = df["rsi_14"].tail(100).quantile(0.40)  # Було 30
    rsi_high = df["rsi_14"].tail(100).quantile(0.60)  # Було 70

    # Умови для сигналу "Лонг"
    long_condition = (
        latest["close"] <= latest["bb_lower"] and  # Ціна торкається або нижче нижньої смуги
        latest["rsi_14"] < rsi_low and  # RSI у зоні перепроданості (адаптивно)
        bullish_reversal and  # Підтвердження бичого розвороту
        latest["close"] > latest["ema_50"]  # Тільки у висхідному тренді
    )

    # Умови для сигналу "Шорт"
    short_condition = (
        latest["close"] >= latest["bb_upper"] and  # Ціна торкається або вище верхньої смуги
        latest["rsi_14"] > rsi_high and  # RSI у зоні перекупленості (адаптивно)
        bearish_reversal and  # Підтвердження ведмежого розвороту
        latest["close"] < latest["ema_50"]  # Тільки у низхідному тренді
    )

    atr = latest["atr"]  # ATR для TP/SL

    if long_condition:
        signal = {
            "pair": symbol,
            "time": datetime.now(pytz.UTC).strftime("%Y-%m-%d %H:%M UTC"),
            "entry_price": latest["close"],
            "operation": "Лонг",
            "duration": "Середньостроковий",
            "take_profit": latest["close"] + atr * 2.5,  # Збільшено для кращого співвідношення
            "stop_loss": latest["close"] - atr,  # Зменшено для захисту
            "hedging": "Вимкнено",
            "status": "⏳ Очікує результату",
            "start_time": time.time(),
            "analysis_type": "BB+RSI+PriceAction (M30)",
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
            "take_profit": latest["close"] - atr * 2.5,
            "stop_loss": latest["close"] + atr,
            "hedging": "Вимкнено",
            "status": "⏳ Очікує результату",
            "start_time": time.time(),
            "analysis_type": "BB+RSI+PriceAction (M30)",
            "atr": atr
        }
        return signal
    else:
        print(f"{symbol} - Сигнал не згенеровано: BB_upper={latest['bb_upper']:.4f}, BB_lower={latest['bb_lower']:.4f}, "
              f"Close={latest['close']:.4f}, RSI_14={latest['rsi_14']:.2f}, EMA_50={latest['ema_50']:.4f}")
        return None

def analyze_symbol(symbol):
    """
    Аналіз одного символу за стратегією Bollinger Bands + RSI + Price Action.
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
    print(f"Аналізую {len(forex_symbols)} символів на M30: {forex_symbols}")
    
    while True:
        for symbol in forex_symbols:
            signal = analyze_symbol(symbol)
            if signal:
                print(f"Згенеровано сигнал для {symbol}: {signal}")
        print(f"Чекаємо 30 хвилин до наступного аналізу о {datetime.now(pytz.UTC).strftime('%H:%M:%S UTC')}")
        time.sleep(300)  # 30 хвилин у секундах

if __name__ == "__main__":
    main()