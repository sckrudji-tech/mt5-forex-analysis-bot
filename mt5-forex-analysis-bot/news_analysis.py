import asyncio
from selenium import webdriver
from selenium.webdriver.chrome.options import Options
from selenium.webdriver.chrome.service import Service
from bs4 import BeautifulSoup
from datetime import datetime, timedelta
import nltk
from nltk.sentiment.vader import SentimentIntensityAnalyzer
import requests

nltk.download('vader_lexicon')
sid = SentimentIntensityAnalyzer()

# Налаштування Selenium із вашим шляхом до ChromeDriver
def get_driver():
    options = Options()
    options.add_argument("--headless")  # Без GUI
    options.add_argument("--disable-blink-features=AutomationControlled")
    options.add_argument("user-agent=Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/91.0.4472.124 Safari/537.36")
    # Ваш шлях до chromedriver.exe
    service = Service(executable_path="C:/Users/sckru/Desktop/ai_marketplace/chromedriver-win64/chromedriver.exe")
    return webdriver.Chrome(service=service, options=options)

async def fetch_page(url):
    driver = get_driver()
    try:
        driver.get(url)
        await asyncio.sleep(5)  # Чекаємо завантаження JS
        return driver.page_source
    except Exception as e:
        print(f"Помилка завантаження {url}: {e}")
        return None
    finally:
        driver.quit()

async def fetch_newsapi():
    API_KEY = "YOUR KEY"  # Ваш дійсний ключ (переконайтеся, що він працює)
    url = f"https://newsapi.org/v2/everything?q=forex+economy&apiKey={API_KEY}&language=en&sortBy=publishedAt"
    try:
        response = requests.get(url, timeout=10)
        response.raise_for_status()
        data = response.json()
        return data.get("articles", [])
    except Exception as e:
        print(f"Помилка NewsAPI: {e}")
        return []

def detect_currency(text):
    currencies = {
        "EUR": ["euro", "european", "eur", "eu", "zone", "france", "germany", "italy"],
        "USD": ["us", "dollar", "usd", "america", "united states"],
        "GBP": ["pound", "british", "gbp", "uk", "england", "sterling"],
        "JPY": ["yen", "japanese", "jpy", "japan"],
        "AUD": ["australian", "aud", "australia"],
        "CAD": ["canadian", "cad", "canada"],
        "NZD": ["new zealand", "nzd", "nz"],
        "CHF": ["swiss", "chf", "switzerland", "franc"],
        "ZAR": ["south african", "zar", "south africa", "rand"],
        "RUB": ["russian", "rub", "russia", "rouble"]
    }
    text = text.lower()
    for currency, keywords in currencies.items():
        if any(keyword in text for keyword in keywords):
            return currency
    return "USD"  # За замовчуванням USD, якщо валюта не визначена

