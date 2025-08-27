"""
bot_state.py
Данные, хранилища, состояния, блокировки, логирование и базовые утилиты.
"""

import os
import time
import random
import re
from typing import Dict, Any, Optional

from config import (
    GROUP_TOKEN, USER_TOKEN,
    BONUS_FILE, CASHBACK_FILE, LOAN_FILE,
    PROMO_CODES_FILE, PROMO_CLAIMS_FILE,
    TASKS_FILE, TASK_PROGRESS_FILE,
    REVIEWS_FILE, COIN_ID
)
from utils import save_json, load_json, format_time_remaining, parse_amount

# ============ VK API (инициализация позже) ============
vk = None
user_vk = None

def init_state(vk_api, user_vk_api):
    global vk, user_vk
    vk = vk_api
    user_vk = user_vk_api

# ============ Файлы БД ============
ADMIN_FILE = 'admins_db.json'
SETTINGS_FILE = 'settings_db.json'
USERINFO_FILE = 'userinfo_db.json'
HOURLY_BONUS_FILE = 'hourly_bonus_db.json'
DAILY_BONUS_FILE = 'daily_bonus_db.json'
LOAN_REQUESTS_FILE = 'loan_requests_db.json'
ACTIVE_LOANS_FILE = 'active_loans_db.json'
PROFILE_SETTINGS_FILE = 'profile_settings_db.json'
USER_LOAN_INTEREST_FILE = 'user_loan_interest_db.json'
BLOCKED_USERS_FILE = 'blocked_users_db.json'
USER_DOSSIER_FILE = 'user_dossier_db.json'

OWNER_ID = COIN_ID

DEFAULT_SETTINGS = {
    "bot_mode": 2,
    "hourly_bonus_amount": 2500,
    "daily_bonus_amount": 15000,
    "bonus_min_total_bets": 1_000_000,
    "bonus_min_weekly_bets": 100_000,
    "cashback_percent": 2,
    "loan_min_loss": 10_000_000,
    "loan_percent": 5,
    "loan_daily_interest": 5,
    "loan_reminder_days": 3,
    "loan_reminder_interval_h": 24,
    "feat_bonus": 1,
    "feat_cashback": 1,
    "feat_loan": 1,
    "feat_coop": 1,
    "feat_users": 1,
    "feat_profile": 1,
    "feat_promo": 1,
    "feat_tasks": 1,
    "log_chat_id": 0,
    "loan_chat_id": 0,
    "inf_chat_id": 0,
    "rating_chat_id": 0,
    "repayment_url": "vk.com/redaimid",
    "repayment_text": "Для возврата долга отправьте сумму на vk.com/redaimid и напишите подтверждение.",
    "top_users_limit": 10
}

FEATURE_KEYS = {
    "feat_bonus": "Бонусы",
    "feat_cashback": "Кешбэк",
    "feat_loan": "Займы",
    "feat_coop": "Сотрудничество",
    "feat_users": "Пользователи",
    "feat_profile": "Профиль",
    "feat_promo": "Промокоды",
    "feat_tasks": "Задания"
}

DEFAULT_PROFILE_SETTINGS = {
    "show_balance": 1,
    "show_weekly_profit": 1,
    "show_total_bets": 1,
    "show_weekly_bets": 1,
    "show_wins_losses": 1,
    "show_loan_info": 1
}

DEFAULT_TASKS = {
    "daily_login": {
        "title": "Ежедневный вход",
        "description": "Зайди и получи награду.",
        "reward": 1000,
        "cooldown": 86400,
        "type": "daily"
    },
    "weekly_activity": {
        "title": "Активность недели",
        "description": "Зайди на выходных и получи бонус.",
        "reward": 5000,
        "cooldown": 604800,
        "type": "weekly"
    }
}

DEFAULT_PROMO_CODES = {
    "START": {"reward": 5000, "uses": 0, "max_uses": 100},
    "VIP": {"reward": 25000, "uses": 0, "max_uses": 10}
}

def _ensure(path, default):
    if not os.path.exists(path):
        save_json(path, default)

