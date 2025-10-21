import MetaTrader5 as mt5
from datetime import datetime
import os
import threading
import time
import asyncio

# Словник для зберігання активних ордерів
active_orders = {}

# Флаг для перевірки, чи запущено моніторинг
monitoring_started = False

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
                print("Підключено до MT5 для логування!")
                return True
            else:
                print(f"Помилка входу в MT5, спроба {attempt + 1}/{max_retries}")
        else:
            print(f"Не вдалося підключитися до MT5, спроба {attempt + 1}/{max_retries}")
        time.sleep(delay)
    print("Не вдалося підключитися до MT5 після всіх спроб!")
    return False

def log_signal(signal):
    """
    Запис сигналу в файл order_signals.log.

    Параметри:
    - signal: Словник із даними сигналу
    """
    current_time = datetime.utcnow()
    date_str = current_time.strftime("%Y-%m-%d")
    time_str = current_time.strftime("%H:%M:%S")
    
    log_dir = "order_logs"
    os.makedirs(log_dir, exist_ok=True)
    
    log_file = os.path.join(log_dir, "order_signals.log")
    
    log_entry = (
        f"Дата: {date_str} | "
        f"Час: {time_str} | "
        f"Тікет: {signal.get('main_ticket', 'N/A')} (основний), {signal.get('inverted_ticket', 'N/A')} (інвертований) | "
        f"Символ: {signal['pair']} | "
        f"Операція: {signal['operation']} | "
        f"Ціна входу: {signal['entry_price']:.4f} | "
        f"Take Profit: {signal['take_profit']:.4f} | "
        f"Stop Loss: {signal['stop_loss']:.4f} | "
        f"Тривалість: {signal['duration']} | "
        f"Хеджинг: {signal['hedging']} | "
        f"Статус: {signal['status']} | "
        f"Тип аналізу: {signal.get('analysis_type', 'Невідомо')} | "
        f"Інвертований: {signal.get('is_inverted', False)}\n"
    )
    
    try:
        with open(log_file, "a", encoding="utf-8") as f:
            f.write(log_entry)
        print(f"Сигнал записано для {signal['pair']}: {signal['operation']}")
        
        # Додаємо ордери до активних для моніторингу
        if signal.get('main_ticket'):
            active_orders[signal['main_ticket']] = {
                'symbol': signal['pair'],
                'operation': signal['operation'],
                'entry_price': signal['entry_price'],
                'take_profit': signal['take_profit'],
                'stop_loss': signal['stop_loss'],
                'analysis_type': signal.get('analysis_type', 'Невідомо'),
                'is_inverted': False,
                'open_time': date_str + ' ' + time_str
            }
        if signal.get('inverted_ticket'):
            inverted_op = "Шорт" if signal['operation'] == "Лонг" else "Лонг"
            active_orders[signal['inverted_ticket']] = {
                'symbol': signal['pair'],
                'operation': inverted_op,
                'entry_price': signal['entry_price'],
                'take_profit': signal['take_profit'],
                'stop_loss': signal['stop_loss'],
                'analysis_type': signal.get('analysis_type', 'Невідомо'),
                'is_inverted': True,
                'open_time': date_str + ' ' + time_str
            }
        
        # Запускаємо моніторинг, якщо ще не запущено
        global monitoring_started
        if not monitoring_started:
            start_order_monitoring()
            monitoring_started = True
    except Exception as e:
        print(f"Помилка запису сигналу для {signal['pair']}: {e}")

