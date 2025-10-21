# import MetaTrader5 as mt5
import time
import asyncio
import pandas as pd
# from order_monitor import hedge_queue  # Імпортуємо чергу з order_monitor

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

async def get_forex_data(symbol, timeframe, bars=100):
    """
    Отримання даних із MT5 для розрахунку ATR.
    """
    if not mt5.terminal_info():
        print(f"MT5 не підключено для {symbol}, повторна ініціалізація...")
        if not initialize_mt5():
            return None
    rates = mt5.copy_rates_from_pos(symbol, timeframe, 0, bars)
    if rates is None or len(rates) < bars:
        print(f"Немає даних для {symbol}, rates: {rates}")
        return None
    df = pd.DataFrame(rates)
    df["time"] = pd.to_datetime(df["time"], unit="s")
    return df[["open", "high", "low", "close"]]

async def calculate_atr(symbol, timeframe):
    """
    Розрахунок ATR на основі історичних даних.
    """
    df = await get_forex_data(symbol, timeframe)
    if df is None:
        return None
    atr = (df["high"] - df["low"]).rolling(window=14).mean().iloc[-1]
    return atr

async def monitor_and_open_hedge():
    """
    Очікування сигналу про закриття основного ордера в збиток і відкриття хеджуючого ордера в тому ж напрямку.
    Пропускає ордери, закриті через Stop Loss.
    """
    while True:
        # Чекаємо сигнал із черги
        signal = await hedge_queue.get()
        symbol = signal["pair"]
        operation = signal["operation"]  # Операція основного ордера
        analysis_type = signal.get("analysis_type", "AutoHedge")
        closed_by_sl = signal.get("closed_by_sl", False)  # Перевіряємо, чи закрито через SL

        # Якщо ордер закрито через SL, пропускаємо хеджування
        if closed_by_sl:
            print(f"Хеджування для {symbol} пропущено: основний ордер закрито через Stop Loss")
            hedge_queue.task_done()
            continue

        if not mt5.terminal_info():
            print(f"MT5 не підключено для {symbol}, повторна ініціалізація...")
            if not initialize_mt5():
                continue

        # Хеджуючий ордер буде в тому ж напрямку, що й основний
        hedge_operation = operation  # "Лонг" або "Шорт" залишиться таким самим
        order_type = mt5.ORDER_TYPE_BUY if hedge_operation == "Лонг" else mt5.ORDER_TYPE_SELL

        # Визначаємо часовий інтервал і множники ATR
        timeframe = mt5.TIMEFRAME_M15  # Можна налаштувати
        atr_tp_multiplier = 2.0
        atr_sl_multiplier = 1.2

        # Розрахунок ATR
        atr = await calculate_atr(symbol, timeframe)
        if atr is None:
            print(f"Не вдалося розрахувати ATR для {symbol}")
            continue

        # Отримуємо поточну ринкову ціну
        tick = mt5.symbol_info_tick(symbol)
        if tick is None:
            print(f"Не вдалося отримати котирування для {symbol}.")
            continue

        current_price = tick.ask if hedge_operation == "Лонг" else tick.bid

        # Розрахунок TP і SL для хеджуючого ордера (той же напрямок)
        take_profit = (
            current_price + atr * atr_tp_multiplier if hedge_operation == "Лонг"
            else current_price - atr * atr_tp_multiplier
        )
        stop_loss = (
            current_price - atr * atr_sl_multiplier if hedge_operation == "Лонг"
            else current_price + atr * atr_sl_multiplier
        )

        lot = 0.01  # Обсяг ордера (можете налаштувати)
        request = {
            "action": mt5.TRADE_ACTION_DEAL,
            "symbol": symbol,
            "volume": lot,
            "type": order_type,
            "price": current_price,
            "sl": stop_loss,
            "tp": take_profit,
            "deviation": 10,
            "magic": 654321,
            "comment": f"Hedge {hedge_operation}",
            "type_time": mt5.ORDER_TIME_GTC,
            "type_filling": mt5.ORDER_FILLING_IOC,
        }

        result = mt5.order_send(request)
        if result is None or result.retcode != 10009:
            print(f"Помилка відкриття хеджуючого ордера для {symbol}: {result.comment if result else 'None'}, retcode={result.retcode if result else 'N/A'}")
        else:
            print(f"Хеджуючий ордер відкрито: {symbol} - {hedge_operation}, Ticket: {result.order}, Ціна: {current_price:.4f}, TP: {take_profit:.4f}, SL: {stop_loss:.4f}")

        hedge_queue.task_done()  # Позначимо задачу як виконану

async def start_hedge_monitoring():
    """
    Запуск моніторингу хеджів.
    """
   # await monitor_and_open_hedge()

if __name__ == "__main__":
    # Ініціалізація MT5
    initialize_mt5()

    # Запуск хедж-моніторингу
    asyncio.run(start_hedge_monitoring())