import os
import json
import time
import requests
import random
import re
from datetime import datetime
from typing import Optional

# ========= Общие JSON утилиты =========
def save_json(path, data):
    tmp = f"{path}.tmp"
    with open(tmp, 'w', encoding='utf-8') as f:
        json.dump(data, f, ensure_ascii=False, indent=2)
    os.replace(tmp, path)

def load_json(path, default=None):
    if default is None:
        default = {}
    if not os.path.exists(path):
        save_json(path, default)
    try:
        with open(path, 'r', encoding='utf-8') as f:
            return json.load(f)
    except:
        return default

# ========= Форматирование =========
def format_number(n):
    try:
        return f"{int(n):,}".replace(",", " ")
    except:
        return str(n)

def format_time_remaining(seconds):
    seconds = int(seconds)
    if seconds <= 0:
        return "0с"
    d, rem = divmod(seconds, 86400)
    h, rem2 = divmod(rem, 3600)
    m, s = divmod(rem2, 60)
    if d:
        return f"{d}д {h}ч"
    if h:
        return f"{h}ч {m}м"
    if m:
        return f"{m}м {s}с"
    return f"{s}с"

def star_bar(avg: float):
    if avg <= 0:
        return "—"
    filled = int(round(avg))
    filled = max(1, min(filled, 5))
    return "⭐" * filled + "☆" * (5 - filled)

# ========= Парсер сокращённых сумм =========
_AMOUNT_SUFFIXES = {
    'к': 1_000, 'k': 1_000,
    'кк': 1_000_000, 'kk': 1_000_000,
    'м': 1_000_000, 'm': 1_000_000,
    'мил': 1_000_000, 'милл': 1_000_000, 'млн': 1_000_000
}

def parse_amount(text: str):
    s = text.lower().strip().replace(' ', '')
    if re.fullmatch(r'\d+', s):
        try: return int(s)
        except: return None
    m = re.fullmatch(r'(\d+(?:[.,]\d+)?)([a-zа-я]+)', s)
    if not m: return None
    num_part = m.group(1).replace(',', '.')
    suf = m.group(2)
    mult = _AMOUNT_SUFFIXES.get(suf)
    if suf in ('кк', 'kk'): mult = 1_000_000
    if not mult: return None
    try:
        return int(float(num_part) * mult)
    except:
        return None

# ========= API: user info =========
def fetch_user_info_api(user_id):
    from config import INFO_API_ENDPOINT, INFO_API_TOKEN
    try:
        resp = requests.post(
            INFO_API_ENDPOINT,
            json={"access_token": INFO_API_TOKEN, "user_id": str(user_id)},
            timeout=10
        )
        if not resp.ok:
            print(f"[INFO_API] HTTP {resp.status_code}: {resp.text}")
            return None
        js = resp.json()
        if js.get("status") != "success":
            print(f"[INFO_API] Fail: {js}")
            return None
        data = js.get("data", {})
        user = {
            "user_id": data.get("user_id"),
            "name": data.get("name") or "Пользователь",
            "balance": data.get("balance", 0),
            "total_won": data.get("total_win", 0),
            "total_lost": data.get("total_lost", 0),
            "total_rates": data.get("total_rates", 0),
            "total_bets": data.get("total_rates_amount", 0),
            "week_win": data.get("week_win", 0),
            "week_lost": data.get("week_lost", 0),
            "week_rates": data.get("week_rates", 0),
        }
        user["weekly_profit"] = user["week_win"] - user["week_lost"]
        avg_rate = 0
        if user["total_rates"] > 0:
            avg_rate = user["total_bets"] / user["total_rates"]
        user["weekly_bets"] = int(avg_rate * user["week_rates"])
        return user
    except Exception as e:
        print(f"❌ Ошибка запроса info_user: {e}")
        return None

def need_update_cached(record_ts, ttl=600):
    return (time.time() - record_ts) > ttl

def get_user_info(user_id, cache_db, save_cache_cb, force=False):
    sid = str(user_id)
    rec = cache_db.get(sid)
    if (not force) and rec and not need_update_cached(rec.get("timestamp", 0)):
        return rec["data"]
    data = fetch_user_info_api(user_id)
    if data:
        cache_db[sid] = {"timestamp": time.time(), "data": data}
        save_cache_cb()
    return data

# ========= Финансовые расчеты =========
def calculate_cashback(weekly_profit, cashback_percent):
    if weekly_profit >= 0:
        return 0
    if cashback_percent > 1:
        cashback_percent /= 100.0
    return int(abs(weekly_profit) * cashback_percent)

def calculate_loan(total_won, total_lost, min_loss, loan_percent):
    if loan_percent > 1:
        loan_percent /= 100.0
    diff = total_lost - total_won
    if diff <= min_loss:
        return 0
    return int(diff * loan_percent)

