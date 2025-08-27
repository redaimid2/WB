"""
bot_ui.py
Все клавиатуры и вспомогательные функции интерфейса.
"""

from vk_api.keyboard import VkKeyboard, VkKeyboardColor
import bot_state as S

def main_keyboard(is_admin: bool):
    kb = VkKeyboard(one_time=False)
    kb.add_button("🎁 Бонусы", VkKeyboardColor.PRIMARY)
    kb.add_button("💸 Займ", VkKeyboardColor.PRIMARY)
    kb.add_line()
    kb.add_button("💰 Кешбэк", VkKeyboardColor.POSITIVE)
    kb.add_button("🤝 Сотрудничество", VkKeyboardColor.POSITIVE)
    kb.add_line()
    kb.add_button("👥 Пользователи", VkKeyboardColor.SECONDARY)
    kb.add_button("📋 Условия", VkKeyboardColor.SECONDARY)
    kb.add_line()
    kb.add_button("👤 Профиль", VkKeyboardColor.PRIMARY)
    kb.add_button("🔄 Обновить", VkKeyboardColor.SECONDARY)
    if is_admin:
        kb.add_line()
        kb.add_button("🛠 Админ", VkKeyboardColor.NEGATIVE)
    return kb.get_keyboard()

def bonus_menu_keyboard():
    kb = VkKeyboard(one_time=False)
    kb.add_button("⏱️ Бонус часа", VkKeyboardColor.POSITIVE)
    kb.add_button("📅 Бонус дня", VkKeyboardColor.POSITIVE)
    kb.add_line()
    kb.add_button("🎟 Промокод", VkKeyboardColor.PRIMARY)
    kb.add_button("🗒 Задания", VkKeyboardColor.PRIMARY)
    kb.add_line()
    kb.add_button("🔙 Назад", VkKeyboardColor.NEGATIVE)
    return kb.get_keyboard()

def tasks_keyboard():
    kb = VkKeyboard(one_time=False)
    kb.add_button("✅ Получить награду", VkKeyboardColor.POSITIVE)
    kb.add_button("🔄 Обновить задачи", VkKeyboardColor.SECONDARY)
    kb.add_line()
    kb.add_button("🔙 Назад", VkKeyboardColor.NEGATIVE)
    return kb.get_keyboard()

def users_menu_keyboard():
    kb = VkKeyboard(one_time=False)
    kb.add_button("🔍 Пробить", VkKeyboardColor.PRIMARY)
    kb.add_button("⭐ Оставить отзыв", VkKeyboardColor.PRIMARY)
    kb.add_line()
    kb.add_button("🏆 Топ пользователей", VkKeyboardColor.POSITIVE)
    kb.add_button("📝 Мои отзывы", VkKeyboardColor.SECONDARY)
    kb.add_line()
    kb.add_button("🏆 Мой рейтинг", VkKeyboardColor.SECONDARY)
    kb.add_button("🔙 Назад", VkKeyboardColor.NEGATIVE)
    return kb.get_keyboard()

def profile_inline_keyboard():
    kb = VkKeyboard(inline=True)
    kb.add_button("🏆 Мой рейтинг", VkKeyboardColor.PRIMARY)
    kb.add_button("📝 Мои отзывы", VkKeyboardColor.PRIMARY)
    kb.add_line()
    kb.add_button("📂 Досье", VkKeyboardColor.SECONDARY)
    kb.add_button("⭐ Оставить отзыв", VkKeyboardColor.SECONDARY)
    kb.add_line()
    kb.add_button("❌ Отмена", VkKeyboardColor.NEGATIVE)
    return kb.get_keyboard()

def loan_menu_keyboard():
    kb = VkKeyboard(one_time=False)
    kb.add_button("📨 Подать заявку", VkKeyboardColor.POSITIVE)
    kb.add_button("💼 Лимиты", VkKeyboardColor.PRIMARY)
    kb.add_line()
    kb.add_button("📄 Условия займа", VkKeyboardColor.SECONDARY)
    kb.add_button("💳 Погасить долг", VkKeyboardColor.SECONDARY)
    kb.add_line()
    kb.add_button("🔙 Назад", VkKeyboardColor.NEGATIVE)
    return kb.get_keyboard()

