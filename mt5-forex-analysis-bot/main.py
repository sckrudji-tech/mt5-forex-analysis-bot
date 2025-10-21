import asyncio
from datetime import datetime
import time
from telegram import Bot
import pandas as pd
from technical_analysis import initialize_mt5, get_forex_data, technical_analysis, generate_signal, get_dynamic_interval, check_volatility
from advanced_technical_analysis import advanced_technical_analysis, generate_advanced_signal
from ema_macd_rsi_analysis import analyze_symbol as ema_macd_rsi_analysis
from bb_rsi_price_action_analysis import analyze_symbol as bb_rsi_price_action_analysis
from fibonacci_price_action_atr_analysis import analyze_symbol as fib_pa_atr_analysis
from order_manager_dual import open_dual_orders
from hedge_order_manager import start_hedge_monitoring
from order_monitor import start_order_monitoring
from order_logger import log_signal, start_order_monitoring as start_logger_monitoring
import MetaTrader5 as mt5
import pytz

# Ваші дані
TELEGRAM_TOKEN = "YOUR TOKEN"
CHAT_ID = "YOUR ID"
SELECTED_SYMBOLS = [
    "GBPJPY",
    "EURJPY",  
]

stats = {"total_signals": 0, "successful": 0, "failed": 0, "timeout": 0}
message_ids = {}  # Словник: {signal_pair: message_id}

async def send_signal(signal, bot, delay=0.1):
    message = (
        f"📈 Сигнал для {signal['pair']} ({signal['time']}):\n"
        f"Операція: {signal['operation']}\n"
        f"Ціна входу: {signal['entry_price']:.4f}\n"
        f"Take Profit: {signal['take_profit']:.4f}\n"
        f"Stop Loss: {signal['stop_loss']:.4f}\n"
        f"Тривалість: {signal['duration']}\n"
        f"Хеджинг: {signal['hedging']}\n"
        f"Статус: {signal['status']}\n"
        f"Тип аналізу: {signal.get('analysis_type', 'Невідомо')}\n"
        f"Інвертований: {signal.get('is_inverted', False)}"
    )
    await asyncio.sleep(delay)
    try:
        sent_message = await bot.send_message(chat_id=CHAT_ID, text=message)
        message_ids[f"{signal['pair']}_{'inverted' if signal.get('is_inverted', False) else 'main'}"] = sent_message.message_id
        print(f"Сигнал відправлено: {signal['pair']} - {signal['operation']} з ID {sent_message.message_id}")
    except Exception as e:
        print(f"Помилка відправки сигналу для {signal['pair']}: {e}")

def log_signal_result(signal, status):
    global stats
    stats["total_signals"] += 1
    if status == "✅ Успішно":
        stats["successful"] += 1
    elif status == "❌ Не спрацював":
        stats["failed"] += 1
    elif status == "⏰ Тайм-аут":
        stats["timeout"] += 1
    
    with open("oracle_signals.log", "a", encoding="utf-8") as f:
        log_entry = (
            f"{signal['time']} | {signal['pair']} | {signal['operation']} | "
            f"Entry: {signal['entry_price']:.4f} | TP: {signal['take_profit']:.4f} | "
            f"SL: {signal['stop_loss']:.4f} | Analysis: {signal.get('analysis_type', 'Невідомо')} | "
            f"Inverted: {signal.get('is_inverted', False)} | "
            f"Status: {status} | "
            f"Stats: Total={stats['total_signals']}, Success={stats['successful']}, Failed={stats['failed']}, Timeout={stats['timeout']}\n"
        )
        f.write(log_entry)

