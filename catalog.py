import math
import time
import re
from apscheduler.schedulers.asyncio import AsyncIOScheduler
from lolz import search_telegram, get_item_info
from config import MIN_SELLER_REVIEWS, STAR_RATE_RUB, MIN_QUALITY_SCORE

CATALOG = []

# ПОЛНЫЙ СЛОВАРЬ КОДОВ СТРАН (БОЛЕЕ 200 СТРАН)
PHONE_CODES = {
    "AF": "+93", "AL": "+355", "DZ": "+213", "AS": "+1-684", "AD": "+376", "AO": "+244", "AI": "+1-264", "AQ": "+672", "AG": "+1-268", "AR": "+54", "AM": "+374", "AW": "+297", "AU": "+61", "AT": "+43", "AZ": "+994",
    "BS": "+1-242", "BH": "+973", "BD": "+880", "BB": "+1-246", "BY": "+375", "BE": "+32", "BZ": "+501", "BJ": "+229", "BM": "+1-441", "BT": "+975", "BO": "+591", "BA": "+387", "BW": "+267", "BR": "+55", "IO": "+246", "VG": "+1-284", "BN": "+673", "BG": "+359", "BF": "+226", "BI": "+257",
    "KH": "+855", "CM": "+237", "CA": "+1", "CV": "+238", "KY": "+1-345", "CF": "+236", "TD": "+235", "CL": "+56", "CN": "+86", "CX": "+61", "CC": "+61", "CO": "+57", "KM": "+269", "CG": "+242", "CD": "+243", "CK": "+682", "CR": "+506", "CI": "+225", "HR": "+385", "CU": "+53", "CW": "+599", "CY": "+357", "CZ": "+420",
    "DK": "+45", "DJ": "+253", "DM": "+1-767", "DO": "+1-809", "EC": "+593", "EG": "+20", "SV": "+503", "GQ": "+240", "ER": "+291", "EE": "+372", "ET": "+251",
    "FK": "+500", "FO": "+298", "FJ": "+679", "FI": "+358", "FR": "+33", "PF": "+689",
    "GA": "+241", "GM": "+220", "GE": "+995", "DE": "+49", "GH": "+233", "GI": "+350", "GR": "+30", "GL": "+299", "GD": "+1-473", "GU": "+1-671", "GT": "+502", "GG": "+44-1481", "GN": "+224", "GW": "+245", "GY": "+592",
    "HT": "+509", "HN": "+504", "HK": "+852", "HU": "+36",
    "IS": "+354", "IN": "+91", "ID": "+62", "IR": "+98", "IQ": "+964", "IE": "+353", "IM": "+44-1624", "IL": "+972", "IT": "+39",
    "JM": "+1-876", "JP": "+81", "JE": "+44-1534", "JO": "+962",
    "KZ": "+7", "KE": "+254", "KI": "+686", "KP": "+850", "KR": "+82", "KW": "+965", "KG": "+996",
    "LA": "+856", "LV": "+371", "LB": "+961", "LS": "+266", "LR": "+231", "LY": "+218", "LI": "+423", "LT": "+370", "LU": "+352",
    "MO": "+853", "MK": "+389", "MG": "+261", "MW": "+265", "MY": "+60", "MV": "+960", "ML": "+223", "MT": "+356", "MH": "+692", "MR": "+222", "MU": "+230", "YT": "+262", "MX": "+52", "FM": "+691", "MD": "+373", "MC": "+377", "MN": "+976", "ME": "+382", "MS": "+1-664", "MA": "+212", "MZ": "+258", "MM": "+95",
    "NA": "+264", "NR": "+674", "NP": "+977", "NL": "+31", "NC": "+687", "NZ": "+64", "NI": "+505", "NE": "+227", "NG": "+234", "NU": "+683", "NF": "+672", "MP": "+1-670", "NO": "+47",
    "OM": "+968",
    "PK": "+92", "PW": "+680", "PS": "+970", "PA": "+507", "PG": "+675", "PY": "+595", "PE": "+51", "PH": "+63", "PN": "+64", "PL": "+48", "PT": "+351", "PR": "+1-787",
    "QA": "+974",
    "RE": "+262", "RO": "+40", "RU": "+7", "RW": "+250",
    "BL": "+590", "SH": "+290", "KN": "+1-869", "LC": "+1-758", "MF": "+590", "PM": "+508", "VC": "+1-784", "WS": "+685", "SM": "+378", "ST": "+239", "SA": "+966", "SN": "+221", "RS": "+381", "SC": "+248", "SL": "+232", "SG": "+65", "SX": "+1-721", "SK": "+421", "SI": "+386", "SB": "+677", "SO": "+252", "ZA": "+27", "SS": "+211", "ES": "+34", "LK": "+94", "SD": "+249", "SR": "+597", "SJ": "+47", "SZ": "+268", "SE": "+46", "CH": "+41", "SY": "+963",
    "TW": "+886", "TJ": "+992", "TZ": "+255", "TH": "+66", "TL": "+670", "TG": "+228", "TK": "+690", "TO": "+676", "TT": "+1-868", "TN": "+216", "TR": "+90", "TM": "+993", "TC": "+1-649", "TV": "+688",
    "UG": "+256", "UA": "+380", "AE": "+971", "GB": "+44", "US": "+1", "UY": "+598", "UZ": "+998",
    "VU": "+678", "VA": "+379", "VE": "+58", "VN": "+84", "VI": "+1-340",
    "WF": "+681", "EH": "+212",
    "YE": "+967",
    "ZM": "+260", "ZW": "+263"
}