def collab_menu_keyboard():
    kb = VkKeyboard(one_time=False)
    kb.add_button("🔗 Рефка", VkKeyboardColor.PRIMARY)
    kb.add_button("🔙 Назад", VkKeyboardColor.NEGATIVE)
    return kb.get_keyboard()

def ref_menu_keyboard():
    kb = VkKeyboard(one_time=False)
    kb.add_button("Скоро", VkKeyboardColor.SECONDARY)
    kb.add_button("🔙 Назад", VkKeyboardColor.NEGATIVE)
    return kb.get_keyboard()

def admin_keyboard():
    kb = VkKeyboard(one_time=False)
    kb.add_button("Режим бота", VkKeyboardColor.PRIMARY)
    kb.add_button("Функции", VkKeyboardColor.PRIMARY)
    kb.add_line()
    kb.add_button("Настройки бонусов", VkKeyboardColor.POSITIVE)
    kb.add_button("Настройки кешбека", VkKeyboardColor.POSITIVE)
    kb.add_line()
    kb.add_button("Настройки займов", VkKeyboardColor.POSITIVE)
    kb.add_button("Настройки профиля", VkKeyboardColor.SECONDARY)
    kb.add_line()
    kb.add_button("Промокоды", VkKeyboardColor.SECONDARY)
    kb.add_button("Задания", VkKeyboardColor.SECONDARY)
    kb.add_line()
    kb.add_button("Отзывы", VkKeyboardColor.PRIMARY)
    kb.add_button("Управление пользователями", VkKeyboardColor.PRIMARY)
    kb.add_line()
    kb.add_button("Управление админами", VkKeyboardColor.SECONDARY)
    kb.add_line()
    kb.add_button("🔙 Выход", VkKeyboardColor.NEGATIVE)
    return kb.get_keyboard()

def mode_select_keyboard(current):
    kb = VkKeyboard(one_time=False)
    modes = [(1,"Тест"),(2,"Норм"),(3,"Редакт"),(4,"Мёртвая рука")]
    for i,(num,title) in enumerate(modes, start=1):
        color = VkKeyboardColor.POSITIVE if num==current else VkKeyboardColor.SECONDARY
        kb.add_button(f"{num} {title}", color)
        if i%2==0 and i!=len(modes): kb.add_line()
    kb.add_line()
    kb.add_button("🔙 Назад к админке", VkKeyboardColor.NEGATIVE)
    return kb.get_keyboard()

def features_toggle_keyboard():
    kb = VkKeyboard(one_time=False)
    items=list(S.FEATURE_KEYS.items())
    for i,(k,title) in enumerate(items, start=1):
        state="✅" if S.settings.get(k,0)==1 else "❌"
        kb.add_button(f"{state} {title}", VkKeyboardColor.PRIMARY)
        if i%2==0 and i!=len(items): kb.add_line()
    kb.add_line()
    kb.add_button("🔙 Назад к админке", VkKeyboardColor.NEGATIVE)
    return kb.get_keyboard()

def admin_bonus_settings_keyboard():
    kb=VkKeyboard(one_time=False)
    kb.add_button("Сумма часового бонуса", VkKeyboardColor.PRIMARY)
    kb.add_button("Сумма дневного бонуса", VkKeyboardColor.PRIMARY)
    kb.add_line()
    kb.add_button("Мин. ставок всего", VkKeyboardColor.SECONDARY)
    kb.add_button("Мин. ставок за неделю", VkKeyboardColor.SECONDARY)
    kb.add_line()
    kb.add_button("🔙 Назад к админке", VkKeyboardColor.NEGATIVE)
    return kb.get_keyboard()

