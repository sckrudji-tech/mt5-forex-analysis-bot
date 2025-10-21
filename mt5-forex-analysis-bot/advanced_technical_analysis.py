import MetaTrader5 as mt5
import pandas as pd
import talib
import asyncio
import time
import numpy as np

# Конфігурація множників TP і SL для кожної пари та ринкових умов
DEFAULT_CONFIG = {
    "trending": {"tp_multiplier": 3.0, "sl_multiplier": 2.3},
    "range": {"tp_multiplier": 2.3, "sl_multiplier": 1.5},
    "breakout": {"tp_multiplier": 3.0, "sl_multiplier": 2.3},
}

PAIR_CONFIG = {
    "XAUUSD": {
        "trending": {"tp_multiplier": 3.0, "sl_multiplier": 2.5},
        "range": {"tp_multiplier": 3.0, "sl_multiplier": 2.5},
        "breakout": {"tp_multiplier": 3.0, "sl_multiplier": 2.5},
    },
    "USDJPY": {
        "trending": {"tp_multiplier": 2.3, "sl_multiplier": 2.5},
        "range": {"tp_multiplier": 2.3, "sl_multiplier": 2.5},
        "breakout": {"tp_multiplier": 2.3, "sl_multiplier": 2.5},
    },
    "AUDUSD": {
        "trending": {"tp_multiplier": 2.5, "sl_multiplier": 2.0},
        "range": {"tp_multiplier": 2.5, "sl_multiplier": 2.0},
        "breakout": {"tp_multiplier": 2.5, "sl_multiplier": 2.0},
    },
    "USDCHF": {
        "trending": {"tp_multiplier": 3.0, "sl_multiplier": 2.5},
        "range": {"tp_multiplier": 3.0, "sl_multiplier": 2.5},
        "breakout": {"tp_multiplier": 3.0, "sl_multiplier": 2.5},
    },
    "EURJPY": {
        "trending": {"tp_multiplier": 2.8, "sl_multiplier": 2.3},
        "range": {"tp_multiplier": 2.3, "sl_multiplier": 1.8},
        "breakout": {"tp_multiplier": 2.8, "sl_multiplier": 2.3},
    },
    "GBPJPY": {
        "trending": {"tp_multiplier": 3.0, "sl_multiplier": 2.5},
        "range": {"tp_multiplier": 2.5, "sl_multiplier": 2.0},
        "breakout": {"tp_multiplier": 3.0, "sl_multiplier": 2.5},
    },
    
    # Додайте інші пари тут з індивідуальними налаштуваннями множників
    # Наприклад: "USDJPY": {"trending": {"tp_multiplier": 2.8, "sl_multiplier": 2.0}, ...}
}

async def get_forex_data(symbol, timeframe=mt5.TIMEFRAME_M5, bars=100):
    if not mt5.terminal_info():
        print(f"MT5 не підключено для {symbol}, повторна ініціалізація...")
        initialize_mt5()
    rates = mt5.copy_rates_from_pos(symbol, timeframe, 0, bars)
    if rates is None or len(rates) < bars:
        print(f"Немає даних для {symbol}, rates: {rates}")
        return None
    df = pd.DataFrame(rates)
    df["time"] = pd.to_datetime(df["time"], unit="s")
    df = df[["time", "open", "high", "low", "close", "tick_volume"]]
    return df

def initialize_mt5(max_retries=5, delay=10):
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
    quit()

