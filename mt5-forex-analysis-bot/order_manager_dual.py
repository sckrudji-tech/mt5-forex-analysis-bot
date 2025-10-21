import MetaTrader5 as mt5
import time
from datetime import datetime

# Конфігурація множників TP і SL для кожної пари та ринкових умов
DEFAULT_CONFIG = {
    "trending": {"tp_multiplier": 3.0, "sl_multiplier": 2.3},
    "range": {"tp_multiplier": 2.3, "sl_multiplier": 1.5},
    "breakout": {"tp_multiplier": 3.0, "sl_multiplier": 2.3},
}

PAIR_CONFIG = {
    "USDJPY": {
        "trending": {"tp_multiplier": 2.3, "sl_multiplier": 2.5},
        "range": {"tp_multiplier": 2.3, "sl_multiplier": 2.5},
        "breakout": {"tp_multiplier": 2.3, "sl_multiplier": 2.5},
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
}

# Конфігурація обсягів лота для кожного символа
LOT_CONFIG = {
    "USDJPY": 0.04,
    "EURJPY": 0.09,
    "GBPJPY": 0.09,
    # Додайте інші символи за потреби
}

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

def open_single_order(signal, is_inverted=False):
    """
    Відкриття одного ордера (прямого або розвернутого).
    Повертає ID ордера та оновлений сигнал або None при помилці.
    """
    symbol = signal["pair"]
    operation = signal["operation"]
    entry_price = signal["entry_price"]
    take_profit = signal["take_profit"]
    stop_loss = signal["stop_loss"]
    lot = LOT_CONFIG.get(symbol, 0.04)  # Використовуємо індивідуальний лот або значення за замовчуванням
    max_retries = 3
    retry_delay = 2

    # Визначаємо тип операції
    if is_inverted:
        operation = "Шорт" if operation == "Лонг" else "Лонг"
    order_type = mt5.ORDER_TYPE_SELL if operation == "Шорт" else mt5.ORDER_TYPE_BUY

    # Перевіряємо підключення до MT5
    if not mt5.terminal_info():
        print(f"MT5 не підключено для {symbol}, повторна ініціалізація...")
        if not initialize_mt5():
            return None, signal

    # Перевіряємо символ і котирування
    tick = mt5.symbol_info_tick(symbol)
    if tick is None:
        print(f"Не вдалося отримати котирування для {symbol}. Символ недоступний або ринок закритий.")
        return None, signal

    bid = tick.bid
    ask = tick.ask
    if bid == 0 or ask == 0:
        print(f"Немає актуальних цін для {symbol}: bid={bid}, ask={ask}")
        return None, signal

    # Визначаємо ціну для ордера
    current_price = ask if order_type == mt5.ORDER_TYPE_BUY else bid

    # Оновлюємо ціну входу
    signal["entry_price"] = current_price

    # Визначаємо TP і SL
    atr = signal.get("atr")
    analysis_type = signal.get("analysis_type", "Невідомо")
    if atr is not None:
        if is_inverted:
            condition = signal.get("condition", "trending")  # За замовчуванням trending
            pair_config = PAIR_CONFIG.get(symbol, DEFAULT_CONFIG)
            cond_config = pair_config.get(condition, DEFAULT_CONFIG["trending"])
            atr_multiplier_tp = cond_config["tp_multiplier"]
            atr_multiplier_sl = cond_config["sl_multiplier"]
            take_profit = current_price - atr * atr_multiplier_tp if operation == "Шорт" else current_price + atr * atr_multiplier_tp
            stop_loss = current_price + atr * atr_multiplier_sl if operation == "Шорт" else current_price - atr * atr_multiplier_sl
        else:
            take_profit = signal["take_profit"]
            stop_loss = signal["stop_loss"]
    else:
        tp_diff = abs(signal["take_profit"] - signal["entry_price"])
        sl_diff = abs(signal["stop_loss"] - signal["entry_price"])
        if is_inverted:
            take_profit = current_price - tp_diff if operation == "Шорт" else current_price + tp_diff
            stop_loss = current_price + sl_diff if operation == "Шорт" else current_price - sl_diff
        else:
            take_profit = signal["take_profit"]
            stop_loss = signal["stop_loss"]

    # Перевіряємо спред
    symbol_info = mt5.symbol_info(symbol)
    if symbol_info and symbol_info.spread > 50:
        print(f"Спред для {symbol} занадто великий: {symbol_info.spread}")
        return None, signal

    # Спробуємо різні режими заповнення
    filling_modes = [mt5.ORDER_FILLING_RETURN, mt5.ORDER_FILLING_IOC, mt5.ORDER_FILLING_FOK]
    for filling_mode in filling_modes:
        request = {
            "action": mt5.TRADE_ACTION_DEAL,
            "symbol": symbol,
            "volume": lot,
            "type": order_type,
            "price": current_price,
            "sl": stop_loss,
            "tp": take_profit,
            "deviation": 10,
            "magic": 123456,
            "comment": f"AutoTrade {'(Inverted)' if is_inverted else ''}",
            "type_time": mt5.ORDER_TIME_GTC,
            "type_filling": filling_mode,
        }

        for attempt in range(max_retries):
            result = mt5.order_send(request)
            if result is None:
                print(f"Помилка: результат order_send для {symbol} повернув None")
                continue
            if result.retcode == mt5.TRADE_RETCODE_DONE or result.retcode == 10009:
                print(f"Ордер відкрито: {symbol} - {operation}{' (інвертовано)' if is_inverted else ''}, Ticket: {result.order}, Ціна: {current_price:.4f}, TP: {take_profit:.4f}, SL: {stop_loss:.4f}")
                signal["entry_price"] = current_price
                signal["take_profit"] = take_profit
                signal["stop_loss"] = stop_loss
                signal["is_inverted"] = is_inverted
                return result.order, signal
            elif result.retcode == 10021:
                print(f"Помилка для {symbol}: No prices (retcode=10021), спроба {attempt + 1}/{max_retries}")
                if attempt < max_retries - 1:
                    time.sleep(retry_delay)
                    tick = mt5.symbol_info_tick(symbol)
                    if tick:
                        request["price"] = tick.ask if order_type == mt5.ORDER_TYPE_BUY else tick.bid
            elif result.retcode == mt5.TRADE_RETCODE_INVALID_FILL or result.retcode == -10308:
                print(f"Помилка для {symbol}: Unsupported filling mode (retcode=-10308) з {filling_mode}, пробуємо наступний режим")
                break
            else:
                print(f"Помилка відкриття ордера для {symbol}: {result.comment}, retcode={result.retcode}")
                return None, signal

    print(f"Не вдалося відкрити ордер для {symbol} після спроб усіх режимів заповнення")
    return None, signal

def is_time_to_open_order(is_inverted):
    """
    Перевіряє, чи дозволено відкривати ордер зараз.
    - Прямі ордери: 13:00–18:00 UTC
    - Інвертовані ордери: 18:00–13:00 UTC (наступного дня)
    """
    now = datetime.utcnow()  # Використовуємо UTC
    hour = now.hour

    if is_inverted:
        # Інвертований: дозволено з 18:00 до 13:00
        return hour >= 18 or hour < 13
    else:
        # Прямий: дозволено з 13:00 до 18:00
        return 13 <= hour < 18


def open_dual_orders(signal):
    """
    Відкриття ордерів з урахуванням часу доби:
    - Прямий ордер (лише для XAUUSD, USDJPY): 13:00–18:00 UTC
    - Інвертований ордер (EURJPY, GBPJPY): 18:00–13:00 UTC
    """
    tickets = {"main": None, "inverted": None}
    updated_signal = signal

    # --- Прямий ордер (XAUUSD, USDJPY) ---
    if signal["pair"].upper() in ["XAUUSD", "USDJPY"]:
        if is_time_to_open_order(is_inverted=False):
            main_ticket, updated_signal = open_single_order(signal, is_inverted=False)
            tickets["main"] = main_ticket
        else:
            print(f"Час для відкриття прямого ордера (13:00–18:00 UTC) не настав. Зараз: {datetime.utcnow().strftime('%H:%M UTC')}")
    else:
        print(f"Відкриття прямого ордера для {signal['pair']} заборонено (символ не XAUUSD, USDJPY)")

    # --- Інвертований ордер (EURJPY, GBPJPY) ---
    if signal["pair"].upper() in ["EURJPY", "GBPJPY"]:
        if is_time_to_open_order(is_inverted=True):
            inverted_ticket, updated_signal = open_single_order(signal, is_inverted=True)
            tickets["inverted"] = inverted_ticket
        else:
            print(f"Час для відкриття інвертованого ордера (18:00–13:00 UTC) не настав. Зараз: {datetime.utcnow().strftime('%H:%M UTC')}")
    else:
        print(f"Відкриття інвертованого ордера для {signal['pair']} заборонено (символ не EURJPY, GBPJPY)")

    return tickets, updated_signal

if __name__ == "__main__":
    test_signal = {
        "pair": "XAUUSD",
        "operation": "Лонг",
        "entry_price": 1800.00,
        "take_profit": 1810.00,
        "stop_loss": 1795.00,
        "time": "2025-03-06 12:00 UTC",
        "duration": "Короткостроковий",
        "hedging": "Увімкнено",
        "status": "⏳ Очікує результату",
        "start_time": time.time(),
        "analysis_type": "Просунутий",
        "atr": 5.0
    }
    tickets, updated_signal = open_dual_orders(test_signal)
    print(f"Ордери: Прямий={tickets['main']}, Розвернутий={tickets['inverted']}")
    print(f"Оновлений сигнал: {updated_signal}")