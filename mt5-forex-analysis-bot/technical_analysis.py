import MetaTrader5 as mt5
import pandas as pd
import talib
import asyncio
import time

MT5_LOGIN = YOUR LOGIN
MT5_PASSWORD = "YOUR PASSWORD"
MT5_SERVER = "YOUR SERVER"

def initialize_mt5(max_retries=5, delay=10):
    for attempt in range(max_retries):
        if mt5.initialize():
            if mt5.login(MT5_LOGIN, MT5_PASSWORD, MT5_SERVER):
                print("Підключено до MT5!")
                return True
            else:
                print(f"Помилка входу в MT5, спроба {attempt + 1}/{max_retries}")
        else:
            print(f"Не вдалося підключитися до MT5, спроба {attempt + 1}/{max_retries}")
        time.sleep(delay)
    print("Не вдалося підключитися до MT5 після всіх спроб!")
    quit()

async def get_forex_data(symbol):
    if not mt5.terminal_info():
        print(f"MT5 не підключено для {symbol}, повторна ініціалізація...")
        initialize_mt5()
    rates = mt5.copy_rates_from_pos(symbol, mt5.TIMEFRAME_M15, 0, 100)
    if rates is None or len(rates) < 100:
        print(f"Немає даних для {symbol}, rates: {rates}")
        return None
    df = pd.DataFrame(rates)
    df["time"] = pd.to_datetime(df["time"], unit="s")
    df = df[["time", "open", "high", "low", "close", "tick_volume"]]
    return df

def technical_analysis(df):
    df["EMA_10"] = talib.EMA(df["close"], timeperiod=10)
    df["EMA_50"] = talib.EMA(df["close"], timeperiod=50)
    df["RSI_14"] = talib.RSI(df["close"], timeperiod=14)
    df["ATR"] = talib.ATR(df["high"], df["low"], df["close"], timeperiod=14)
    df["Hammer"] = talib.CDLHAMMER(df["open"], df["high"], df["low"], df["close"])
    df["Engulfing"] = talib.CDLENGULFING(df["open"], df["high"], df["low"], df["close"])
    return df

async def generate_signal(df, news_analysis, symbol):
    df = await get_forex_data(symbol)  # Залишаємо M5, але рекомендую M15
    if df is None:
        return None
    df = technical_analysis(df)
    
    latest = df.iloc[-1]
    prev = df.iloc[-2]

    ema_10 = latest["EMA_10"]
    ema_50 = latest["EMA_50"]
    rsi_14 = latest["RSI_14"]
    atr = latest["ATR"]
    hammer = latest["Hammer"]
    engulfing = latest["Engulfing"]

    # Адаптивні пороги
    rsi_low = df["RSI_14"].tail(100).quantile(0.4)
    rsi_high = df["RSI_14"].tail(100).quantile(0.6)

    # Перевірка волатильності
    atr_median = df["ATR"].median()
    if atr < atr_median * 0.3 or atr > atr_median * 2.5:
        print(f"{symbol} - Волатильність поза межами (ATR: {atr:.4f}, медіана: {atr_median:.4f})")
        return None

    # Логіка сигналу
    long_condition = (
        ema_10 > ema_50 and
        rsi_14 < rsi_high and
        (hammer > 0 or engulfing > 0)
    )
    short_condition = (
        ema_10 < ema_50 and
        rsi_14 > rsi_low and
        engulfing < 0
    )

    if long_condition:
        return {
            "pair": symbol,
            "time": pd.Timestamp.now().strftime("%Y-%m-%d %H:%M UTC"),
            "entry_price": latest["close"],
            "operation": "Лонг",
            "duration": "Короткостроковий",
            "take_profit": latest["close"] + atr * 2,
            "stop_loss": latest["close"] - atr,
            "hedging": "Увімкнено",
            "status": "⏳ Очікує результату",
            "start_time": time.time()
        }
    elif short_condition:
        return {
            "pair": symbol,
            "time": pd.Timestamp.now().strftime("%Y-%m-%d %H:%M UTC"),
            "entry_price": latest["close"],
            "operation": "Шорт",
            "duration": "Короткостроковий",
            "take_profit": latest["close"] - atr * 2,
            "stop_loss": latest["close"] + atr,
            "hedging": "Увімкнено",
            "status": "⏳ Очікує результату",
            "start_time": time.time()
        }
    return None

    # Спрощені пороги для RSI і Stochastic
    rsi_low, rsi_high = 45, 55  # Фіксовані пороги замість квартилів
    stoch_low, stoch_high = 25, 75

    signal = None
    signal_source = "технічний аналіз"

    # Логіка сигналу з фільтром тренду через SMA_50
    if latest_close > sma_50:  # Висхідний тренд
        if rsi_14 < rsi_low and stoch_k < stoch_low and macd > macd_signal and latest_close > vwap and latest_close < bb_upper and adx > 15:  # Знижено поріг ADX до 20
            if hammer > 0 or doji > 0:  # Підтвердження Hammer або Doji
                signal = "Лонг"
            else:
                print(f"{symbol} - Немає підтвердження Hammer/Doji для Лонг")
        else:
            print(f"{symbol} - Умови для Лонг не виконані: RSI_14={rsi_14:.2f}, Stoch_k={stoch_k:.2f}, ADX={adx:.2f}")
    elif latest_close < sma_50:  # Низхідний тренд
        if rsi_14 > rsi_high and stoch_k > stoch_high and macd < macd_signal and latest_close < vwap and latest_close > bb_lower and adx > 15:
            signal = "Шорт"
        else:
            print(f"{symbol} - Умови для Шорт не виконані: RSI_14={rsi_14:.2f}, Stoch_k={stoch_k:.2f}, ADX={adx:.2f}")

    if signal is None:
        return None

    # Оптимізовані стоп-лосс і тейк-профіт
    entry_price = latest_close
    take_profit = entry_price + atr * 2 if signal == "Лонг" else entry_price - atr * 2  # Збільшено до ATR * 3
    stop_loss = entry_price - atr * 1.2 if signal == "Лонг" else entry_price + atr * 1.2  # Збільшено до ATR * 1.5
    duration = "Короткостроковий"
    print(f"{symbol} - Сигнал: {signal} на основі {signal_source}")

    return {
        "pair": symbol,
        "time": pd.Timestamp.now().strftime("%Y-%m-%d %H:%M UTC"),
        "entry_price": entry_price,
        "operation": signal,
        "duration": "Короткостроковий",
        "take_profit": take_profit,
        "stop_loss": stop_loss,
        "hedging": "Увімкнено",
        "status": "⏳ Очікує результату",
        "start_time": time.time()
    }

def get_dynamic_interval(df, news_analysis):
    if df is not None:
        df = technical_analysis(df)
    atr_median = df["ATR"].median() if df is not None and "ATR" in df.columns else 0
    has_any_news = len(news_analysis) > 0
    if has_any_news:
        return 900
    if df["ATR"].iloc[-1] < atr_median * 0.5:
        return 900
    return 900

async def check_volatility(symbols):
    tasks = [get_forex_data(symbol) for symbol in symbols]
    dfs = await asyncio.gather(*tasks)
    atr_values = [technical_analysis(df)["ATR"].iloc[-1] if df is not None else 0 for df in dfs]
    atr_median = pd.Series(atr_values).median()
    return atr_median