# СЛОВАРЬ ДЛЯ ПЕРЕВОДА НАЗВАНИЙ В КОД
COUNTRY_NAME_TO_CODE = {
    "RUSSIA": "RU", "UNITED STATES": "US", "USA": "US", "CANADA": "CA", "INDIA": "IN",
    "GERMANY": "DE", "FRANCE": "FR", "ITALY": "IT", "SPAIN": "ES", "UKRAINE": "UA",
    "KAZAKHSTAN": "KZ", "UZBEKISTAN": "UZ", "BELARUS": "BY", "TURKEY": "TR", "BRAZIL": "BR",
    "POLAND": "PL", "NETHERLANDS": "NL", "BELGIUM": "BE", "SWEDEN": "SE", "NORWAY": "NO",
    "FINLAND": "FI", "DENMARK": "DK", "SWITZERLAND": "CH", "AUSTRIA": "AT", "PORTUGAL": "PT",
    "GREECE": "GR", "CZECHIA": "CZ", "ROMANIA": "RO", "HUNGARY": "HU", "BULGARIA": "BG",
    "CROATIA": "HR", "SERBIA": "RS", "SLOVAKIA": "SK", "SLOVENIA": "SI", "LITHUANIA": "LT",
    "LATVIA": "LV", "ESTONIA": "EE", "MOLDOVA": "MD", "GEORGIA": "GE", "ARMENIA": "AM",
    "AZERBAIJAN": "AZ", "KYRGYZSTAN": "KG", "TAJIKISTAN": "TJ", "TURKMENISTAN": "TM",
    "MONGOLIA": "MN", "CHINA": "CN", "SOUTH KOREA": "KR", "THAILAND": "TH", "VIETNAM": "VN",
    "MALAYSIA": "MY", "INDONESIA": "ID", "PHILIPPINES": "PH", "SINGAPORE": "SG",
    "BANGLADESH": "BD", "PAKISTAN": "PK", "SRI LANKA": "LK", "NEPAL": "NP", "AFGHANISTAN": "AF",
    "IRAN": "IR", "IRAQ": "IQ", "SAUDI ARABIA": "SA", "UAE": "AE", "QATAR": "QA",
    "KUWAIT": "KW", "BAHRAIN": "BH", "OMAN": "OM", "JORDAN": "JO", "ISRAEL": "IL",
    "LEBANON": "LB", "SYRIA": "SY", "YEMEN": "YE", "EGYPT": "EG", "LIBYA": "LY",
    "TUNISIA": "TN", "ALGERIA": "DZ", "MOROCCO": "MA", "SUDAN": "SD", "ETHIOPIA": "ET",
    "KENYA": "KE", "TANZANIA": "TZ", "UGANDA": "UG", "NIGERIA": "NG", "GHANA": "GH",
    "IVORY COAST": "CI", "SENEGAL": "SN", "CAMEROON": "CM", "SOUTH AFRICA": "ZA",
    "ZIMBABWE": "ZW", "MOZAMBIQUE": "MZ", "ANGOLA": "AO", "ZAMBIA": "ZM", "MALAWI": "MW",
    "MADAGASCAR": "MG", "MEXICO": "MX", "GUATEMALA": "GT", "HONDURAS": "HN",
    "EL SALVADOR": "SV", "NICARAGUA": "NI", "COSTA RICA": "CR", "PANAMA": "PA",
    "CUBA": "CU", "DOMINICAN REPUBLIC": "DO", "HAITI": "HT", "JAMAICA": "JM",
    "TRINIDAD AND TOBAGO": "TT", "COLOMBIA": "CO", "VENEZUELA": "VE", "ECUADOR": "EC",
    "PERU": "PE", "BOLIVIA": "BO", "CHILE": "CL", "ARGENTINA": "AR", "URUGUAY": "UY",
    "PARAGUAY": "PY"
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
            country_str = str(country_raw).upper().strip()
            
            # Переводим название в код (если это не код)
            country_code = COUNTRY_NAME_TO_CODE.get(country_str, country_str)
            
            # Принудительно подставляем код страны из словаря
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
                "item_id": item_id, 
                "price_rub": price_rub, 
                "price_stars": price_stars,
                "country": country_code, # Сохраняем код страны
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