async def monitor_signal(signal, bot):
    timeout = 60
    max_retries = 3
    retry_delay = 5

    while time.time() - signal["start_time"] < timeout:
        try:
            rates = mt5.copy_rates_from_pos(signal["pair"], mt5.TIMEFRAME_M5, 0, 1)
            if rates is None or len(rates) == 0:
                print(f"Помилка отримання даних для {signal['pair']} під час моніторингу")
                await asyncio.sleep(5)
                continue
            current_price = rates[0]["close"]
            operation = signal["operation"]
            if signal.get("is_inverted", False):
                operation = "Шорт" if operation == "Лонг" else "Лонг"
            if operation == "Лонг":
                if current_price >= signal["take_profit"]:
                    signal["status"] = "✅ Успішно (TP)"
                elif current_price <= signal["stop_loss"]:
                    signal["status"] = "❌ Не спрацював (SL)"
            elif operation == "Шорт":
                if current_price <= signal["take_profit"]:
                    signal["status"] = "✅ Успішно (TP)"
                elif current_price >= signal["stop_loss"]:
                    signal["status"] = "❌ Не спрацював (SL)"
            
            if signal["status"] != "⏳ Очікує результату":
                log_signal_result(signal, signal["status"])
                message = (
                    f"📈 Сигнал для {signal['pair']} ({signal['time']}):\n"
                    f"Операція: {operation}\n"
                    f"Ціна входу: {signal['entry_price']:.4f}\n"
                    f"Take Profit: {signal['take_profit']:.4f}\n"
                    f"Stop Loss: {signal['stop_loss']:.4f}\n"
                    f"Тривалість: {signal['duration']}\n"
                    f"Хеджинг: {signal['hedging']}\n"
                    f"Статус: {signal['status']} (Ціна: {current_price:.4f})\n"
                    f"Тип аналізу: {signal.get('analysis_type', 'Невідомо')}\n"
                    f"Інвертований: {signal.get('is_inverted', False)}"
                )
                message_key = f"{signal['pair']}_{'inverted' if signal.get('is_inverted', False) else 'main'}"
                if message_key in message_ids:
                    retry_count = 0
                    while retry_count < max_retries:
                        try:
                            await bot.edit_message_text(chat_id=CHAT_ID, message_id=message_ids[message_key], text=message)
                            break
                        except Exception as e:
                            print(f"Помилка редагування для {signal['pair']}: {e}")
                            retry_count += 1
                            if retry_count < max_retries:
                                await asyncio.sleep(retry_delay)
                break
        except Exception as e:
            print(f"Помилка моніторингу {signal['pair']}: {e}")
            await asyncio.sleep(5)
            continue
        await asyncio.sleep(5)
    else:
        signal["status"] = "⏰ Тайм-аут"
        log_signal_result(signal, signal["status"])
        message = (
            f"📈 Сигнал для {signal['pair']} ({signal['time']}):\n"
            f"Операція: {signal['operation']}\n"
            f"Ціна входу: {signal['entry_price']:.4f}\n"
            f"Take Profit: {signal['take_profit']:.4f}\n"
            f"Stop Loss: {signal['stop_loss']:.4f}\n"
            f"Тривалість: {signal['duration']}\n"
            f"Хеджинг: {signal['hedging']}\n"
            f"Статус: {signal['status']}\n"
            f"Тип аналізу: {signal.get('analysis_type', 'Невідомо')}\n"
            f"Інвертований: {signal.get('is_inverted', False)}"
        )
        message_key = f"{signal['pair']}_{'inverted' if signal.get('is_inverted', False) else 'main'}"
        if message_key in message_ids:
            retry_count = 0
            while retry_count < max_retries:
                try:
                    await bot.edit_message_text(chat_id=CHAT_ID, message_id=message_ids[message_key], text=message)
                    break
                except Exception as e:
                    print(f"Помилка редагування (Тайм-аут) для {signal['pair']}: {e}")
                    retry_count += 1
                    if retry_count < max_retries:
                        await asyncio.sleep(retry_delay)

