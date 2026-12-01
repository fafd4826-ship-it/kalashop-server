from pymongo import MongoClient
from config import MONGO_URL
import datetime
import certifi

client = MongoClient(MONGO_URL, tlsCAFile=certifi.where())
db = client['kalashop']
users_col = db['users']
promos_col = db['promos']

def get_user(user_id):
    uid = str(user_id)
    user = users_col.find_one({"_id": uid})
    if not user:
        user = {"_id": uid, "balance": 0, "purchases": [], "referrals": [], "referred_by": None, "referral_earnings": 0}
        users_col.insert_one(user)
    return user

def update_balance(user_id, amount):
    users_col.update_one({"_id": str(user_id)}, {"$inc": {"balance": amount}}, upsert=True)

def add_referral(user_id, referrer_id):
    # Записываем, кто пригласил
    users_col.update_one({"_id": str(user_id)}, {"$set": {"referred_by": str(referrer_id)}})
    # Добавляем юзера в список рефералов пригласившего
    users_col.update_one({"_id": str(referrer_id)}, {"$push": {"referrals": str(user_id)}})

def add_purchase(user_id, username, item_id, price, phone):
    purchase = {
        "item_id": item_id, "price": price, "phone": phone,
        "date": datetime.datetime.now().strftime("%d.%m.%Y %H:%M")
    }
    users_col.update_one({"_id": str(user_id)}, {"$push": {"purchases": purchase}}, upsert=True)
    users_col.update_one({"_id": str(user_id)}, {"$set": {"username": username}})
    
    # Начисляем 2% рефереру
    user = get_user(user_id)
    referrer = user.get("referred_by")
    if referrer:
        bonus = round(price * 0.02)
        if bonus > 0:
            update_balance(referrer, bonus)
            users_col.update_one({"_id": str(referrer)}, {"$inc": {"referral_earnings": bonus}})

def get_user_purchases(user_id):
    user = get_user(user_id)
    return user.get("purchases", [])

def create_promo(code, amount, uses):
    promos_col.update_one({"_id": code.upper()}, {"$set": {"amount": amount, "uses_left": uses}}, upsert=True)

def use_promo(code):
    code = code.upper()
    promo = promos_col.find_one({"_id": code})
    if promo and promo["uses_left"] > 0:
        promos_col.update_one({"_id": code}, {"$inc": {"uses_left": -1}})
        return promo["amount"]
    return None

def get_all_users():
    return [user["_id"] for user in users_col.find({})]