for _p,_d in [
    (BONUS_FILE, {}), (CASHBACK_FILE, {}), (LOAN_FILE, {}),
    (ADMIN_FILE, [OWNER_ID]), (SETTINGS_FILE, DEFAULT_SETTINGS),
    (USERINFO_FILE, {}), (HOURLY_BONUS_FILE, {}), (DAILY_BONUS_FILE, {}),
    (LOAN_REQUESTS_FILE, {}), (ACTIVE_LOANS_FILE, {}),
    (PROFILE_SETTINGS_FILE, DEFAULT_PROFILE_SETTINGS),
    (USER_LOAN_INTEREST_FILE, {}), (PROMO_CODES_FILE, DEFAULT_PROMO_CODES),
    (PROMO_CLAIMS_FILE, {}), (TASKS_FILE, DEFAULT_TASKS),
    (TASK_PROGRESS_FILE, {}), (REVIEWS_FILE, {}),
    (BLOCKED_USERS_FILE, {}), (USER_DOSSIER_FILE, {})
]:
    _ensure(_p,_d)

# ============ Загрузка ============
bonus_db = load_json(BONUS_FILE)
cashback_db = load_json(CASHBACK_FILE)
loan_db = load_json(LOAN_FILE)
userinfo_db = load_json(USERINFO_FILE)
admins = load_json(ADMIN_FILE)
settings = load_json(SETTINGS_FILE, DEFAULT_SETTINGS)
hourly_bonus_db = load_json(HOURLY_BONUS_FILE)
daily_bonus_db = load_json(DAILY_BONUS_FILE)
loan_requests_db = load_json(LOAN_REQUESTS_FILE)
active_loans_db = load_json(ACTIVE_LOANS_FILE)
profile_settings = load_json(PROFILE_SETTINGS_FILE, DEFAULT_PROFILE_SETTINGS)
user_loan_interest = load_json(USER_LOAN_INTEREST_FILE)
promo_codes_db = load_json(PROMO_CODES_FILE, DEFAULT_PROMO_CODES)
promo_claims_db = load_json(PROMO_CLAIMS_FILE)
tasks_db = load_json(TASKS_FILE, DEFAULT_TASKS)
task_progress_db = load_json(TASKS_FILE.replace("tasks_db","task_progress_db"), {})
reviews_db = load_json(REVIEWS_FILE)
blocked_users_db = load_json(BLOCKED_USERS_FILE)
user_dossier_db = load_json(USER_DOSSIER_FILE)

# ============ Save helpers ============
def save_settings(): save_json(SETTINGS_FILE, settings)
def save_userinfo_db(): save_json(USERINFO_FILE, userinfo_db)
def save_hourly(): save_json(HOURLY_BONUS_FILE, hourly_bonus_db)
def save_daily(): save_json(DAILY_BONUS_FILE, daily_bonus_db)
def save_admins(): save_json(ADMIN_FILE, admins)
def save_active_loans(): save_json(ACTIVE_LOANS_FILE, active_loans_db)
def save_loan_requests(): save_json(LOAN_REQUESTS_FILE, loan_requests_db)
def save_profile_settings(): save_json(PROFILE_SETTINGS_FILE, profile_settings)
def save_user_loan_interest(): save_json(USER_LOAN_INTEREST_FILE, user_loan_interest)
def save_promo_codes(): save_json(PROMO_CODES_FILE, promo_codes_db)
def save_promo_claims(): save_json(PROMO_CLAIMS_FILE, promo_claims_db)
def save_tasks(): save_json(TASKS_FILE, tasks_db)
def save_task_progress(): save_json(TASK_PROGRESS_FILE, task_progress_db)
def save_reviews(): save_json(REVIEWS_FILE, reviews_db)
def save_blocked_users(): save_json(BLOCKED_USERS_FILE, blocked_users_db)
def save_user_dossier(): save_json(USER_DOSSIER_FILE, user_dossier_db)

# ============ Состояния ============
admin_state: Dict[int, Optional[str]] = {}
user_state: Dict[int, dict] = {}
admin_temp: Dict[int, dict] = {}

# ============ Пользовательские утилиты ============
def is_admin(uid):
    return str(uid) in {str(a) for a in admins} or uid == OWNER_ID

def get_demo_mode(uid):
    return userinfo_db.get(str(uid), {}).get('demo_mode')

def set_demo_mode(uid, mode):
    u = userinfo_db.get(str(uid), {})
    if mode is None: u.pop('demo_mode', None)
    else: u['demo_mode'] = int(mode)
    userinfo_db[str(uid)] = u
    save_userinfo_db()

def get_effective_mode(uid):
    dm = get_demo_mode(uid)
    if dm is not None: return dm
    return settings.get("bot_mode", 2)

def user_tag(uid):
    rec = userinfo_db.get(str(uid), {})
    data = rec.get('data', {})
    name = data.get("name") or "Пользователь"
    safe = name.replace('[','').replace(']','').replace('|',' ')
    return f"[vk.com/id{uid}|{safe}]"