def advanced_technical_analysis(df):
    """Покращений технічний аналіз із додатковими індикаторами."""
    # Базові трендові індикатори
    df["SMA_20"] = talib.SMA(df["close"], timeperiod=20)
    df["EMA_20"] = talib.EMA(df["close"], timeperiod=20)
    df["EMA_50"] = talib.EMA(df["close"], timeperiod=50)
    df["IchimokuTenkan"] = (talib.MAX(df["high"], timeperiod=9) + talib.MIN(df["low"], timeperiod=9)) / 2
    df["IchimokuKijun"] = (talib.MAX(df["high"], timeperiod=26) + talib.MIN(df["low"], timeperiod=26)) / 2

    # Імпульсні індикатори
    df["RSI_14"] = talib.RSI(df["close"], timeperiod=14)
    df["MACD"], df["MACD_signal"], df["MACD_hist"] = talib.MACD(df["close"], fastperiod=12, slowperiod=26, signalperiod=9)
    df["Stoch_k"], df["Stoch_d"] = talib.STOCH(df["high"], df["low"], df["close"], fastk_period=14, slowk_period=3, slowd_period=3)
    df["Momentum"] = talib.MOM(df["close"], timeperiod=10)

    # Волатильність і тренд
    df["ADX"] = talib.ADX(df["high"], df["low"], df["close"], timeperiod=14)
    df["ATR"] = talib.ATR(df["high"], df["low"], df["close"], timeperiod=14)
    df["BB_upper"], df["BB_middle"], df["BB_lower"] = talib.BBANDS(df["close"], timeperiod=20, nbdevup=2, nbdevdn=2)
    df["Volatility"] = df["close"].pct_change().rolling(window=20).std() * np.sqrt(252)

    # Обсяги
    typical_price = (df["high"] + df["low"] + df["close"]) / 3
    df["VWAP"] = (typical_price * df["tick_volume"]).cumsum() / df["tick_volume"].cumsum()
    df["OBV"] = talib.OBV(df["close"], df["tick_volume"])

    # Свічкові патерни
    df["Hammer"] = talib.CDLHAMMER(df["open"], df["high"], df["low"], df["close"])
    df["Doji"] = talib.CDLDOJI(df["open"], df["high"], df["low"], df["close"])
    df["Engulfing"] = talib.CDLENGULFING(df["open"], df["high"], df["low"], df["close"])
    df["MorningStar"] = talib.CDLMORNINGSTAR(df["open"], df["high"], df["low"], df["close"])

    return df