def calculate_daily_interest(principal, days, daily_percent):
    if daily_percent > 1:
        daily_percent /= 100.0
    if days <= 0:
        return 0
    return int(principal * daily_percent * days)

# ========= Coins =========
def send_coins(recipient_id, amount):
    try:
        from config import COIN_API, COIN_ID, COIN_TOKEN
        payload = {
            "user_id": COIN_ID,
            "token": COIN_TOKEN,
            "recipient_id": int(recipient_id),
            "amount": int(amount)
        }
        print(f"💰 Перевод {amount} → id{recipient_id}")
        r = requests.post(COIN_API, json=payload, timeout=10)
        if r.ok:
            print("✅ Успешно")
            return True
        print(f"⚠️ Ошибка API: {r.status_code} {r.text}")
        return False
    except Exception as e:
        print(f"❌ Ошибка перевода: {e}")
        return False

# ========= Временные утилиты бонусов =========
def get_remaining(last_ts, interval_sec):
    if not last_ts:
        return 0
    elapsed = time.time() - last_ts
    return 0 if elapsed >= interval_sec else interval_sec - elapsed

def get_hourly_remaining(record):
    ts = (record or {}).get("timestamp")
    return get_remaining(ts, 3600)

def get_daily_remaining(record):
    ts = (record or {}).get("timestamp")
    return get_remaining(ts, 86400)

# ========= Капча =========
EMOJI_POOL = ["🌹", "🍀", "💎", "🎯", "🎲", "🧊", "🔑", "⭐", "🔥", "⚡"]
EMOJI_NAMES = {
    "🌹": "РОЗА",
    "🍀": "КЛЕВЕР",
    "💎": "АЛМАЗ",
    "🎯": "МИШЕНЬ",
    "🎲": "КУБИК",
    "🧊": "ЛЁД",
    "🔑": "КЛЮЧ",
    "⭐": "ЗВЕЗДА",
    "🔥": "ОГОНЬ",
    "⚡": "МОЛНИЯ"
}

def build_captcha_keyboard():
    target = random.choice(EMOJI_POOL)
    choices = random.sample(EMOJI_POOL, k=6)
    if target not in choices:
        choices[random.randint(0, 5)] = target
    random.shuffle(choices)
    return choices, target, EMOJI_NAMES.get(target, "СИМВОЛ")

# ========= Промокоды =========
def normalize_promo(code: str):
    return code.strip().upper()

def is_promo_valid(promo_obj):
    if not promo_obj:
        return False
    max_uses = promo_obj.get("max_uses")
    uses = promo_obj.get("uses", 0)
    if max_uses is not None and uses >= max_uses:
        return False
    return True

def apply_promo(promo_codes_db, promo_claims_db, code, user_id):
    norm = normalize_promo(code)
    p = promo_codes_db.get(norm)
    if not p:
        return False, "❌ Промокод не найден.", 0
    if not is_promo_valid(p):
        return False, "❌ Промокод исчерпан.", 0
    if norm in promo_claims_db.get(str(user_id), []):
        return False, "⚠️ Уже активирован.", 0
    reward = p.get("reward", 0)
    p['uses'] = p.get('uses', 0) + 1
    arr = promo_claims_db.get(str(user_id), [])
    arr.append(norm)
    promo_claims_db[str(user_id)] = arr
    return True, f"✅ Промокод активирован! Начисление: {format_number(reward)}", reward

# ========= Задания =========
def task_is_available(task_def, progress_entry):
    if not progress_entry:
        return True, 0
    cd = task_def.get("cooldown", 0)
    last = progress_entry.get("last_claim", 0)
    remain = cd - (time.time() - last)
    if remain <= 0:
        return True, 0
    return False, remain

# ========= VK ID helpers =========
def extract_user_id_from_text(text: str):
    t = text.strip()
    # vk.com/id123
    m = re.search(r'vk\.com/(id\d+|[A-Za-z0-9_.]+)', t)
    if m:
        part = m.group(1)
        if part.startswith("id") and part[2:].isdigit():
            return int(part[2:])
        # username case — return special marker to resolve later
        return part  # username string
    if t.isdigit():
        return int(t)
    return None

def resolve_username(user_vk, username_or_id) -> Optional[int]:
    if isinstance(username_or_id, int):
        return username_or_id
    if isinstance(username_or_id, str) and username_or_id.startswith("id") and username_or_id[2:].isdigit():
        return int(username_or_id[2:])
    if isinstance(username_or_id, str):
        try:
            data = user_vk.users.get(user_ids=username_or_id)
            if data and isinstance(data, list):
                return int(data[0]['id'])
        except Exception:
            return None
    return None
