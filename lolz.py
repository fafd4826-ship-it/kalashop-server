import httpx
from config import LOLZTEAM_TOKEN, PROXY_URL

BASE_URL = "https://api.lzt.market"
HEADERS = {
    "Authorization": f"Bearer {LOLZTEAM_TOKEN}",
    "Accept": "application/json",
    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36"
}

def get_client():
    if PROXY_URL and PROXY_URL != "":
        return httpx.AsyncClient(proxy=PROXY_URL, timeout=20.0)
    return httpx.AsyncClient(timeout=20.0)

async def search_telegram(country: str = None, query: str = None):
    params = {}
    if country: params["country"] = country
    if query: params["keyword"] = query
    
    all_items = []
    async with get_client() as client:
        for page in range(1, 11):
            try:
                params["page"] = page
                r = await client.get(f"{BASE_URL}/telegram", headers=HEADERS, params=params)
                if r.status_code != 200: break
                data = r.json()
                items = data.get("items", [])
                if not items: break
                all_items.extend(items)
            except: break
    return all_items

async def fast_buy(item_id: int, price: float):
    async with get_client() as client:
        try:
            payload = {"price": float(price), "buy_without_validation": 1}
            r = await client.post(f"{BASE_URL}/{item_id}/fast-buy", headers=HEADERS, json=payload)
            
            if r.status_code != 200:
                # Пытаемся достать точную ошибку из ответа Lolzteam
                try:
                    error_data = r.json()
                    errors = error_data.get("errors", [])
                    if errors:
                        # Очищаем от HTML тегов, если они есть
                        error_msg = errors[0].replace("<b>", "").replace("</b>", "").replace("<a href=\"market/balance/deposit\">", "").replace("</a>", "")
                        raise Exception(f"Lolzteam: {error_msg}")
                except:
                    pass
                
                # Если не получилось распарсить, выдаем статус
                if r.status_code == 402: raise Exception("НЕДОСТАТОЧНО СРЕДСТВ на балансе Маркета.")
                raise Exception(f"Ошибка API ({r.status_code}): {r.text}")
                
            return r.json()
        except httpx.TimeoutException:
            raise Exception("Сервер Lolzteam не ответил вовремя (таймаут).")

async def get_item_info(item_id: int):
    async with get_client() as client:
        try:
            r = await client.get(f"{BASE_URL}/{item_id}", headers=HEADERS)
            if r.status_code == 200:
                return r.json().get("item", {})
            return {}
        except:
            return {}

async def get_telegram_code(item_id: int):
    async with get_client() as client:
        try:
            r = await client.post(f"{BASE_URL}/{item_id}/telegram-code", headers=HEADERS)
            if r.status_code != 200: return f"Ошибка API: {r.text}"
            data = r.json()
            return data.get("code", "Код не найден")
        except:
            return "Ошибка сети"

async def get_lolz_balance():
    async with get_client() as client:
        try:
            r = await client.get(f"{BASE_URL}/me", headers=HEADERS)
            if r.status_code == 200:
                data = r.json()
                if "user" in data and "balance" in data["user"]:
                    return float(data["user"]["balance"])
                elif "balance" in data:
                    return float(data["balance"])
            return 0.0
        except:
            return 0.0
