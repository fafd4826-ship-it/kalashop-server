import math
import time
import re
from apscheduler.schedulers.asyncio import AsyncIOScheduler
from lolz import search_telegram, get_item_info
from config import MIN_SELLER_REVIEWS, STAR_RATE_RUB, MIN_QUALITY_SCORE

CATALOG = []

# СЛОВАРЬ КОДОВ СТРАН
PHONE_CODES = {
    "RU": "+7", "US": "+1", "CA": "+1", "GB": "+44", "UA": "+380", "BY": "+375", "UZ": "+998", "KZ": "+7", "IN": "+91", "DE": "+49", "FR": "+33", "IT": "+39", "ES": "+34", "TR": "+90", "BR": "+55", "PL": "+48", "NL": "+31", "SE": "+46", "NO": "+47", "FI": "+358", "DK": "+45", "CH": "+41", "AT": "+43", "PT": "+351", "GR": "+30", "CZ": "+420", "RO": "+40", "HU": "+36", "BG": "+359", "HR": "+385", "RS": "+381", "SK": "+421", "SI": "+386", "LT": "+370", "LV": "+371", "EE": "+372", "MD": "+373", "GE": "+995", "AM": "+374", "AZ": "+994", "KG": "+996", "TJ": "+992", "TM": "+993", "MN": "+976", "CN": "+86", "KR": "+82", "TH": "+66", "VN": "+84", "MY": "+60", "ID": "+62", "PH": "+63", "SG": "+65", "BD": "+880", "PK": "+92", "LK": "+94", "NP": "+977", "AF": "+93", "IR": "+98", "IQ": "+964", "SA": "+966", "AE": "+971", "QA": "+974", "KW": "+965", "BH": "+973", "OM": "+968", "JO": "+962", "IL": "+972", "LB": "+961", "SY": "+963", "YE": "+967", "EG": "+20", "LY": "+218", "TN": "+216", "DZ": "+213", "MA": "+212", "SD": "+249", "ET": "+251", "KE": "+254", "TZ": "+255", "UG": "+256", "NG": "+234", "GH": "+233", "CI": "+225", "SN": "+221", "CM": "+237", "ZA": "+27", "ZW": "+263", "MZ": "+258", "AO": "+244", "ZM": "+260", "MW": "+265", "MG": "+261", "MX": "+52", "GT": "+502", "HN": "+504", "SV": "+503", "NI": "+505", "CR": "+506", "PA": "+507", "CU": "+53", "DO": "+1-809", "HT": "+509", "JM": "+1-876", "TT": "+1-868", "CO": "+57", "VE": "+58", "EC": "+593", "PE": "+51", "BO": "+591", "CL": "+56", "AR": "+54", "UY": "+598", "PY": "+595"
}

# СЛОВАРЬ НАЗВАНИЙ
COUNTRY_NAME_TO_CODE = {
    "RUSSIA": "RU", "UNITED STATES": "US", "USA": "US", "CANADA": "CA", "INDIA": "IN", "GERMANY": "DE", "FRANCE": "FR", "ITALY": "IT", "SPAIN": "ES", "UKRAINE": "UA", "KAZAKHSTAN": "KZ", "UZBEKISTAN": "UZ", "BELARUS": "BY", "TURKEY": "TR", "BRAZIL": "BR", "POLAND": "PL", "NETHERLANDS": "NL", "BELGIUM": "BE", "SWEDEN": "SE", "NORWAY": "NO", "FINLAND": "FI", "DENMARK": "DK", "SWITZERLAND": "CH", "AUSTRIA": "AT", "PORTUGAL": "PT", "GREECE": "GR", "CZECHIA": "CZ", "ROMANIA": "RO", "HUNGARY": "HU", "BULGARIA": "BG", "CROATIA": "HR", "SERBIA": "RS", "SLOVAKIA": "SK", "SLOVENIA": "SI", "LITHUANIA": "LT", "LATVIA": "LV", "ESTONIA": "EE", "MOLDOVA": "MD", "GEORGIA": "GE", "ARMENIA": "AM", "AZERBAIJAN": "AZ", "KYRGYZSTAN": "KG", "TAJIKISTAN": "TJ", "TURKMENISTAN": "TM", "MONGOLIA": "MN", "CHINA": "CN", "SOUTH KOREA": "KR", "THAILAND": "TH", "VIETNAM": "VN", "MALAYSIA": "MY", "INDONESIA": "ID", "PHILIPPINES": "PH", "SINGAPORE": "SG", "BANGLADESH": "BD", "PAKISTAN": "PK", "SRI LANKA": "LK", "NEPAL": "NP", "AFGHANISTAN": "AF", "IRAN": "IR", "IRAQ": "IQ", "SAUDI ARABIA": "SA", "UAE": "AE", "QATAR": "QA", "KUWAIT": "KW", "BAHRAIN": "BH", "OMAN": "OM", "JORDAN": "JO", "ISRAEL": "IL", "LEBANON": "LB", "SYRIA": "SY", "YEMEN": "YE", "EGYPT": "EG", "LIBYA": "LY", "TUNISIA": "TN", "ALGERIA": "DZ", "MOROCCO": "MA", "SUDAN": "SD", "ETHIOPIA": "ET", "KENYA": "KE", "TANZANIA": "TZ", "UGANDA": "UG", "NIGERIA": "NG", "GHANA": "GH", "IVORY COAST": "CI", "SENEGAL": "SN", "CAMEROON": "CM", "SOUTH AFRICA": "ZA", "ZIMBABWE": "ZW", "MOZAMBIQUE": "MZ", "ANGOLA": "AO", "ZAMBIA": "ZM", "MALAWI": "MW", "MADAGASCAR": "MG", "MEXICO": "MX", "GUATEMALA": "GT", "HONDURAS": "HN", "EL SALVADOR": "SV", "NICARAGUA": "NI", "COSTA RICA": "CR", "PANAMA": "PA", "CUBA": "CU", "DOMINICAN REPUBLIC": "DO", "HAITI": "HT", "JAMAICA": "JM", "TRINIDAD AND TOBAGO": "TT", "COLOMBIA": "CO", "VENEZUELA": "VE", "ECUADOR": "EC", "PERU": "PE", "BOLIVIA": "BO", "CHILE": "CL", "ARGENTINA": "AR", "URUGUAY": "UY", "PARAGUAY": "PY"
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
            if seller.get("positive_feedback", 0) < MIN_SELLER_REVIEWS: continue
                
            quality = item.get('telegram_quality_score') or 0
            if quality < MIN_QUALITY_SCORE: continue
                
            item_id = item.get("item_id", 0)
            item_info = await get_item_info(item_id)
            spamblock = bool(item_info.get("telegram_spamblock", False))
            
            country_raw = item.get("telegram_country") or item.get("origin") or "UNKNOWN"
            country_str = str(country_raw).upper().strip()
            
            country_code = COUNTRY_NAME_TO_CODE.get(country_str, country_str)
            prefix = PHONE_CODES.get(country_code, "+")
            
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
                "item_id": item_id, "price_rub": price_rub, "price_stars": price_stars,
                "country": country_code, "phone_prefix": prefix, "country_code": prefix,
                "description": "", "quality_score": quality, "age_days": age_days,
                "is_premium": is_premium, "premium_days": premium_days, "spamblock": spamblock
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