def get_user_name(uid):
    rec = userinfo_db.get(str(uid), {})
    return rec.get('data', {}).get('name') or f"id{uid}"

# ============ Блокировки ============
def is_user_blocked(uid, feature=None):
    bd = blocked_users_db.get(str(uid))
    if not bd: return False, ""
    until = bd.get("blocked_until")
    if until and time.time()>until:
        # Снятие истекшей
        bd.pop("blocked_until", None)
        if not bd.get("blocked_all") and not bd.get("blocked_features"):
            blocked_users_db.pop(str(uid), None)
            save_blocked_users()
        else:
            blocked_users_db[str(uid)] = bd
            save_blocked_users()
        return False,""
    if bd.get("blocked_all"):
        return True, bd.get("block_reason","Заблокировано.")
    if feature and feature in bd.get("blocked_features", []):
        return True, bd.get("block_reason", f"Функция '{feature}' недоступна.")
    return False,""

def block_user(uid, reason="", block_all=False, features=None, duration_days=None):
    if features is None: features=[]
    rec = blocked_users_db.get(str(uid), {})
    rec.setdefault("blocked_features", [])
    for f in features:
        if f not in rec["blocked_features"]:
            rec["blocked_features"].append(f)
    rec["blocked_all"] = block_all or rec.get("blocked_all", False)
    if reason: rec["block_reason"] = reason
    if duration_days:
        rec["blocked_until"] = time.time()+duration_days*86400
    blocked_users_db[str(uid)] = rec
    save_blocked_users()
    return True

def unblock_user(uid, feature=None):
    rec = blocked_users_db.get(str(uid))
    if not rec: return False
    if feature:
        feats = rec.get("blocked_features", [])
        if feature in feats:
            feats.remove(feature)
            rec["blocked_features"] = feats
            if not feats and not rec.get("blocked_all"):
                blocked_users_db.pop(str(uid),None)
            else:
                blocked_users_db[str(uid)] = rec
            save_blocked_users()
            return True
        return False
    blocked_users_db.pop(str(uid), None)
    save_blocked_users()
    return True

def blocked_user_status(uid):
    rec = blocked_users_db.get(str(uid))
    if not rec: return "Не заблокирован."
    parts=[]
    if rec.get("blocked_all"): parts.append("Полная блокировка")
    feats = rec.get("blocked_features", [])
    if feats: parts.append("Фичи: "+",".join(feats))
    if rec.get("block_reason"): parts.append("Причина: "+rec["block_reason"])
    if rec.get("blocked_until"):
        left=int(rec["blocked_until"]-time.time())
        if left>0: parts.append("До разблокировки: "+format_time_remaining(left))
    return "\n".join(parts)

# ============ Логирование ============
def _chat_send(chat_id, msg, keyboard=None):
    if not chat_id: return
    params = {"peer_id": int(chat_id), "random_id": random.randint(1,999_999), "message": msg}
    if keyboard: params['keyboard']=keyboard
    try:
        vk.messages.send(**params)
    except Exception as e:
        print("Ошибка отправки в чат:", e)

def log_action(txt):
    _chat_send(settings.get("log_chat_id",0), txt)

def log_loan_request(txt, keyboard=None):
    chat_id = settings.get("loan_chat_id",0) or settings.get("log_chat_id",0)
    _chat_send(chat_id, txt, keyboard=keyboard)

def log_review_request(txt, keyboard=None):
    chat_id = settings.get("inf_chat_id",0) or settings.get("log_chat_id",0)
    _chat_send(chat_id, txt, keyboard=keyboard)

def log_rating_confirmation(txt, keyboard=None):
    chat_id = settings.get("rating_chat_id",0) or settings.get("log_chat_id",0)
    _chat_send(chat_id, txt, keyboard=keyboard)

# ============ Общая отправка пользователю ============
def send_message(uid, msg, keyboard=None):
    params = {"user_id": int(uid), "random_id": random.randint(1,999_999), "message": msg}
    if keyboard: params['keyboard']=keyboard
    try:
        vk.messages.send(**params)
    except Exception as e:
        print("Ошибка отправки:", e)

# ============ Доступ к фичам ============
def feature_enabled(uid, key):
    blocked, reason = is_user_blocked(uid, key)
    if blocked: return False, reason
    mode = get_effective_mode(uid)
    if mode == 4:
        return False, "Режим 'Мёртвая рука' временно недоступен."
    if mode == 1 and not is_admin(uid):
        return False, "Только для админов."
    if mode == 3 and settings.get(key,0)!=1:
        return False, "Функция в разработке."
    return True, "OK"