def admin_cashback_settings_keyboard():
    kb=VkKeyboard(one_time=False)
    kb.add_button("Процент кешбека", VkKeyboardColor.PRIMARY)
    kb.add_button("🔙 Назад к админке", VkKeyboardColor.NEGATIVE)
    return kb.get_keyboard()

def admin_loan_settings_keyboard():
    kb=VkKeyboard(one_time=False)
    kb.add_button("Мин. сумма минуса", VkKeyboardColor.PRIMARY)
    kb.add_button("Процент займа (лимит)", VkKeyboardColor.PRIMARY)
    kb.add_line()
    kb.add_button("Дневной % займа", VkKeyboardColor.SECONDARY)
    kb.add_button("Процент пользователя", VkKeyboardColor.SECONDARY)
    kb.add_line()
    kb.add_button("Ссылка возврата", VkKeyboardColor.SECONDARY)
    kb.add_button("Текст возврата", VkKeyboardColor.SECONDARY)
    kb.add_line()
    kb.add_button("🔙 Назад к админке", VkKeyboardColor.NEGATIVE)
    return kb.get_keyboard()

def admin_profile_settings_keyboard(mapping, profile_settings):
    kb=VkKeyboard(one_time=False)
    for i,(k,title) in enumerate(mapping, start=1):
        st="✅" if profile_settings.get(k,1)==1 else "❌"
        kb.add_button(f"{st} {title}", VkKeyboardColor.PRIMARY)
        if i%2==0 and i!=len(mapping): kb.add_line()
    kb.add_line()
    kb.add_button("🔙 Назад к админке", VkKeyboardColor.NEGATIVE)
    return kb.get_keyboard()

def admin_management_keyboard():
    kb=VkKeyboard(one_time=False)
    kb.add_button("Добавить админа", VkKeyboardColor.POSITIVE)
    kb.add_button("Удалить админа", VkKeyboardColor.NEGATIVE)
    kb.add_line()
    kb.add_button("Список админов", VkKeyboardColor.SECONDARY)
    kb.add_button("🔙 Назад к админке", VkKeyboardColor.NEGATIVE)
    return kb.get_keyboard()

def admin_promo_keyboard():
    kb=VkKeyboard(one_time=False)
    kb.add_button("Добавить промо", VkKeyboardColor.POSITIVE)
    kb.add_button("Удалить промо", VkKeyboardColor.NEGATIVE)
    kb.add_line()
    kb.add_button("Список промо", VkKeyboardColor.SECONDARY)
    kb.add_button("🔙 Назад к админке", VkKeyboardColor.NEGATIVE)
    return kb.get_keyboard()

def admin_tasks_keyboard():
    kb=VkKeyboard(one_time=False)
    kb.add_button("Список задач", VkKeyboardColor.SECONDARY)
    kb.add_button("Добавить задачу", VkKeyboardColor.POSITIVE)
    kb.add_line()
    kb.add_button("Удалить задачу", VkKeyboardColor.NEGATIVE)
    kb.add_button("🔙 Назад к админке", VkKeyboardColor.NEGATIVE)
    return kb.get_keyboard()

def admin_reviews_keyboard():
    kb=VkKeyboard(one_time=False)
    kb.add_button("Список отзывов", VkKeyboardColor.SECONDARY)
    kb.add_button("🔙 Назад к админке", VkKeyboardColor.NEGATIVE)
    return kb.get_keyboard()

def admin_user_management_keyboard():
    kb=VkKeyboard(one_time=False)
    kb.add_button("Заблокировать пользователя", VkKeyboardColor.NEGATIVE)
    kb.add_button("Разблокировать пользователя", VkKeyboardColor.POSITIVE)
    kb.add_line()
    kb.add_button("Статус пользователя", VkKeyboardColor.PRIMARY)
    kb.add_button("Изменить досье", VkKeyboardColor.PRIMARY)
    kb.add_line()
    kb.add_button("Список блокировок", VkKeyboardColor.SECONDARY)
    kb.add_button("🔙 Назад к админке", VkKeyboardColor.NEGATIVE)
    return kb.get_keyboard()
