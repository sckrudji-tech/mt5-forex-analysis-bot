# MT5 Forex Analysis Bot

Python bot integrated with MT5 demo for Forex trading (JPY pairs, gold). Features multi-technical analysis methods, dynamic intervals based on volatility, ATR-based TP/SL per market condition, dual timed orders (direct/inverted), hedging on SL hits, Telegram signals, and detailed logging.

## Key Features
- **Analysis Methods**:
  - Basic: EMA/RSI/ATR/candlestick patterns.
  - Advanced: Trending/range/breakout detection (ADX/volatility).
  - Strategies: EMA/MACD/RSI, BB/RSI/Price Action, Fibonacci/PA/ATR.
- **Orders**: Dual (direct 13-18 UTC, inverted 18-13 UTC for JPY), lot config per pair.
- **Risk Management**: ATR multipliers (e.g., TP=3x, SL=2.5x) by pair/condition.
- **Monitoring**: Auto-close on profit/loss levels, hedge queue on SL.
- **Dynamic**: Intervals adjust to ATR/news stubs; Telegram for signals/status.

## Architecture Diagram

mt5-forex-analysis-bot/
├── main.py                          # Головний: цикл аналізу, сигнали, ордери
├── technical_analysis.py            # Базовий аналіз: EMA/RSI/ATR/патерни
├── advanced_technical_analysis.py   # Просунутий: умови ринку, динамічні TP/SL
├── order_manager_dual.py            # Дуальні ордери: прямий/інвертований, часові вікна
├── order_monitor.py                 # Моніторинг: close на profit/loss, хедж черга
├── order_logger.py                  # Логування: signals/results.log
├── ema_macd_rsi_analysis.py         # Стратегія: EMA/MACD/RSI
├── bb_rsi_price_action_analysis.py  # Стратегія: BB/RSI/Price Action
├── fibonacci_price_action_atr_analysis.py # Стратегія: Fib/PA/ATR
├── hedge_order_manager.py           # Хеджинг на SL
├── requirements.txt                 # MetaTrader5, pandas, TA-Lib, python-telegram-bot
├── README.md


Main.py --> MT5 Data Fetch --> Multi-Analyzers (Basic/Advanced/Strategies)
|
v
Signal Generation --> Dual Order Manager (Timed Open)
|
v
Order Monitor (Close/Hedge) + Logger + Telegram

text## Setup & Usage
1. Clone: `git clone`
2. Install: `pip install -r requirements.txt` (TA-Lib binary separate).
3. Configure: `.env` with MT5 login/password/server.
4. Run: `python main.py`
   - Analyzes symbols every dynamic interval; logs signals.

## Demo
<img width="292" height="394" alt="image" src="https://github.com/user-attachments/assets/949077e9-4dd8-4181-b050-44c18277551c" />
<img width="443" height="180" alt="image-1" src="https://github.com/user-attachments/assets/a441b1aa-868e-43dd-a787-6d05d7306080" />
<img width="1896" height="341" alt="image-2" src="https://github.com/user-attachments/assets/9e3a92ab-c236-4f20-8464-6e2f87177f8c" />

## Limitations & Next Steps
- Demo account only; adapt for live with risk checks.
- News analysis stub; integrate API later.

## Contact
Text-only. [sckrudji@gmail.com]