def log_order_result(ticket, symbol, operation, profit, analysis_type="Невідомо", is_inverted=False, entry_price=None, take_profit=None, stop_loss=None, open_time=None, close_time=None):
    """
    Запис результату закриття ордера в відповідний файл (order_results_normal.log або order_results_inverted.log).

    Параметри:
    - ticket: Номер ордера
    - symbol: Валютна пара
    - operation: Тип операції (Лонг/Шорт)
    - profit: Прибуток або збиток у доларах
    - analysis_type: Тип аналізу, який призвів до відкриття ордера
    - is_inverted: Чи є ордер інвертованим
    - entry_price: Ціна входу в позицію
    - take_profit: Рівень Take Profit
    - stop_loss: Рівень Stop Loss
    - open_time: Час відкриття ордера
    - close_time: Час закриття ордера
    """
    current_time = datetime.utcnow()
    date_str = current_time.strftime("%Y-%m-%d")
    time_str = current_time.strftime("%H:%M:%S")
    
    log_dir = "order_logs"
    os.makedirs(log_dir, exist_ok=True)
    
    log_file = os.path.join(log_dir, "order_results_inverted.log" if is_inverted else "order_results_normal.log")
    
    log_entry = (
        f"Дата: {date_str} | "
        f"Час: {time_str} | "
        f"Тікет: {ticket} | "
        f"Символ: {symbol} | "
        f"Операція: {operation} | "
        f"Прибуток: {profit:.2f}$ | "
        f"Ціна входу: {entry_price if entry_price is not None else 'N/A':.4f} | "
        f"Take Profit: {take_profit if take_profit is not None else 'N/A':.4f} | "
        f"Stop Loss: {stop_loss if stop_loss is not None else 'N/A':.4f} | "
        f"Час відкриття: {open_time if open_time else 'N/A'} | "
        f"Час закриття: {close_time if close_time else 'N/A'} | "
        f"Джерело: {analysis_type} | "
        f"Інвертований: {is_inverted}\n"
    )
    
    try:
        with open(log_file, "a", encoding="utf-8") as f:
            f.write(log_entry)
        print(f"Лог записано для ордера {ticket}: {symbol}, Прибуток: {profit:.2f}$")
    except Exception as e:
        print(f"Помилка запису логу для ордера {ticket}: {e}")
    
    # Видаляємо ордер із активних після закриття
    if ticket in active_orders:
        del active_orders[ticket]

def monitor_orders():
    """
    Моніторинг активних ордерів у MT5 кожну хвилину.
    """
    if not initialize_mt5():
        print("Не вдалося ініціалізувати MT5 для моніторингу ордерів!")
        return

    while True:
        if not mt5.terminal_info():
            print("MT5 не підключено, повторна ініціалізація...")
            if not initialize_mt5():
                time.sleep(60)
                continue

        for ticket, order_info in list(active_orders.items()):
            positions = mt5.positions_get(ticket=ticket)
            if not positions or len(positions) == 0:
                # Ордер закрито
                history = mt5.history_deals_get(position=ticket)
                profit = 0.0
                close_time = None
                if history and len(history) > 0:
                    for deal in history:
                        if deal.position_id == ticket and deal.entry == mt5.DEAL_ENTRY_OUT:
                            profit += deal.profit
                            close_time = datetime.fromtimestamp(deal.time).strftime("%Y-%m-%d %H:%M:%S")
                
                log_order_result(
                    ticket=ticket,
                    symbol=order_info['symbol'],
                    operation=order_info['operation'],
                    profit=profit,
                    analysis_type=order_info['analysis_type'],
                    is_inverted=order_info['is_inverted'],
                    entry_price=order_info['entry_price'],
                    take_profit=order_info['take_profit'],
                    stop_loss=order_info['stop_loss'],
                    open_time=order_info['open_time'],
                    close_time=close_time
                )
        
        time.sleep(60)  # Перевірка кожну хвилину

def start_order_monitoring():
    """
    Запуск моніторингу ордерів у фоновому потоці.
    """
    monitor_thread = threading.Thread(target=monitor_orders, daemon=True)
    monitor_thread.start()
    print("Моніторинг ордерів для логування запущено у фоновому режимі")

if __name__ == "__main__":
    # Приклад використання для тестування
    test_signal = {
        "pair": "EURUSD",
        "operation": "Лонг",
        "entry_price": 1.1000,
        "take_profit": 1.1100,
        "stop_loss": 1.0950,
        "duration": "Короткостроковий",
        "hedging": "Увімкнено",
        "status": "⏳ Очікує результату",
        "analysis_type": "Просунутий",
        "main_ticket": 123456789,
        "inverted_ticket": 987654321
    }
    log_signal(test_signal)
    # Моніторинг запускається автоматично після першого логування сигналу
    time.sleep(1)  # Чекаємо для демонстрації