async def check_symbol(symbol, bot, news_analysis, all_symbols_data=None):
    try:
        df = await get_forex_data(symbol)
        if df is None:
            print(f"Не вдалося отримати дані для {symbol}")
            return
        
        from order_monitor import order_analysis_types

        # Просунутий технічний аналіз
        df_advanced = advanced_technical_analysis(df.copy())
        if df_advanced is not None:
            signal_advanced = await generate_advanced_signal(df_advanced, news_analysis, symbol)
            if signal_advanced and signal_advanced.get("operation") in ["Лонг", "Шорт"]:
                signal_advanced["start_time"] = time.time()
                signal_advanced["analysis_type"] = "Просунутий"
                await send_signal(signal_advanced, bot)
                log_signal(signal_advanced)
                try:
                    tickets, updated_signal = open_dual_orders(signal_advanced)
                    signal_advanced["main_ticket"] = tickets["main"]
                    signal_advanced["inverted_ticket"] = tickets["inverted"]
                    if tickets["main"]:
                        order_analysis_types[tickets["main"]] = signal_advanced["analysis_type"]
                    if tickets["inverted"]:
                        order_analysis_types[tickets["inverted"]] = signal_advanced["analysis_type"]
                except Exception as e:
                    print(f"Помилка відкриття ордерів для {symbol}: {e}")
                asyncio.create_task(monitor_signal(signal_advanced, bot))
                # Додаємо інвертований сигнал для моніторингу
                inverted_signal = signal_advanced.copy()
                inverted_signal["operation"] = "Шорт" if signal_advanced["operation"] == "Лонг" else "Лонг"
                inverted_signal["is_inverted"] = True
                await send_signal(inverted_signal, bot)
                log_signal(inverted_signal)
                asyncio.create_task(monitor_signal(inverted_signal, bot))
                print(f"Згенеровано просунутий сигнал для {symbol}: {signal_advanced}")
        else:
            print(f"Просунутий аналіз повернув None для {symbol}")

    except Exception as e:
        print(f"Помилка в check_symbol для {symbol}: {e}")

async def wait_for_dynamic_interval(news_analysis):
    while True:
        df = await get_forex_data(SELECTED_SYMBOLS[0])
        now = datetime.now()
        minutes = now.minute
        seconds = now.second
        if df is not None:
            df = technical_analysis(df)
        interval = get_dynamic_interval(df, news_analysis)
        minutes_to_next = (interval // 60 - (minutes % (interval // 60))) % (interval // 60)
        print(f"Чекаємо {minutes_to_next} хвилин, інтервал: {interval} секунд")
        if minutes_to_next == 0 and seconds == 0:
            break
        seconds_to_wait = (minutes_to_next * 60 - seconds) if minutes_to_next > 0 else (interval - seconds)
        print(f"Засинаємо на {seconds_to_wait} секунд")
        await asyncio.sleep(seconds_to_wait)

async def fetch_all_symbols_data(symbols):
    tasks = [get_forex_data(symbol) for symbol in symbols]
    dfs = await asyncio.gather(*tasks)
    return {symbol: df for symbol, df in zip(symbols, dfs) if df is not None}

async def analyze_news():
    print("Аналіз новин не реалізований, повертаю порожній список.")
    return []

async def main():
    bot = Bot(TELEGRAM_TOKEN)
    initialize_mt5()
    symbols = SELECTED_SYMBOLS
    print(f"Використовую {len(symbols)} символів: {symbols}")
    
    loop = asyncio.get_running_loop()
    start_order_monitoring(loop)
    start_logger_monitoring()
    asyncio.create_task(start_hedge_monitoring())
    
    while True:
        try:
            news_analysis = await analyze_news()
            all_symbols_data = await fetch_all_symbols_data(symbols)
            await wait_for_dynamic_interval(news_analysis)
            print(f"Перевірка о {datetime.now(pytz.UTC).strftime('%H:%M:%S UTC')}")
            tasks = [check_symbol(symbol, bot, news_analysis, all_symbols_data) for symbol in symbols]
            await asyncio.gather(*tasks)
            await asyncio.sleep(1)
        except Exception as e:
            print(f"Помилка в основному циклі: {e}")
            await asyncio.sleep(5)

if __name__ == "__main__":
    asyncio.run(main())