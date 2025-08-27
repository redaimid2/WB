# -*- coding: utf-8 -*-
"""
config.py

Единый конфиг проекта WildBack / WildBank

Содержит:
 - VK токены
 - Параметры API монет
 - Endpoint статистики
 - Пути всех файлов БД
 - Базовые константы рейтингов / рангов
 - Ограничения длины текстов
 - Параметры рассылок
 - Черновые настройки рефералов и т.п.

ВНИМАНИЕ: файл содержит чувствительные токены — не публиковать публично.
"""

# === VK API ТОКЕНЫ ===
GROUP_TOKEN = 'vk1.a.suh0QOE6jfCCj4LwWkGTyvV6UqNHZsHVYeaTdLdP8uF2OSD5hmU3a2qOHeeB557icXtiTqQj6tBDY_TCUElkZLXFYi0CTUQmi1mOWuPP1tXnYyco-gBYYpGQEipbeOexwTUrlwdzuyC7dLjvyWpk-1OoFbmsuMHflJkf6Nj_2pg7i3_ilN6nyPz5-SAYZQN_fuDLTLIlfMDvQA_40tethw'
USER_TOKEN  = 'vk1.a.0iNpSvfj9wqtvOw_QoMSdZQJM-KRIa14ZQ-X2EU5PbxCJN1HKSp6ht_4OC2F0oSvwkQP2w1X8J0KbY3z_2rqy4LNf6p7AHOstzYIbUe6ek6TStSs61BYKKbz0o6cGpN9DAsUQfEzdZAekgiHS1NS2YgCmyawInYx4lgX6Sc-cFJWuV2bYNu3UCSGY7atc9hq42IdJ8jHDArD89wYGn6nIQ'

# === Монеты / внутренняя экономика ===
COIN_API   = 'http://5.129.200.31/send'
COIN_ID    = 376393143
COIN_TOKEN = 'b1EFYr5b13Wyq1W268186FxtfGlOsiCIyDOu3tHOhW7Vs1eQLs'

# === Backend API статистики ===
INFO_API_ENDPOINT = 'http://5.129.200.31/info_user'
INFO_API_TOKEN    = 'bffbd345d6ccbd26edd872ef893b6073'

# === Легаси (если где-то всё ещё дергается) ===
INFO_PUBLIC_ID = -230337139  # старый паблик для user_info (можно удалить если не нужен)

# === Основные файлы БД (старые) ===
BONUS_FILE        = 'bonus_db.json'
CASHBACK_FILE     = 'cashback_db.json'
LOAN_FILE         = 'loan_db.json'
USERINFO_FILE     = 'userinfo_db.json'          # кэш профилей (добавлено для явности)

# === Расширенные файлы БД (новые модули) ===
LOAN_REQUESTS_FILE       = 'loan_requests_db.json'      # заявки на займ (pending/approved/rejected)
ACTIVE_LOANS_FILE        = 'active_loans_db.json'       # активные займы
USER_LOAN_INTEREST_FILE  = 'user_loan_interest_db.json' # индивидуальные проценты по займам
PROFILE_SETTINGS_FILE    = 'profile_settings_db.json'   # глобальные настройки отображения профиля
PROMO_CODES_FILE         = 'promo_codes_db.json'        # конфигурация промокодов
PROMO_CLAIMS_FILE        = 'promo_claims_db.json'       # кто и что активировал
TASKS_FILE               = 'tasks_db.json'              # список доступных заданий
TASK_PROGRESS_FILE       = 'task_progress_db.json'      # прогресс пользователей по заданиям
REVIEWS_FILE             = 'reviews_db.json'            # отзывы пользователей
KNOWN_USERS_FILE         = 'known_users_db.json'        # (опционально) список известных пользователей
USER_SETTINGS_FILE       = 'user_settings_db.json'      # (опционально) персональные настройки / множители
REFERRALS_FILE           = 'referrals_db.json'          # рефералка (черновик)

# === Пользовательский базовый рейтинг ===
DEFAULT_USER_RATING = 50
RATING_MIN = 1
RATING_MAX = 100

# === Ранги по total_bets (сумма ставок) ===
RANKS_CONFIG = [
    {"name": "Новичок",      "min": 0},
    {"name": "Азартный",     "min": 500_000},
    {"name": "Опытный",      "min": 2_000_000},
    {"name": "Уверенный",    "min": 10_000_000},
    {"name": "Профи",        "min": 50_000_000},
    {"name": "Элита",        "min": 150_000_000},
    {"name": "Легенда",      "min": 500_000_000},
]

# === Ограничения длины ===
DOSSIER_MAX_LEN = 2000
REVIEW_MAX_LEN  = 800

# === Рассылки (anti-flood) ===
BROADCAST_BATCH_SIZE = 25
BROADCAST_DELAY_SEC  = 0.4

# === Рефералы (черновик) ===
REF_BONUS_COINS = 0  # Можно включить позже

# === Настройки возврата займа (по умолчанию; могут переопределяться в runtime) ===
DEFAULT_REPAYMENT_URL  = "vk.com/redaimid"
DEFAULT_REPAYMENT_TEXT = "Для возврата долга отправьте сумму на vk.com/redaimid и напишите подтверждение."

# === Прочее ===
# Здесь можно хранить OWNER_ID если он отличается от COIN_ID
# OWNER_ID = 123456789
# По умолчанию в коде часто используется COIN_ID как владелец

