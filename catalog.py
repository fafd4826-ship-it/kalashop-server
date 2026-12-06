import math
import time
import re
from apscheduler.schedulers.asyncio import AsyncIOScheduler
from lolz import search_telegram, get_item_info
from config import MIN_SELLER_REVIEWS, STAR_RATE_RUB, MIN_QUALITY_SCORE

CATALOG = []

# ЖЕСТКИЙ СЛОВАРЬ КОДОВ СТРАН
PHONE_CODES = {
    "RU": "+7", "RUSSIA": "+7", "KZ": "+7", "KAZAKHSTAN": "+7",
    "US": "+1", "USA": "+1", "UNITED STATES": "+1", "CA": "+1", "CANADA": "+1",
    "GB": "+44", "UK": "+44", "UNITED KINGDOM": "+44",
    "UA": "+380", "UKRAINE": "+380",
    "BY": "+375", "BELARUS": "+375",
    "UZ": "+998", "UZBEKISTAN": "+998",
    "KG": "+996", "KYRGYZSTAN": "+996",
    "TJ": "+992", "TAJIKISTAN": "+992",
    "AM": "+374", "ARMENIA": "+374",
    "AZ": "+994", "AZERBAIJAN": "+994",
    "GE": "+995", "GEORGIA": "+995",
    "MD": "+373", "MOLDOVA": "+373",
    "IN": "+91", "INDIA": "+91",
    "ID": "+62", "INDONESIA": "+62",
    "BD": "+880", "BANGLADESH": "+880",
    "PH": "+63", "PHILIPPINES": "+63",
    "VN": "+84", "VIETNAM": "+84",
    "TH": "+66", "THAILAND": "+66",
    "MY": "+60", "MALAYSIA": "+60",
    "TR": "+90", "TURKEY": "+90",
    "BR": "+55", "BRAZIL": "+55",
    "MX": "+52", "MEXICO": "+52",
    "AR": "+54", "ARGENTINA": "+54",
    "CL": "+56", "CHILE": "+56",
    "CO": "+57", "COLOMBIA": "+57",
    "PE": "+51", "PERU": "+51",
    "DE": "+49", "GERMANY": "+49",
    "FR": "+33", "FRANCE": "+33",
    "IT": "+39", "ITALY": "+39",
    "ES": "+34", "SPAIN": "+34",
    "PL": "+48", "POLAND": "+48",
    "NL": "+31", "NETHERLANDS": "+31",
    "BE": "+32", "BELGIUM": "+32",
    "SE": "+46", "SWEDEN": "+46",
    "CH": "+41", "SWITZERLAND": "+41",
    "AT": "+43", "AUSTRIA": "+43",
    "PT": "+351", "PORTUGAL": "+351",
    "GR": "+30", "GREECE": "+30",
    "CZ": "+420", "CZECHIA": "+420",
    "RO": "+40", "ROMANIA": "+40",
    "HU": "+36", "HUNGARY": "+36",
    "BG": "+359", "BULGARIA": "+359",
    "HR": "+385", "CROATIA": "+385",
    "RS": "+381", "SERBIA": "+381",
    "SK": "+421", "SLOVAKIA": "+421",
    "SI": "+386", "SLOVENIA": "+386",
    "LT": "+370", "LITHUANIA": "+370",
    "LV": "+371", "LATVIA": "+371",
    "EE": "+372", "ESTONIA": "+372",
    "FI": "+358", "FINLAND": "+358",
    "NO": "+47", "NORWAY": "+47",
    "DK": "+45", "DENMARK": "+45",
    "IE": "+353", "IRELAND": "+353"
}

async def refresh():
    global CATALOG
    try:
        raw = await search_telegram()
    except Exception as e:
        print(f"❌ ОШИБКА ПРИ ЗАПРОСЕ: {e}")
        return
        
    good = []
    now = time.time()
    
    for item in raw:
        try:
            seller = item.get("seller") or {}
            if seller.get("positive_feedback", 0) < MIN_SELLER_REVIEWS: 
                continue
                
            quality = item.get('telegram_quality_score') or 0
            if quality < MIN_QUALITY_SCORE: 
                continue
                
            item_id = item.get("item_id", 0)
            
            # Запрашиваем доп. инфу
            item_info = await get_item_info(item_id)
            spamblock = bool(item_info.get("telegram_spamblock", False))
            
            # Берем страну
            country_raw = item.get("telegram_country") or item.get("origin") or "UNKNOWN"
            country_upper = str(country_raw).upper()
            
            # Берем префикс. Если API не отдал, ищем в словаре по названию страны
            prefix = item_info.get("phone_prefix") or item_info.get("telegram_country_code")
            
            if not prefix or prefix == "+" or prefix == "":
                # Ищем в словаре по коду страны (US) или полному названию (USA)
                prefix = PHONE_CODES.get(country_upper, "+")
            
            reg_date = item.get("telegram_registration_date")
            if not reg_date: reg_date = item.get("published_date", 0)
                
            if reg_date:
                try: age_days = (now - float(reg_date)) / 86400
                except: age_days = 0
            else: age_days = 0
            
            is_premium = bool(item.get("telegram_premium", False))
            premium_expires = item.get("telegram_premium_expires")
            if is_premium and premium_expires:
                try: premium_days = (float(premium_expires) - now) / 86400
                except: premium_days = 0
            else: premium_days = 0
            
            price_rub = item.get("price", 0)
            cost_in_stars = price_rub / STAR_RATE_RUB
            dynamic_profit = max(10, math.ceil(cost_in_stars * 0.08))
            price_stars = math.ceil(cost_in_stars + dynamic_profit)
            
            good.append({
                "item_id": item_id, 
                "price_rub": price_rub, 
                "price_stars": price_stars,
                "country": country_upper, 
                "phone_prefix": prefix,
                "country_code": prefix,
                "description": "",
                "quality_score": quality, 
                "age_days": age_days,
                "is_premium": is_premium, 
                "premium_days": premium_days,
                "spamblock": spamblock
            })
        except Exception as e:
            continue
            
    print(f"📦 В КАТАЛОГЕ ПОСЛЕ ФИЛЬТРОВ: {len(good)} аккаунтов")
    CATALOG.clear()
    CATALOG.extend(good)

def start_scheduler():
    sched = AsyncIOScheduler()
    sched.add_job(refresh, "interval", minutes=5)
    sched.start()
