import MetaTrader5 as mt5
import time
import threading
import asyncio
from datetime import datetime
from order_logger import log_order_result

hedge_queue = asyncio.Queue()
order_analysis_types = {}

SYMBOL_CLOSE_LEVELS = {
    "XAUUSD": {"profit": 10000.00, "loss": 60000.00},
    "USDJPY": {"profit": 2222.00, "loss": -1111.50},
    "NZDUSD": {"profit": 2222.00, "loss": -1111.50},
    "EURUSD": {"profit": 2222.00, "loss": -1111.50},
    "AUDUSD": {"profit": 2222.00, "loss": -1111.50},
    "USDCAD": {"profit": 2222.00, "loss": -1111.50},
    "USDCHF": {"profit": 2222.00, "loss": -1111.50},
    "EURGBP": {"profit": 2222.00, "loss": -1111.50},
    "EURJPY": {"profit": 11000.00, "loss": -6000.00},
    "GBPJPY": {"profit": 2222.00, "loss": -1111.50},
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

def close_order(ticket, profit, symbol, analysis_type="Невідомо", is_inverted=False):
    """
    Закриття ордера за його тікетом із логуванням прибутку.
    """
    order = mt5.positions_get(ticket=ticket)
    if not order or len(order) == 0:
        print(f"Ордер {ticket} не знайдено або вже закрито")
        return False

    order = order[0]
    volume = order.volume
    order_type = mt5.ORDER_TYPE_SELL if order.type == mt5.ORDER_TYPE_BUY else mt5.ORDER_TYPE_BUY
    tick = mt5.symbol_info_tick(symbol)
    if tick is None:
        print(f"Не вдалося отримати котирування для {symbol}")
        return False

    price = tick.bid if order_type == mt5.ORDER_TYPE_SELL else tick.ask

    # Спроба закриття з різними режимами заповнення
    filling_modes = [mt5.ORDER_FILLING_RETURN, mt5.ORDER_FILLING_FOK, mt5.ORDER_FILLING_IOC]
    for filling_mode in filling_modes:
        request = {
            "action": mt5.TRADE_ACTION_DEAL,
            "symbol": symbol,
            "volume": volume,
            "type": order_type,
            "position": ticket,
            "price": price,
            "deviation": 10,
            "magic": 123456,
            "comment": f"AutoClose {'(Inverted)' if is_inverted else ''}",
            "type_time": mt5.ORDER_TIME_GTC,
            "type_filling": filling_mode,
        }

        result = mt5.order_send(request)
        if result and (result.retcode == 10009 or result.retcode == mt5.TRADE_RETCODE_DONE):
            print(f"Ордер {ticket} закрито: {symbol}, Прибуток: {profit:.2f}$, Інвертований: {is_inverted} (режим заповнення: {filling_mode})")
            log_order_result(
                ticket=ticket,
                symbol=symbol,
                operation="Лонг" if order.type == mt5.ORDER_TYPE_BUY else "Шорт",
                profit=profit,
                analysis_type=analysis_type,
                is_inverted=is_inverted,
                entry_price=order.price_open,
                take_profit=order.tp,
                stop_loss=order.sl,
                open_time=datetime.fromtimestamp(order.time_open).strftime("%Y-%m-%d %H:%M:%S"),
                close_time=datetime.utcnow().strftime("%Y-%m-%d %H:%M:%S")
            )
            if ticket in order_analysis_types:
                del order_analysis_types[ticket]
            return True
        else:
            print(f"Помилка закриття ордера {ticket}: {result.comment if result else 'None'}, retcode={result.retcode if result else 'None'}, режим: {filling_mode}")

    print(f"Не вдалося закрити ордер {ticket} з жодним із режимів заповнення")
    return False

def monitor_orders(loop):
    """
    Моніторинг відкритих ордерів і закриття з індивідуальними рівнями для кожного символу.
    """
    while True:
        if not mt5.terminal_info():
            print("MT5 не підключено, повторна ініціалізація...")
            if not initialize_mt5():
                time.sleep(5)
                continue

        positions = mt5.positions_get()
        if positions is None or len(positions) == 0:
            time.sleep(2)
            continue

        for position in positions:
            ticket = position.ticket
            profit = position.profit
            symbol = position.symbol
            operation = "Лонг" if position.type == mt5.ORDER_TYPE_BUY else "Шорт"
            analysis_type = order_analysis_types.get(ticket, "Невідомо")
            is_inverted = "Inverted" in position.comment

            close_levels = SYMBOL_CLOSE_LEVELS.get(symbol, {"profit": 1.00, "loss": -1.50})
            profit_target = close_levels["profit"]
            loss_target = close_levels["loss"]

            tick = mt5.symbol_info_tick(symbol)
            current_price = tick.bid if position.type == mt5.ORDER_TYPE_BUY else tick.ask
            stop_loss = position.sl
            closed_by_sl = False
            if stop_loss != 0:
                if (position.type == mt5.ORDER_TYPE_BUY and current_price <= stop_loss) or \
                   (position.type == mt5.ORDER_TYPE_SELL and current_price >= stop_loss):
                    closed_by_sl = True

            if profit >= profit_target:
                print(f"Ордер {ticket} ({symbol}) досяг прибутку +${profit:.2f} (ціль: ${profit_target}), закриваю...")
                close_order(ticket, profit, symbol, analysis_type, is_inverted)
            elif profit <= loss_target:
                reason = "SL" if closed_by_sl else "Loss Target"
                print(f"Ордер {ticket} ({symbol}) досяг збитку -${abs(profit):.2f} (ціль: ${abs(loss_target)}), закриваю... Причина: {reason}")
                if close_order(ticket, profit, symbol, analysis_type, is_inverted):
                    signal = {
                        "pair": symbol,
                        "operation": operation,
                        "entry_price": position.price_open,
                        "analysis_type": "AutoHedge",
                        "time": time.strftime("%Y-%m-%d %H:%M UTC"),
                        "start_time": time.time(),
                        "closed_by_sl": closed_by_sl,
                        "is_inverted": is_inverted
                    }
                    try:
                        asyncio.run_coroutine_threadsafe(hedge_queue.put(signal), loop)
                        print(f"Додано сигнал для хеджу: {symbol}, операція: {operation}, Закрито через SL: {closed_by_sl}, Інвертований: {is_inverted}")
                    except Exception as e:
                        print(f"Помилка додавання сигналу в чергу для {symbol}: {e}")

        time.sleep(2)

def start_order_monitoring(loop):
    """
    Запуск моніторингу ордерів у фоновому потоці з переданим циклом подій.
    """
    def monitor_with_loop():
        monitor_orders(loop)

    monitor_thread = threading.Thread(target=monitor_with_loop, daemon=True)
    monitor_thread.start()
    print("Моніторинг ордерів запущено у фоновому режимі")

if __name__ == "__main__":
    initialize_mt5()
    loop = asyncio.get_event_loop()
    start_order_monitoring(loop)
    while True:
        time.sleep(1)