async def generate_advanced_signal(df, news_analysis, symbol):
    """Генерація сигналів із просунутого аналізу."""
    # Отримуємо дані з кількох таймфреймів
    df_m15 = await get_forex_data(symbol, mt5.TIMEFRAME_M15, 100)
    df_h1 = await get_forex_data(symbol, mt5.TIMEFRAME_H1, 100)
    if df_m15 is not None:
        df_m15 = advanced_technical_analysis(df_m15)   
    if df_h1 is not None:
        df_h1 = advanced_technical_analysis(df_h1)

    # Останні значення
    latest_close = df["close"].iloc[-1]
    ema_20 = df["EMA_20"].iloc[-1]
    ema_50 = df["EMA_50"].iloc[-1]
    rsi_14 = df["RSI_14"].iloc[-1]
    macd = df["MACD"].iloc[-1]
    macd_signal = df["MACD_signal"].iloc[-1]
    macd_hist = df["MACD_hist"].iloc[-1]
    adx = df["ADX"].iloc[-1]
    atr = df["ATR"].iloc[-1]
    bb_upper = df["BB_upper"].iloc[-1]
    bb_lower = df["BB_lower"].iloc[-1]
    stoch_k = df["Stoch_k"].iloc[-1]
    momentum = df["Momentum"].iloc[-1]
    obv = df["OBV"].iloc[-1]
    volatility = df["Volatility"].iloc[-1]
    hammer = df["Hammer"].iloc[-1]
    doji = df["Doji"].iloc[-1]
    engulfing = df["Engulfing"].iloc[-1]
    morning_star = df["MorningStar"].iloc[-1]

    # Перевірка волатильності
    atr_median = df["ATR"].median()
    if atr < atr_median * 0.5 or atr > atr_median * 2:
        print(f"{symbol} - Волатильність поза межами (ATR: {atr:.4f}, медіана: {atr_median:.4f}), сигнал пропущено")
        return None

    # Аналіз новин
    base_currency = symbol[:3]
    quote_currency = symbol[3:]
    news_impact = {"base": {"effect": "нейтральний", "score": 0}, "quote": {"effect": "нейтральний", "score": 0}}
    for news in news_analysis:
        if news["currency"] == base_currency:
            news_impact["base"] = {"effect": news["effect"], "score": news["score"]}
        if news["currency"] == quote_currency:
            news_impact["quote"] = {"effect": news["effect"], "score": news["score"]}

    base_score = news_impact["base"]["score"]
    quote_score = news_impact["quote"]["score"]
    signal_source = "просунутий теханаліз"
    signal = None

    # Адаптивні пороги
    rsi_low, rsi_high = df["RSI_14"].tail(100).quantile(0.3), df["RSI_14"].tail(100).quantile(0.7)
    stoch_low, stoch_high = 20, 80
    volatility_threshold = df["Volatility"].median()

    # Визначення ринкових умов
    is_trending = adx > 25 and (ema_20 > ema_50 or ema_20 < ema_50)
    is_range = adx < 20 and volatility < volatility_threshold
    is_breakout = volatility > volatility_threshold * 1.5 and (abs(latest_close - bb_upper) < atr or abs(latest_close - bb_lower) < atr)

    print(f"{symbol} - Ринкові умови: Тренд={is_trending}, Боковик={is_range}, Прорив={is_breakout}")

    # Логіка сигналів
    if abs(base_score) > 0.7 or abs(quote_score) > 0.7:
        if base_score > 0.7 and quote_score < -0.7:
            signal = "Лонг"
            signal_source = "новини"
        elif base_score < -0.7 and quote_score > 0.7:
            signal = "Шорт"
            signal_source = "новини"
    elif is_trending:
        if ema_20 > ema_50 and macd > macd_signal and macd_hist > 0 and rsi_14 > rsi_low and momentum > 0:
            if df_h1 is not None and df_h1["EMA_20"].iloc[-1] > df_h1["EMA_50"].iloc[-1]:
                signal = "Лонг"
        elif ema_20 < ema_50 and macd < macd_signal and macd_hist < 0 and rsi_14 < rsi_high and momentum < 0:
            if df_h1 is not None and df_h1["EMA_20"].iloc[-1] < df_h1["EMA_50"].iloc[-1]:
                signal = "Шорт"
    elif is_range:
        if rsi_14 < rsi_low and stoch_k < stoch_low and latest_close > bb_lower and (hammer > 0 or engulfing > 0 or morning_star > 0):
            if df_m15 is not None and df_m15["RSI_14"].iloc[-1] < df_m15["RSI_14"].tail(100).quantile(0.3):
                signal = "Лонг"
        elif rsi_14 > rsi_high and stoch_k > stoch_high and latest_close < bb_upper and engulfing < 0:
            if df_m15 is not None and df_m15["RSI_14"].iloc[-1] > df_m15["RSI_14"].tail(100).quantile(0.7):
                signal = "Шорт"
    elif is_breakout:
        if latest_close > bb_upper and momentum > 0 and obv > obv.shift(1).iloc[-1]:
            signal = "Лонг"
        elif latest_close < bb_lower and momentum < 0 and obv < obv.shift(1).iloc[-1]:
            signal = "Шорт"

    if signal is None:
        print(f"{symbol} - Сигнал не згенеровано (просунутий аналіз)")
        return None

    # Визначення умови ринку для конфігурації
    condition = None
    if is_trending:
        condition = "trending"
    elif is_range:
        condition = "range"
    elif is_breakout:
        condition = "breakout"

    if condition is None:
        print(f"{symbol} - Не визначено ринкову умову, сигнал пропущено")
        return None

    # Отримання конфігурації для пари
    pair_config = PAIR_CONFIG.get(symbol, DEFAULT_CONFIG)
    cond_config = pair_config.get(condition, DEFAULT_CONFIG["trending"])
    atr_multiplier_tp = cond_config["tp_multiplier"]
    atr_multiplier_sl = cond_config["sl_multiplier"]

    # Розрахунок TP і SL
    entry_price = latest_close
    take_profit = entry_price + atr * atr_multiplier_tp if signal == "Лонг" else entry_price - atr * atr_multiplier_tp
    stop_loss = entry_price - atr * atr_multiplier_sl if signal == "Лонг" else entry_price + atr * atr_multiplier_sl

    print(f"{symbol} - Сигнал: {signal} на основі {signal_source}, TP: {take_profit:.4f}, SL: {stop_loss:.4f}")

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
        "start_time": time.time(),
        "analysis_type": "Просунутий",
        "atr": atr,
        "condition": condition
    }