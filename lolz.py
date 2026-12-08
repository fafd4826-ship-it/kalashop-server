import httpx
import re
import asyncio
import io
import qrcode
from config import LOLZTEAM_TOKEN, PROXY_URL

BASE_URL = "https://api.lzt.market"
HEADERS = {
    "Authorization": f"Bearer {LOLZTEAM_TOKEN}",
    "Accept": "application/json",
    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36"
}

def get_client():
    return httpx.AsyncClient(proxy=PROXY_URL, timeout=40.0)

async def get_balance_id():
    async with get_client() as client:
        try:
            r = await client.get(f"{BASE_URL}/me", headers=HEADERS)
            if r.status_code == 200:
                data = r.json()
                if "user" in data and "balances" in data["user"]:
                    for b in data["user"]["balances"]:
                        if not b.get("custom_title"):
                            return b.get("balance_id")
                return None
        except:
            return None

async def search_telegram(country: str = None, query: str = None):
    params = {}
    if country: params["country"] = country
    if query: params["keyword"] = query
    
    all_items = []
    async with get_client() as client:
        for page in range(1, 26):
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
            balance_id = await get_balance_id()
            payload = {"price": float(price)}
            if balance_id: payload["balance_id"] = balance_id

            r = await client.post(f"{BASE_URL}/{item_id}/fast-buy", headers=HEADERS, json=payload)
            if r.status_code != 200:
                error_msg = "Неизвестная ошибка"
                try:
                    error_data = r.json()
                    if "errors" in error_data and error_data["errors"]:
                        error_msg = error_data["errors"][0]
                        error_msg = re.sub(r'<[^>]+>', '', error_msg)
                except: pass
                raise Exception(f"{error_msg} (Код {r.status_code})")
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

# НОВАЯ ФУНКЦИЯ ДЛЯ QR-ВХОДА
async def get_qr_login(item_id: int):
    async with get_client() as client:
        try:
            r = await client.post(f"{BASE_URL}/{item_id}/qr-login", headers=HEADERS, json={})
            
            if r.status_code == 200:
                data = r.json()
                token = data.get("token") or data.get("data", {}).get("token")
                
                if token:
                    login_url = f"tg://login?token={token}"
                    
                    qr = qrcode.QRCode(version=1, box_size=10, border=4)
                    qr.add_data(login_url)
                    qr.make(fit=True)
                    img = qr.make_image(fill_color="black", back_color="white")
                    
                    buf = io.BytesIO()
                    img.save(buf, format="PNG")
                    buf.seek(0)
                    
                    return {"url": login_url, "qr_image": buf}
                
            return {"error": f"Ошибка API: {r.text}"}
        except Exception as e:
            return {"error": f"Ошибка сети: {e}"}

async def get_telegram_code(item_id: int):
    async with get_client() as client:
        for attempt in range(5):
            try:
                r = await client.get(f"{BASE_URL}/{item_id}/telegram-login-code", headers=HEADERS)
                if r.status_code == 200:
                    code = r.json().get("code")
                    if code: return code
                if attempt == 1: 
                    await client.post(f"{BASE_URL}/{item_id}/telegram-reset-authorizations", headers=HEADERS)
                await asyncio.sleep(3)
            except: await asyncio.sleep(3)
    return "Код не получен. Подождите минуту и нажмите 'Запросить еще раз'."

async def get_telegram_code_by_phone(phone: str):
    clean_phone = re.sub(r'\D', '', phone)
    async with get_client() as client:
        try:
            r = await client.get(f"{BASE_URL}/user/items", headers=HEADERS, params={"filter": "telegram", "pmax": 10000})
            if r.status_code == 200:
                items = r.json().get("items", [])
                for item in items:
                    item_phone = str(item.get("telegram_phone", "")).replace("+", "")
                    if clean_phone in item_phone or item_phone in clean_phone:
                        return await get_telegram_code(item["item_id"])
            return f"Аккаунт с номером {phone} не найден."
        except Exception as e:
            return f"Ошибка: {e}"

async def get_lolz_balance():
    async with get_client() as client:
        try:
            r = await client.get(f"{BASE_URL}/me", headers=HEADERS)
            if r.status_code == 200:
                data = r.json()
                if "user" in data and "balances" in data["user"]:
                    for b in data["user"]["balances"]:
                        if not b.get("custom_title"):
                            return float(b["balance"])
                elif "user" in data and "balance" in data["user"]:
                    return float(data["user"]["balance"])
            return 0.0
        except:
            return 0.0