async def analyze_news():
    current_time = datetime.now()
    max_age = timedelta(minutes=60)
    all_news = []

    # Forex Factory
    forex_html = await fetch_page("https://www.forexfactory.com/")
    if forex_html:
        soup = BeautifulSoup(forex_html, "html.parser")
        news_items = soup.find_all("tr", class_="calendar__row")[:20]
        print(f"=== Аналіз новин з Forex Factory (знайдено {len(news_items)} елементів) ===")
        if len(news_items) == 0:
            print(f"HTML Forex Factory: {soup.prettify()[:500]}")
        for item in news_items:
            time_elem = item.find("td", class_="calendar__time")
            currency_elem = item.find("td", class_="calendar__currency")
            impact_elem = item.find("span", class_="calendar__impact-icon")
            event_elem = item.find("td", class_="calendar__event")
            
            news_time = time_elem.text.strip() if time_elem else "N/A"
            currency = currency_elem.text.strip() if currency_elem else "N/A"
            impact = "high" if impact_elem and "high" in impact_elem.get("class", []) else "medium" if impact_elem and "medium" in impact_elem.get("class", []) else "low"
            event = event_elem.text.strip() if event_elem else "N/A"
            
            if news_time != "N/A":
                try:
                    news_dt = datetime.strptime(f"{current_time.date()} {news_time}", "%Y-%m-%d %I:%M%p")
                    if current_time - news_dt > max_age:
                        continue
                except ValueError:
                    pass
            
            sentiment = sid.polarity_scores(event)
            compound_score = sentiment["compound"]
            impact_weight = 1.0 if impact == "high" else 0.5 if impact == "medium" else 0.2
            freshness = max(0, 1.0 - ((current_time - news_dt).total_seconds() / 3600) / 1.0) if news_time != "N/A" else 1.0
            final_score = compound_score * impact_weight * freshness * 0.8
            
            effect = "позитивний" if final_score > 0.3 else "негативний" if final_score < -0.3 else "нейтральний"
            important_keywords = [
                "ISM", "MANUFACTURING PMI", "PRICES INDEX", "CONSTRUCTION SPENDING",
                "NONFARM PAYROLLS", "NFP", "CONSUMER PRICE INDEX", "CPI",
                "PRODUCER PRICE INDEX", "PPI", "RETAIL SALES", "GROSS DOMESTIC PRODUCT",
                "GDP", "UNEMPLOYMENT RATE", "DURABLE GOODS ORDERS", "TRADE BALANCE",
                "HOUSING STARTS", "BUILDING PERMITS", "INFLATION", "INTEREST RATE",
                "FED", "ECB", "RATE DECISION", "MONETARY POLICY", "OIL PRICES", "GOLD", "STOCK MARKET"
            ]
            is_important = any(keyword in event.upper() for keyword in important_keywords)
            if is_important or impact == "high":
                news_item = {
                    "source": "Forex Factory",
                    "time": news_time,
                    "currency": currency,
                    "event": event,
                    "impact": impact,
                    "effect": effect,
                    "score": final_score
                }
                all_news.append(news_item)
                print(f"Forex Factory: Час: {news_time} | Валюта: {currency} | Подія: {event} | Вплив: {impact} | Ефект: {effect} | Скор: {final_score:.2f}")
        print("======================================")

    # NewsAPI
    newsapi_articles = await fetch_newsapi()
    print(f"=== Аналіз новин з NewsAPI (знайдено {len(newsapi_articles)} статей) ===")
    for article in newsapi_articles:
        title = article.get("title", "N/A")
        published_at = article.get("publishedAt", "N/A")
        content = article.get("description", title)
        
        if published_at != "N/A":
            try:
                news_dt = datetime.strptime(published_at, "%Y-%m-%dT%H:%M:%SZ")
                if current_time - news_dt > max_age:
                    continue
            except ValueError:
                pass
        
        sentiment = sid.polarity_scores(content)
        final_score = sentiment["compound"] * 0.9 * 1.0
        effect = "позитивний" if final_score > 0.3 else "негативний" if final_score < -0.3 else "нейтральний"
        # Визначаємо валюту на основі тексту
        currency = detect_currency(title + " " + content)
        impact = "medium"  # Припускаємо середній вплив для NewsAPI
        news_item = {
            "source": "NewsAPI",
            "time": published_at,
            "currency": currency,
            "event": title,
            "impact": impact,
            "effect": effect,
            "score": final_score
        }
        all_news.append(news_item)
        print(f"NewsAPI: Час: {published_at} | Валюта: {currency} | Подія: {title} | Вплив: {impact} | Ефект: {effect} | Скор: {final_score:.2f}")
    print("======================================")

    all_news.sort(key=lambda x: x["time"] if x["time"] != "N/A" else "", reverse=True)
    unique_news = []
    seen = set()
    for news in all_news:
        key = (news["time"], news["event"])
        if key not in seen:
            unique_news.append(news)
            seen.add(key)
    
    print(f"=== Загальний аналіз новин (унікальних: {len(unique_news)}) ===")
    final_news_analysis = unique_news[:20]
    for news in final_news_analysis:
        print(f"Загально: Джерело: {news['source']} | Час: {news['time']} | Валюта: {news['currency']} | Подія: {news['event']} | Вплив: {news['impact']} | Ефект: {news['effect']} | Скор: {news['score']:.2f}")
    print("======================================")
    
    return final_news_analysis