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

def save_username(user_id, username):
    if username:
        users_col.update_one({"_id": str(user_id)}, {"$set": {"username": username}}, upsert=True)

def add_referral(user_id, referrer_id):
    users_col.update_one({"_id": str(user_id)}, {"$set": {"referred_by": str(referrer_id)}})
    users_col.update_one({"_id": str(referrer_id)}, {"$push": {"referrals": str(user_id)}})

def add_purchase(user_id, username, item_id, price, phone):
    purchase = {
        "item_id": item_id, "price": price, "phone": phone,
        "date": datetime.datetime.now().strftime("%d.%m.%Y %H:%M")
    }
    users_col.update_one({"_id": str(user_id)}, {"$push": {"purchases": purchase}}, upsert=True)
    if username and username != "unknown":
        users_col.update_one({"_id": str(user_id)}, {"$set": {"username": username}})
    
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

# НОВЫЕ ФУНКЦИИ ДЛЯ АДМИНКИ
def get_all_users_with_names():
    users = users_col.find({})
    result = []
    for u in users:
        result.append({
            "id": u["_id"],
            "username": u.get("username", None)
        })
    return result

def get_all_purchases():
    users = users_col.find({})
    result = []
    for u in users:
        for p in u.get("purchases", []):
            result.append({
                "buyer": u.get("username", u["_id"]),
                "price": p.get("price", 0),
                "date": p.get("date", "")
            })
    return result
