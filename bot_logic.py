"""
bot_logic.py
Бизнес‑логика (бонусы, промо, задания, кешбэк, займы, отзывы, топ, досье),
капча, обработчик событий и admin-команды.
"""

import time
import re

import bot_state as S
import bot_ui as UI

from datetime import datetime
from utils import (
    format_time_remaining, format_number, parse_amount, star_bar,
    get_user_info, calculate_cashback, calculate_loan,
    calculate_daily_interest, send_coins,
    get_hourly_remaining, get_daily_remaining,
    build_captcha_keyboard, apply_promo, task_is_available
)

# ===== Инициализация (из main вызываем) =====
def init_bot(vk_api, user_vk_api):
    S.init_state(vk_api, user_vk_api)

# ========= Капча =========
def _captcha_keyboard():
    from vk_api.keyboard import VkKeyboard, VkKeyboardColor
    emojis, target, name = build_captcha_keyboard()
    kb=VkKeyboard(inline=True)
    for i,em in enumerate(emojis, start=1):
        kb.add_button(em, VkKeyboardColor.SECONDARY)
        if i%3==0 and i!=len(emojis): kb.add_line()
    return kb.get_keyboard(), target, name

def start_captcha(uid, action):
    st = S.user_state.setdefault(uid,{})
    kb,target,name = _captcha_keyboard()
    st['captcha']={"expected": target, "next_action": action}
    S.send_message(uid, f"Подтверди активность: нажми {name}", kb)

def resolve_captcha(uid):
    st=S.user_state.get(uid,{})
    capt=st.pop('captcha', None)
    if not capt: return
    act=capt['next_action']
    mapping={
        'hourly_bonus': hourly_bonus,
        'daily_bonus': daily_bonus,
        'cashback': cashback_claim,
        'loan_start': start_loan_flow,
        'loan_repay': show_repay,
        'claim_task': claim_tasks,
        'promo_enter': ask_promo
    }
    fn=mapping.get(act)
    if fn: fn(uid)

def captcha_or_run(uid, action):
    st=S.user_state.setdefault(uid,{})
    if 'captcha' in st:
        S.send_message(uid,"⚠️ Заверши текущую капчу.")
        return
    start_captcha(uid, action)

# ========= Бонусы =========
def _bonus_require(info):
    if not info: return False,"Нет данных."
    if info.get("total_bets",0)<S.settings['bonus_min_total_bets']:
        return False, f"Нужно ≥ {format_number(S.settings['bonus_min_total_bets'])} суммарных ставок."
    if info.get("weekly_bets",0)<S.settings['bonus_min_weekly_bets']:
        return False, f"Нужно ≥ {format_number(S.settings['bonus_min_weekly_bets'])} за неделю."
    return True,"OK"

def show_bonus(uid):
    hr=S.hourly_bonus_db.get(str(uid))
    dr=S.daily_bonus_db.get(str(uid))
    h=get_hourly_remaining(hr)
    d=get_daily_remaining(dr)
    msg=("🎁 Бонусы:\n"
         f"⏱ Часовой {format_number(S.settings['hourly_bonus_amount'])} - "
         + ("✅" if h==0 else f"⏳ {format_time_remaining(h)}")+"\n"
         f"📅 Дневной {format_number(S.settings['daily_bonus_amount'])} - "
         + ("✅" if d==0 else f"⏳ {format_time_remaining(d)}")+"\n\n"
         "🎟 Промокоды и 🗒 Задания доступны в этом разделе.")
    S.send_message(uid, msg, UI.bonus_menu_keyboard())

def hourly_bonus(uid):
    rec=S.hourly_bonus_db.get(str(uid))
    left=get_hourly_remaining(rec)
    if left>0:
        S.send_message(uid,f"⏳ Уже получен. Повтор через {format_time_remaining(left)}.",
                       UI.main_keyboard(S.is_admin(uid))); return
    info=get_user_info(uid, S.userinfo_db, S.save_userinfo_db)
    ok,reason=_bonus_require(info)
    if not ok:
        S.send_message(uid,f"⚠️ {reason}", UI.main_keyboard(S.is_admin(uid))); return
    amt=S.settings['hourly_bonus_amount']
    if send_coins(uid, amt):
        S.hourly_bonus_db[str(uid)]={"timestamp":time.time(),"amount":amt}
        S.save_hourly()
        S.log_action(f"Часовой бонус {S.user_tag(uid)} {format_number(amt)}")
        S.send_message(uid,f"🎁 Получено {format_number(amt)}", UI.main_keyboard(S.is_admin(uid)))
    else:
        S.send_message(uid,"❌ Ошибка выдачи.", UI.main_keyboard(S.is_admin(uid)))

def daily_bonus(uid):
    rec=S.daily_bonus_db.get(str(uid))
    left=get_daily_remaining(rec)
    if left>0:
        S.send_message(uid,f"⏳ Уже получен. Повтор через {format_time_remaining(left)}.",
                       UI.main_keyboard(S.is_admin(uid))); return
    info=get_user_info(uid, S.userinfo_db, S.save_userinfo_db)
    ok,reason=_bonus_require(info)
    if not ok:
        S.send_message(uid,f"⚠️ {reason}", UI.main_keyboard(S.is_admin(uid))); return
    amt=S.settings['daily_bonus_amount']
    if send_coins(uid, amt):
        S.daily_bonus_db[str(uid)]={"timestamp":time.time(),"amount":amt}
        S.save_daily()
        S.log_action(f"Дневной бонус {S.user_tag(uid)} {format_number(amt)}")
        S.send_message(uid,f"🎁 Получено {format_number(amt)}", UI.main_keyboard(S.is_admin(uid)))
    else:
        S.send_message(uid,"❌ Ошибка выдачи.", UI.main_keyboard(S.is_admin(uid)))

# ========= Промокоды =========
def ask_promo(uid):
    S.user_state.setdefault(uid,{})['promo_wait']=True
    S.send_message(uid,"Введите промокод (или 'отмена'):")

def handle_promo_input(uid, text):
    st=S.user_state.get(uid,{})
    norm=text.strip()
    if norm.lower()=="отмена":
        st.pop('promo_wait', None)
        S.send_message(uid,"Отменено.", UI.main_keyboard(S.is_admin(uid)))
        return
    ok,msg,reward=apply_promo(S.promo_codes_db, S.promo_claims_db, norm, uid)
    if ok and reward>0:
        send_coins(uid,reward)
        S.save_promo_codes(); S.save_promo_claims()
        S.log_action(f"Промокод {norm}: {S.user_tag(uid)} {format_number(reward)}")
    st.pop('promo_wait', None)
    S.send_message(uid,msg, UI.main_keyboard(S.is_admin(uid)))

# ========= Задания =========
def show_tasks(uid):
    lines=["🗒 Задания:"]
    for key,t in S.tasks_db.items():
        prog=S.task_progress_db.get(str(uid),{}).get(key)
        avail,remain=task_is_available(t, prog)
        status="✅" if avail else f"⏳ {format_time_remaining(remain)}"
        lines.append(f"- {t['title']} | {t['description']} | {format_number(t['reward'])} {status}")
    lines.append("\nНажми '✅ Получить награду'")
    S.send_message(uid,"\n".join(lines), UI.tasks_keyboard())

def claim_tasks(uid):
    claimed=False
    for k,t in S.tasks_db.items():
        user_prog=S.task_progress_db.get(str(uid),{})
        entry=user_prog.get(k)
        avail,_=task_is_available(t, entry)
        if avail:
            reward=t.get('reward',0)
            if reward>0: send_coins(uid,reward)
            user_prog[k]={"last_claim":time.time()}
            S.task_progress_db[str(uid)]=user_prog
            claimed=True
    if claimed:
        S.save_task_progress()
        S.log_action(f"Задания: {S.user_tag(uid)} забрал награды.")
        S.send_message(uid,"🎉 Награды получены.", UI.main_keyboard(S.is_admin(uid)))
    else:
        S.send_message(uid,"⚠️ Нет доступных наград.", UI.main_keyboard(S.is_admin(uid)))

# ========= Кешбэк =========
def cashback_claim(uid):
    now=datetime.now()
    if now.weekday()!=6:
        S.send_message(uid,"⚠️ Кешбэк только в воскресенье 00:00–23:59.",
                       UI.main_keyboard(S.is_admin(uid))); return
    week_code=now.strftime("%Y-%W")
    if S.cashback_db.get(str(uid),{}).get("week")==week_code:
        S.send_message(uid,"⚠️ Уже получали на этой неделе.", UI.main_keyboard(S.is_admin(uid))); return
    inf=get_user_info(uid, S.userinfo_db, S.save_userinfo_db)
    if not inf:
        S.send_message(uid,"❌ Нет данных.", UI.main_keyboard(S.is_admin(uid))); return
    cb=calculate_cashback(inf.get("weekly_profit",0), S.settings.get("cashback_percent",2))
    if cb<=0:
        S.send_message(uid,"✅ Минуса нет – кешбэк не положен.", UI.main_keyboard(S.is_admin(uid))); return
    if send_coins(uid, cb):
        S.cashback_db[str(uid)]={"week":week_code,"amount":cb}
        S.save_json = save_json  # fallback
        S.log_action(f"Кешбэк {S.user_tag(uid)} {format_number(cb)}")
        S.send_message(uid,f"💰 Кешбэк {format_number(cb)} начислен.", UI.main_keyboard(S.is_admin(uid)))
    else:
        S.send_message(uid,"❌ Ошибка начисления.", UI.main_keyboard(S.is_admin(uid)))

# ========= Займы =========
def loan_limit(info):
    return calculate_loan(info.get("total_won",0), info.get("total_lost",0),
                          S.settings.get("loan_min_loss",10_000_000),
                          S.settings.get("loan_percent",5))

def show_loan_menu(uid):
    info=get_user_info(uid, S.userinfo_db, S.save_userinfo_db)
    lim=loan_limit(info) if info else 0
    act=S.active_loans_db.get(str(uid))
    status="Есть активный займ." if act else "Активного займа нет."
    msg=("💸 Меню займов\n\n"
         f"Лимит: {format_number(lim)}\n{status}\n"
         "Подайте заявку: сумма -> срок (дни) → модерация.")
    S.send_message(uid,msg, UI.loan_menu_keyboard())

def start_loan_flow(uid):
    info=get_user_info(uid, S.userinfo_db, S.save_userinfo_db)
    if not info:
        S.send_message(uid,"❌ Нет статистики.", UI.main_keyboard(S.is_admin(uid)));return
    lim=loan_limit(info)
    if lim<=0:
        S.send_message(uid,"❌ Займ пока недоступен.", UI.main_keyboard(S.is_admin(uid)));return
    st=S.user_state.setdefault(uid,{})
    st['loan_req']={"step":"amount","limit":lim}
    S.send_message(uid,f"💳 Лимит: {format_number(lim)}\nВведите сумму (например 150к):")

def continue_loan_request(uid, text):
    st=S.user_state.get(uid,{})
    lr=st.get('loan_req')
    if not lr: return
    low=text.lower().strip()
    if lr['step']=="amount":
        amt=parse_amount(low)
        if not amt or amt<=0 or amt>lr['limit']:
            S.send_message(uid,f"⚠️ Сумма 1..{format_number(lr['limit'])}."); return
        lr['amount']=amt
        lr['step']="term"
        S.send_message(uid,"Введите срок (1..365 дней):"); return
    if lr['step']=="term":
        if not low.isdigit():
            S.send_message(uid,"Введите число дней."); return
        term=int(low)
        if not (1<=term<=365):
            S.send_message(uid,"⚠️ Диапазон 1..365."); return
        req_id=str(int(time.time()*1000))
        S.loan_requests_db[req_id]={
            "user_id": uid,
            "amount": lr['amount'],
            "term_days": term,
            "timestamp": int(time.time()),
            "status":"pending"
        }
        S.save_loan_requests()
        st.pop('loan_req',None)
        S.log_action(f"Заявка займа {S.user_tag(uid)} {format_number(lr['amount'])}/{term}д")
        # Клавиатура для модерации
        from vk_api.keyboard import VkKeyboard, VkKeyboardColor
        kb = VkKeyboard(inline=True)
        kb.add_button(f"✅ Одобрить {req_id}", VkKeyboardColor.POSITIVE)
        kb.add_button(f"❌ Отклонить {req_id}", VkKeyboardColor.NEGATIVE)
        S.log_loan_request(
            f"🆕 Заявка\nID:{req_id}\n{S.user_tag(uid)}\nСумма:{format_number(lr['amount'])}\nСрок:{term}д",
            keyboard=kb.get_keyboard()
        )
        S.send_message(uid,"📨 Заявка отправлена. Ожидайте решения.", UI.main_keyboard(S.is_admin(uid)))

def approve_loan(req_id):
    req=S.loan_requests_db.get(req_id)
    if not req or req.get('status')!='pending':
        return "⚠️ Нет заявки / она уже обработана."
    u=req['user_id']
    if S.active_loans_db.get(str(u)):
        return "⚠️ Уже есть активный займ."
    amount=req['amount']; term=req['term_days']
    daily_p=S.settings.get("loan_daily_interest",5)
    S.active_loans_db[str(u)]={
        "loan_id": req_id,
        "principal": amount,
        "start_ts": time.time(),
        "term_days": term,
        "daily_percent": daily_p,
        "repaid": 0,
        "last_reminder": 0,
        "due_date": time.time()+term*86400
    }
    req['status']="approved"
    S.save_active_loans(); S.save_loan_requests()
    send_coins(u, amount)
    S.send_message(u,f"💸 Займ одобрен: {format_number(amount)} на {term} д. % в день {daily_p}")
    S.log_action(f"Одобрен займ {req_id} → {S.user_tag(u)} {format_number(amount)}")
    return "✅ Одобрено."

def reject_loan(req_id):
    req=S.loan_requests_db.get(req_id)
    if not req or req.get('status')!='pending':
        return "⚠️ Нет заявки / уже обработана."
    req['status']="rejected"
    S.save_loan_requests()
    S.send_message(req['user_id'],"❌ Заявка отклонена.")
    S.log_action(f"Отклонена заявка {req_id} → {S.user_tag(req['user_id'])}")
    return "✅ Отклонено."

def _loan_due(loan):
    principal=loan.get("principal",0)
    start=loan.get("start_ts",0)
    daily=loan.get("daily_percent",5)
    repaid=loan.get("repaid",0)
    days=max(1,int((time.time()-start)/86400))
    if daily>1: daily/=100.0
    interest=int(principal*daily*days)
    return principal+interest-repaid, interest, days

def show_repay(uid):
    loan=S.active_loans_db.get(str(uid))
    if not loan:
        S.send_message(uid,"Нет активного займа.", UI.main_keyboard(S.is_admin(uid))); return
    due,interest,days=_loan_due(loan)
    principal=loan['principal']
    repaid=loan['repaid']
    url=S.settings.get("repayment_url","vk.com/redaimid")
    text_=S.settings.get("repayment_text","")
    msg=(f"💳 Погашение\nСумма: {format_number(principal)}\nПрошло дней: {days}\n"
         f"Проценты: {format_number(interest)}\nПогашено: {format_number(repaid)}\n"
         f"Осталось: {format_number(due)}\n\n{url}\n{text_}\nНапишите: 'погасил 150к'")
    S.send_message(uid,msg, UI.main_keyboard(S.is_admin(uid)))

def register_repay(uid, amount):
    loan=S.active_loans_db.get(str(uid))
    if not loan: return False,"Нет активного займа."
    due,interest,days=_loan_due(loan)
    if amount<=0: return False,"Сумма должна быть >0."
    pay=min(amount,due)
    loan['repaid']=loan.get('repaid',0)+pay
    S.save_active_loans()
    left,_,_= _loan_due(loan)
    if left<=0:
        S.log_action(f"Займ погашен {S.user_tag(uid)}")
        S.active_loans_db.pop(str(uid),None)
        S.save_active_loans()
        return True,"✅ Займ полностью погашен."
    else:
        S.log_action(f"Частичное погашение {S.user_tag(uid)} {format_number(pay)} осталось {format_number(left)}")
        return True,f"✅ Внесено {format_number(pay)}. Осталось {format_number(left)}"

_last_reminder=0
def check_reminders():
    global _last_reminder
    now=time.time()
    if now-_last_reminder<600: return
    _last_reminder=now
    rd=S.settings.get("loan_reminder_days",3)
    interval=S.settings.get("loan_reminder_interval_h",24)*3600
    for uid,loan in list(S.active_loans_db.items()):
        due=loan.get("due_date")
        if not due: continue
        left=due-now
        if left>rd*86400: continue
        if now-loan.get("last_reminder",0)<interval: continue
        amount_left,interest,days=_loan_due(loan)
        days_left=int(left/86400) if left>0 else -int(abs(left)/86400)
        if days_left>=0:
            msg=(f"🔔 Напоминание\nДо срока: {days_left} дн.\nДолг: {format_number(amount_left)}")
        else:
            msg=(f"⚠️ Просрочка {abs(days_left)} дн.\nДолг: {format_number(amount_left)}")
        S.send_message(int(uid), msg)
        loan['last_reminder']=now
    S.save_active_loans()

# ========= Отзывы / профиль / топ =========
def extract_user_id(text):
    t=text.strip()
    if 'vk.com/' in t:
        part=t.split('vk.com/')[-1].split('?')[0].split('&')[0].strip('/')
        if part.startswith('id') and part[2:].isdigit(): return int(part[2:])
        try:
            info=S.user_vk.users.get(user_ids=part)
            if info: return info[0]['id']
        except: pass
    if 'vk.me/' in t or 'm.vk.com/' in t:
        p=t.split('/')[-1].split('?')[0]
        if p.isdigit(): return int(p)
        try:
            info=S.user_vk.users.get(user_ids=p)
            if info: return info[0]['id']
        except: pass
    if t.isdigit(): return int(t)
    m=re.search(r'id=(\d+)', t)
    if m: return int(m.group(1))
    return None

def start_review(uid):
    st=S.user_state.setdefault(uid,{})
    st['review_flow']={"step":"target"}
    S.send_message(uid,"Введите ссылку / id (или 'отмена'):", UI.profile_inline_keyboard())

def review_continue(uid, text):
    st=S.user_state.get(uid,{})
    rf=st.get('review_flow')
    if not rf: return
    t=text.strip()
    if t.lower()=="отмена":
        st.pop('review_flow',None)
        S.send_message(uid,"Отменено.", UI.main_keyboard(S.is_admin(uid))); return
    if rf['step']=="target":
        target=extract_user_id(t)
        if not target:
            S.send_message(uid,"Не понял ID. Повторите:"); return
        if str(target)==str(uid):
            S.send_message(uid,"Себе нельзя. Другое:"); return
        rf['target_id']=target; rf['step']="stars"
        S.send_message(uid,"Оценка 1-5:")
        return
    if rf['step']=="stars":
        if not t.isdigit() or not (1<=int(t)<=5):
            S.send_message(uid,"Введите число 1..5:"); return
        rf['stars']=int(t); rf['step']="text"
        S.send_message(uid,"Текст отзыва (до 300 символов):"); return
    if rf['step']=="text":
        txt=t[:300]
        rid=str(int(time.time()*1000))
        arr=S.reviews_db.get(str(rf['target_id']), [])
        for r in arr:
            if r.get('author_id')==uid and r.get('status') in ('pending','approved'):
                st.pop('review_flow',None)
                S.send_message(uid,"⚠️ У вас уже есть отзыв на этого пользователя.",
                               UI.main_keyboard(S.is_admin(uid))); return
        new_rev={
            "review_id": rid,
            "author_id": uid,
            "author_name": S.get_user_name(uid),
            "stars": rf['stars'],
            "text": txt,
            "status":"pending",
            "timestamp": int(time.time())
        }
        arr.append(new_rev)
        S.reviews_db[str(rf['target_id'])]=arr
        S.save_reviews()
        st.pop('review_flow',None)
        S.send_message(uid,"📝 Отправлено на модерацию.", UI.main_keyboard(S.is_admin(uid)))
        S.log_action(f"Отзыв pending {rid}: {S.user_tag(uid)} ➜ {S.user_tag(rf['target_id'])}")
        # Клавиатура модерации
        from vk_api.keyboard import VkKeyboard, VkKeyboardColor
        kb=VkKeyboard(inline=True)
        kb.add_button(f"👍 Отзыв {rid}", VkKeyboardColor.POSITIVE)
        kb.add_button(f"👎 Отзыв {rid}", VkKeyboardColor.NEGATIVE)
        kb.add_line()
        kb.add_button(f"✏️ Редакт {rid}", VkKeyboardColor.PRIMARY)
        kb.add_button(f"🗑️ Удалить {rid}", VkKeyboardColor.NEGATIVE)
        S.log_review_request(
            f"🆕 Отзыв (pending)\nID:{rid}\nЦель:{S.user_tag(rf['target_id'])}\nАвтор:{S.user_tag(uid)}\n"
            f"Оценка:{rf['stars']}\nТекст:{txt}",
            keyboard=kb.get_keyboard()
        )
        # Рейтинг подтверждение
        S.log_rating_confirmation(
            f"⭐ Рейтинг (pending)\nID:{rid}\nЦель:{S.user_tag(rf['target_id'])}\nАвтор:{S.user_tag(uid)}\nОценка:{rf['stars']}"
        )
        # Уведомление цели
        S.send_message(rf['target_id'],
                       f"📣 На вас оставили отзыв (ожидает модерации).\n"
                       f"От: {S.get_user_name(uid)}\nОценка: {rf['stars']}★\nТекст: {txt}")

def approve_review(rid, approver):
    for target_id, arr in S.reviews_db.items():
        for r in arr:
            if r.get('review_id')==rid and r.get('status')=='pending':
                r['status']='approved'
                S.save_reviews()
                S.log_action(f"Отзыв {rid} одобрен {S.user_tag(approver)}")
                S.send_message(r['author_id'], f"✅ Ваш отзыв {rid} одобрен.")
                S.send_message(int(target_id),
                               f"✅ Отзыв на вас одобрен.\nОт: {r.get('author_name')} "
                               f"\nОценка: {r['stars']}★\nТекст: {r['text']}")
                return "✅ Одобрено."
    return "⚠️ Не найден."

def reject_review(rid, approver):
    for target_id, arr in S.reviews_db.items():
        for r in arr:
            if r.get('review_id')==rid and r.get('status')=='pending':
                r['status']='rejected'
                S.save_reviews()
                S.log_action(f"Отзыв {rid} отклонён {S.user_tag(approver)}")
                S.send_message(r['author_id'], f"❌ Ваш отзыв {rid} отклонён.")
                return "✅ Отклонено."
    return "⚠️ Не найден."

def edit_review(rid, new_text=None, new_stars=None):
    for target_id, arr in S.reviews_db.items():
        for r in arr:
            if r.get('review_id')==rid:
                if new_text is not None: r['text']=new_text[:300]
                if new_stars and 1<=new_stars<=5: r['stars']=new_stars
                r['edited']=True; r['edit_ts']=int(time.time())
                S.save_reviews(); return True,"✅ Отредактировано."
    return False,"⚠️ Не найден."

def delete_review(rid):
    for target_id, arr in list(S.reviews_db.items()):
        for i,r in enumerate(arr):
            if r.get('review_id')==rid:
                arr.pop(i)
                if arr: S.reviews_db[target_id]=arr
                else: S.reviews_db.pop(target_id)
                S.save_reviews()
                return True,"✅ Удалено."
    return False,"⚠️ Не найден."

def list_my_reviews(uid):
    out=[]
    for target, arr in S.reviews_db.items():
        for r in arr:
            if r.get('author_id')==uid:
                rr=r.copy(); rr['target']=target; out.append(rr)
    if not out: return "Вы ещё не оставляли отзывов."
    lines=["📝 Ваши отзывы:"]
    for r in sorted(out,key=lambda x:x.get('timestamp',0), reverse=True)[:20]:
        ed="✏" if r.get('edited') else ""
        lines.append(f"{r['review_id']} ➜ id{r['target']} {r['stars']}★ {r['status']}{ed}")
    return "\n".join(lines)

def list_received(uid):
    arr=S.reviews_db.get(str(uid),[])
    if not arr: return "Отзывов пока нет."
    lines=["📥 Полученные отзывы:"]
    for r in sorted(arr,key=lambda x:x.get('timestamp',0), reverse=True)[:20]:
        ed="✏" if r.get('edited') else ""
        lines.append(f"{r['review_id']}: {r['stars']}★ {r['status']}{ed} – {r.get('author_name','')} | {r.get('text','')[:60]}")
    return "\n".join(lines)

def rating_summary(uid):
    arr=S.reviews_db.get(str(uid),[])
    ap=[r for r in arr if r.get('status')=='approved']
    if not ap: return "Рейтинг: — (нет утверждённых отзывов)"
    avg=sum(r.get('stars',0) for r in ap)/len(ap)
    return f"Рейтинг: {star_bar(avg)} ({len(ap)})"

def top_users():
    limit=S.settings.get("top_users_limit",10)
    collected=[]
    for tid,arr in S.reviews_db.items():
        ap=[r for r in arr if r.get('status')=='approved']
        if ap:
            avg=sum(r.get('stars',0) for r in ap)/len(ap)
            collected.append((avg,len(ap),int(tid)))
    if not collected: return "Пока нет рейтингов."
    collected.sort(key=lambda x:(x[0],x[1]), reverse=True)
    lines=["🏆 Топ пользователей:"]
    for i,(avg,cnt,tid) in enumerate(collected[:limit], start=1):
        lines.append(f"{i}. {S.user_tag(tid)} – {star_bar(avg)} ({cnt})")
    return "\n".join(lines)

# ========= Профиль / досье =========
def build_profile(uid):
    if S.settings.get("feat_profile",1)!=1: return "Профиль скрыт."
    data=get_user_info(uid, S.userinfo_db, S.save_userinfo_db)
    if not data: return "Нет данных профиля."
    arr=S.reviews_db.get(str(uid),[])
    ap=[r for r in arr if r.get('status')=='approved']
    avg=sum(r.get('stars',0) for r in ap)/len(ap) if ap else 0
    rating=f"{star_bar(avg)} ({len(ap)})" if ap else "—"
    lines=[f"👤 {S.user_tag(uid)}", f"Рейтинг: {rating}"]
    dos=S.user_dossier_db.get(str(uid),{}).get("text")
    if dos:
        lines.append("\n📝 Досье:")
        lines.append(dos[:800])
    return "\n".join(lines)

def build_dossier(uid):
    data=get_user_info(uid, S.userinfo_db, S.save_userinfo_db)
    if not data: return "Нет данных."
    dos=S.user_dossier_db.get(str(uid),{}).get("text")
    lines=[
        f"📂 Досье {S.user_tag(uid)}",
        f"Баланс: {format_number(data.get('balance',0))}",
        f"Нед. прибыль: {format_number(data.get('weekly_profit',0))}",
        f"Ставок (сумма): {format_number(data.get('total_bets',0))}",
        f"Ставок нед.: {format_number(data.get('weekly_bets',0))}",
        f"Выигрыш: {format_number(data.get('total_won',0))}",
        f"Проигрыш: {format_number(data.get('total_lost',0))}"
    ]
    if dos:
        lines.append("\n🔍 Доп. сведения:")
        lines.append(dos[:1000])
    return "\n".join(lines)

# ========= Условия =========
def show_conditions(uid):
    lp=S.settings.get("loan_percent",5)
    lp_disp=lp if lp>1 else lp*100
    cb=S.settings.get("cashback_percent",2)
    cb_disp=cb if cb>1 else cb*100
    dp=S.settings.get("loan_daily_interest",5)
    txt=(
        "📋 Условия:\n\n"
        f"⏱ Часовой: {format_number(S.settings['hourly_bonus_amount'])}\n"
        f"📅 Дневной: {format_number(S.settings['daily_bonus_amount'])}\n"
        f"Требования: {format_number(S.settings['bonus_min_total_bets'])} всего / "
        f"{format_number(S.settings['bonus_min_weekly_bets'])} нед.\n\n"
        f"💰 Кешбэк: {int(cb_disp)}% (вс 00:00–23:59)\n"
        f"💸 Лимит займа: до {int(lp_disp)}% от отрицательной разницы\n"
        f"📈 Дневной % займа: {dp if dp>1 else dp*100:.0f}%\n"
        "📨 Заявка: сумма + срок → модерация.\n"
        "🎟 Промо / 🗒 Задания – доп. источники монет.\n"
        "⭐ Отзывы формируют рейтинг (модерация)."
    )
    S.send_message(uid, txt)

# ========= Admin helpers =========
def list_admins(): return "👮 Админы:\n"+"\n".join(f"• {S.user_tag(a)}" for a in S.admins)

def list_promos():
    out=["🎟 Промокоды:"]
    for code,data in S.promo_codes_db.items():
        uses=data.get('uses',0); mx=data.get('max_uses')
        cap=f"{uses}/{mx}" if mx is not None else f"{uses}/∞"
        out.append(f"{code}: {format_number(data.get('reward',0))} ({cap})")
    return "\n".join(out)

def list_tasks_admin():
    out=["🗒 Задачи:"]
    for k,t in S.tasks_db.items():
        out.append(f"{k} => {t['title']} | {t['description']} | {t['reward']} cd={t['cooldown']}")
    return "\n".join(out)

def list_pending_reviews(limit=30):
    pending=[]
    for tid,arr in S.reviews_db.items():
        for r in arr:
            if r.get('status')=='pending':
                pending.append((tid,r))
    if not pending: return "Нет ожидающих отзывов."
    pending.sort(key=lambda x:x[1].get('timestamp',0), reverse=True)
    lines=["⏳ Pending отзывы:"]
    for tid,r in pending[:limit]:
        lines.append(f"{r['review_id']}: {S.user_tag(r['author_id'])} ➜ {S.user_tag(int(tid))} "
                     f"[{r['stars']}★] {r['text'][:40]}")
    return "\n".join(lines)

def list_blocked():
    if not S.blocked_users_db: return "Нет блокировок."
    lines=["🚫 Блокировки:"]
    for uid,rec in S.blocked_users_db.items():
        parts=[]
        if rec.get("blocked_all"): parts.append("ALL")
        feats=rec.get("blocked_features",[])
        if feats: parts.append("Фичи:"+",".join(feats))
        if rec.get("block_reason"): parts.append("Причина:"+rec["block_reason"])
        if rec.get("blocked_until"):
            left=int(rec["blocked_until"]-time.time())
            if left>0: parts.append("До:"+format_time_remaining(left))
        lines.append(f"id{uid}: "+"; ".join(parts))
    return "\n".join(lines)

# ========= Admin value input =========
def handle_admin_value(uid, sub, text):
    low=text.lower().strip()
    if low in ('отмена','cancel'):
        S.admin_state[uid]=None
        S.send_message(uid,"Отменено.", UI.admin_keyboard()); return
    def parse_float_or_amount(s):
        try:
            s2=s.replace(',','.')
            if re.fullmatch(r'\d+(\.\d+)?', s2): return float(s2)
            amt=parse_amount(s); 
            if amt is not None: return float(amt)
        except: pass
        return None
    if sub=="set_hourly":
        amt=parse_amount(low)
        if amt and amt>0: S.settings['hourly_bonus_amount']=amt; S.save_settings(); S.send_message(uid,"✅", UI.admin_bonus_settings_keyboard())
        else: S.send_message(uid,"Некорректно.", UI.admin_bonus_settings_keyboard())
    elif sub=="set_daily":
        amt=parse_amount(low)
        if amt and amt>0: S.settings['daily_bonus_amount']=amt; S.save_settings(); S.send_message(uid,"✅", UI.admin_bonus_settings_keyboard())
        else: S.send_message(uid,"Некорректно.", UI.admin_bonus_settings_keyboard())
    elif sub=="set_min_total":
        amt=parse_amount(low)
        if amt and amt>0: S.settings['bonus_min_total_bets']=amt; S.save_settings(); S.send_message(uid,"✅", UI.admin_bonus_settings_keyboard())
        else: S.send_message(uid,"Некорректно.", UI.admin_bonus_settings_keyboard())
    elif sub=="set_min_weekly":
        amt=parse_amount(low)
        if amt and amt>0: S.settings['bonus_min_weekly_bets']=amt; S.save_settings(); S.send_message(uid,"✅", UI.admin_bonus_settings_keyboard())
        else: S.send_message(uid,"Некорректно.", UI.admin_bonus_settings_keyboard())
    elif sub=="set_cashback":
        val=parse_float_or_amount(low)
        if val is not None: S.settings['cashback_percent']=val; S.save_settings(); S.send_message(uid,"✅", UI.admin_cashback_settings_keyboard())
        else: S.send_message(uid,"Некорректно.", UI.admin_cashback_settings_keyboard())
    elif sub=="set_loan_min":
        amt=parse_amount(low)
        if amt and amt>0: S.settings['loan_min_loss']=amt; S.save_settings(); S.send_message(uid,"✅", UI.admin_loan_settings_keyboard())
        else: S.send_message(uid,"Некорректно.", UI.admin_loan_settings_keyboard())
    elif sub=="set_loan_percent":
        val=parse_float_or_amount(low)
        if val is not None: S.settings['loan_percent']=val; S.save_settings(); S.send_message(uid,"✅", UI.admin_loan_settings_keyboard())
        else: S.send_message(uid,"Некорректно.", UI.admin_loan_settings_keyboard())
    elif sub=="set_loan_daily_interest":
        val=parse_float_or_amount(low)
        if val is not None: S.settings['loan_daily_interest']=val; S.save_settings(); S.send_message(uid,"✅", UI.admin_loan_settings_keyboard())
        else: S.send_message(uid,"Некорректно.", UI.admin_loan_settings_keyboard())
    elif sub=="set_repayment_url":
        S.settings['repayment_url']=text.strip(); S.save_settings(); S.send_message(uid,"✅", UI.admin_loan_settings_keyboard())
    elif sub=="set_repayment_text":
        S.settings['repayment_text']=text.strip(); S.save_settings(); S.send_message(uid,"✅", UI.admin_loan_settings_keyboard())
    S.admin_state[uid]=None

# ========= Обработчик событий =========
def handle_event(event):
    from vk_api.longpoll import VkEventType
    if event.type!=VkEventType.MESSAGE_NEW or not event.to_me:
        return
    uid=event.user_id
    text=(event.text or "").strip()
    low=text.lower()
    adm=S.is_admin(uid)

    # периодические напоминания
    check_reminders()

    # первичное имя
    if str(uid) not in S.userinfo_db or 'data' not in S.userinfo_db[str(uid)]:
        get_user_info(uid, S.userinfo_db, S.save_userinfo_db)

    st=S.user_state.setdefault(uid,{})

    # команды установки чатов
    if adm and low in ("/log","/dolg","/inf","/rating"):
        if low=="/log": S.settings['log_chat_id']=event.peer_id
        elif low=="/dolg": S.settings['loan_chat_id']=event.peer_id
        elif low=="/inf": S.settings['inf_chat_id']=event.peer_id
        elif low=="/rating": S.settings['rating_chat_id']=event.peer_id
        S.save_settings()
        S.send_message(uid,"✅ Установлено.", UI.main_keyboard(adm))
        return

    # капча
    if 'captcha' in st:
        if text == st['captcha']['expected']:
            S.send_message(uid,"✅ Подтверждено!")
            resolve_captcha(uid)
        else:
            S.send_message(uid,"❌ Неверно. Новая капча.")
            start_captcha(uid, st['captcha']['next_action'])
        return

    # промокод ввод
    if st.get('promo_wait'):
        handle_promo_input(uid, text); return

    # поток заявки займа
    if 'loan_req' in st:
        if low=='отмена':
            st.pop('loan_req',None)
            S.send_message(uid,"❌ Заявка отменена.", UI.main_keyboard(adm))
        else:
            continue_loan_request(uid, text)
        return

    # поток отзывов
    if 'review_flow' in st:
        review_continue(uid, text); return

    # admin inline действия
    if adm:
        if low.startswith("✅ одобрить"):
            parts=low.split()
            if len(parts)==3:
                S.send_message(uid, approve_loan(parts[2]))
            return
        if low.startswith("❌ отклонить"):
            parts=low.split()
            if len(parts)==3:
                S.send_message(uid, reject_loan(parts[2]))
            return
        if low.startswith("👍 отзыв"):
            parts=low.split()
            if len(parts)==3:
                S.send_message(uid, approve_review(parts[2], uid))
            return
        if low.startswith("👎 отзыв"):
            parts=low.split()
            if len(parts)==3:
                S.send_message(uid, reject_review(parts[2], uid))
            return
        if low.startswith("✏️ редакт"):
            parts=low.split()
            if len(parts)==3:
                S.admin_temp.setdefault(uid,{})['rev_edit']={"id":parts[2]}
                S.send_message(uid,"Новый текст и/или 'звезды X':", UI.admin_reviews_keyboard())
            return
        if low.startswith("🗑️ удалить"):
            parts=low.split()
            if len(parts)==3:
                ok,msg=delete_review(parts[2])
                S.send_message(uid,msg, UI.admin_reviews_keyboard())
            return
        if low.startswith("👤 цель"):
            rid=low.split()[-1]
            tgt=None
            for t,arr in S.reviews_db.items():
                for r in arr:
                    if r.get('review_id')==rid: tgt=int(t); break
                if tgt: break
            if tgt: S.send_message(uid, build_profile(tgt))
            return
        if low.startswith("🖊 автор"):
            rid=low.split()[-1]
            author=None
            for t,arr in S.reviews_db.items():
                for r in arr:
                    if r.get('review_id')==rid:
                        author=r.get('author_id'); break
                if author: break
            if author: S.send_message(uid, build_profile(author))
            return

    # admin редакт поток
    if adm and uid in S.admin_temp and 'rev_edit' in S.admin_temp[uid]:
        item=S.admin_temp[uid]['rev_edit']
        if low=='отмена':
            S.admin_temp[uid].pop('rev_edit',None)
            S.send_message(uid,"Отменено.", UI.admin_reviews_keyboard()); return
        stars=None
        m=re.search(r'звезды\s+(\d+)', low)
        if m:
            sv=int(m.group(1))
            if 1<=sv<=5: stars=sv
        new_text=text if not (low.startswith('звезды')) else None
        ok,msg=edit_review(item['id'], new_text=new_text, new_stars=stars)
        S.send_message(uid,msg, UI.admin_reviews_keyboard())
        S.admin_temp[uid].pop('rev_edit',None)
        return

    # demo
    if low.startswith("demo"):
        if not adm: return
        if low=="demo off":
            S.set_demo_mode(uid,None)
            S.send_message(uid,"🔄 Demo off", UI.main_keyboard(adm))
        else:
            parts=low.split()
            if len(parts)==2 and parts[1].isdigit():
                m=int(parts[1])
                if 1<=m<=4:
                    S.set_demo_mode(uid,m)
                    S.send_message(uid,f"✅ Demo {m}", UI.main_keyboard(adm))
                else:
                    S.send_message(uid,"Диапазон 1..4.", UI.main_keyboard(adm))
            else:
                S.send_message(uid,"Используй: demo <1-4> или demo off", UI.main_keyboard(adm))
        return

    # ADMIN MENU
    if low in ("админ","🛠 админ"):
        if not adm:
            S.send_message(uid,"⛔ Нет доступа.", UI.main_keyboard(adm))
            return
        S.admin_state[uid]=None
        S.send_message(uid,"🛠 Админ-меню:", UI.admin_keyboard()); return

    if uid in S.admin_state:
        sub=S.admin_state[uid]
        # навигация
        if "назад к админке" in low:
            S.admin_state[uid]=None
            S.send_message(uid,"🛠 Админ-меню:", UI.admin_keyboard()); return
        if low in ("🔙 выход","🔙 назад","выход"):
            S.admin_state.pop(uid,None)
            S.send_message(uid,"🔙 Выход из админки.", UI.main_keyboard(adm)); return

        if sub in ("set_hourly","set_daily","set_min_total","set_min_weekly","set_cashback",
                    "set_loan_min","set_loan_percent","set_loan_daily_interest",
                    "set_repayment_url","set_repayment_text"):
            handle_admin_value(uid, sub, text); return

        # добавление/удаление админа
        if sub=="add_admin":
            if low.isdigit():
                aid=int(low)
                if aid not in S.admins: S.admins.append(aid); S.save_admins()
                S.send_message(uid,f"✅ Добавлен {S.user_tag(aid)}", UI.admin_management_keyboard())
            else:
                S.send_message(uid,"Введите ID.", UI.admin_management_keyboard())
            S.admin_state[uid]=None; return
        if sub=="del_admin":
            if low.isdigit():
                aid=int(low)
                if aid in S.admins and aid!=S.OWNER_ID:
                    S.admins.remove(aid); S.save_admins()
                    S.send_message(uid,f"🗑 Удалён {S.user_tag(aid)}", UI.admin_management_keyboard())
                else:
                    S.send_message(uid,"⚠️ Нельзя удалить или нет.", UI.admin_management_keyboard())
            else:
                S.send_message(uid,"Введите ID.", UI.admin_management_keyboard())
            S.admin_state[uid]=None; return

        if sub=="features_toggle":
            toggled=False
            for k,title in S.FEATURE_KEYS.items():
                if title.lower() in low:
                    S.settings[k]=0 if S.settings.get(k,1)==1 else 1
                    S.save_settings(); toggled=True; break
            S.send_message(uid,"Обновлено." if toggled else "Выберите / Назад.", UI.features_toggle_keyboard())
            return

        if sub=="mode_select":
            # Handle mode selection button presses
            mode_changed = False
            mode_names = {"1 тест": 1, "2 норм": 2, "3 редакт": 3, "4 мёртвая рука": 4}
            for mode_text, mode_num in mode_names.items():
                if mode_text in low:
                    S.settings["bot_mode"] = mode_num
                    S.save_settings()
                    mode_changed = True
                    S.send_message(uid, f"✅ Режим изменён на: {mode_text.title()}", 
                                 UI.mode_select_keyboard(mode_num))
                    break
            if not mode_changed:
                S.send_message(uid, "Выберите режим / Назад.", UI.mode_select_keyboard(S.settings.get("bot_mode", 2)))
            return

        if sub=="profile_settings":
            mapping={
                "баланс":"show_balance","прибыль нед.":"show_weekly_profit",
                "ставок всего":"show_total_bets","ставок нед.":"show_weekly_bets",
                "выиграл/проиграл":"show_wins_losses","займы":"show_loan_info"
            }
            changed=False
            for label,k in mapping.items():
                if label in low:
                    S.profile_settings[k]=0 if S.profile_settings.get(k,1)==1 else 1
                    S.save_profile_settings(); changed=True; break
            seq=[
                ("show_balance","Баланс"),("show_weekly_profit","Прибыль нед."),
                ("show_total_bets","Ставок всего"),("show_weekly_bets","Ставок нед."),
                ("show_wins_losses","Выиграл/проиграл"),("show_loan_info","Займы")
            ]
            S.send_message(uid,"Обновлено." if changed else "Тоггл / Назад.",
                           UI.admin_profile_settings_keyboard(seq, S.profile_settings))
            return

        if sub=="promo_manage_add":
            parts=text.split()
            if len(parts)>=2:
                code=parts[0].upper()
                reward=parse_amount(parts[1]) or 0
                max_uses=None
                if len(parts)>=3 and parts[2].isdigit():
                    max_uses=int(parts[2])
                S.promo_codes_db[code]={"reward":reward,"uses":0,"max_uses":max_uses}
                S.save_promo_codes()
                S.send_message(uid,"✅ Добавлено.", UI.admin_promo_keyboard())
            else:
                S.send_message(uid,"Формат: CODE REWARD [MAX]", UI.admin_promo_keyboard())
            S.admin_state[uid]=None; return
        if sub=="promo_manage_del":
            code=text.strip().upper()
            if code in S.promo_codes_db:
                S.promo_codes_db.pop(code); S.save_promo_codes()
                S.send_message(uid,"🗑 Удалено.", UI.admin_promo_keyboard())
            else:
                S.send_message(uid,"Не найдено.", UI.admin_promo_keyboard())
            S.admin_state[uid]=None; return

        if sub=="task_add":
            parts=text.split("|")
            if len(parts)==5:
                key=parts[0].strip()
                title=parts[1].strip()
                desc=parts[2].strip()
                reward=parse_amount(parts[3]) or 0
                cd=parse_amount(parts[4]) or 0
                S.tasks_db[key]={"title":title,"description":desc,"reward":reward,"cooldown":cd,"type":"custom"}
                S.save_tasks()
                S.send_message(uid,"✅ Задача добавлена.", UI.admin_tasks_keyboard())
            else:
                S.send_message(uid,"Формат: ключ|Название|Описание|награда|cooldown", UI.admin_tasks_keyboard())
            S.admin_state[uid]=None; return
        if sub=="task_del":
            key=text.strip()
            if key in S.tasks_db:
                S.tasks_db.pop(key); S.save_tasks()
                S.send_message(uid,"🗑 Удалено.", UI.admin_tasks_keyboard())
            else:
                S.send_message(uid,"Не найдено.", UI.admin_tasks_keyboard())
            S.admin_state[uid]=None; return

        # Навигация из админ-меню
        if low=="режим бота":
            S.admin_state[uid]="mode_select"
            S.send_message(uid,"Выбор режима:", UI.mode_select_keyboard(S.settings.get("bot_mode",2))); return
        if low=="функции":
            S.admin_state[uid]="features_toggle"
            S.send_message(uid,"Тоггл функций:", UI.features_toggle_keyboard()); return
        if low=="настройки бонусов":
            S.send_message(uid,"Настройки бонусов:", UI.admin_bonus_settings_keyboard()); return
        if low=="настройки кешбека":
            S.send_message(uid,"Настройки кешбека:", UI.admin_cashback_settings_keyboard()); return
        if low=="настройки займов":
            S.send_message(uid,"Настройки займов:", UI.admin_loan_settings_keyboard()); return
        if low=="настройки профиля":
            S.admin_state[uid]="profile_settings"
            seq=[
                ("show_balance","Баланс"),("show_weekly_profit","Прибыль нед."),
                ("show_total_bets","Ставок всего"),("show_weekly_bets","Ставок нед."),
                ("show_wins_losses","Выиграл/проиграл"),("show_loan_info","Займы")
            ]
            S.send_message(uid,"Настройки профиля:", UI.admin_profile_settings_keyboard(seq, S.profile_settings)); return
        if low=="управление админами":
            S.send_message(uid,"Управление админами:", UI.admin_management_keyboard()); return
        if low=="сумма часового бонуса":
            S.admin_state[uid]="set_hourly"; S.send_message(uid,"Введите сумму:", UI.admin_bonus_settings_keyboard()); return
        if low=="сумма дневного бонуса":
            S.admin_state[uid]="set_daily"; S.send_message(uid,"Введите сумму:", UI.admin_bonus_settings_keyboard()); return
        if low=="мин. ставок всего":
            S.admin_state[uid]="set_min_total"; S.send_message(uid,"Введите число:", UI.admin_bonus_settings_keyboard()); return
        if low=="мин. ставок за неделю":
            S.admin_state[uid]="set_min_weekly"; S.send_message(uid,"Введите число:", UI.admin_bonus_settings_keyboard()); return
        if low=="процент кешбека":
            S.admin_state[uid]="set_cashback"; S.send_message(uid,"Введите % (2 или 0.02):", UI.admin_cashback_settings_keyboard()); return
        if low=="мин. сумма минуса":
            S.admin_state[uid]="set_loan_min"; S.send_message(uid,"Введите число:", UI.admin_loan_settings_keyboard()); return
        if low=="процент займа (лимит)":
            S.admin_state[uid]="set_loan_percent"; S.send_message(uid,"Введите (5 или 0.05):", UI.admin_loan_settings_keyboard()); return
        if low=="дневной % займа":
            S.admin_state[uid]="set_loan_daily_interest"; S.send_message(uid,"Введите %:", UI.admin_loan_settings_keyboard()); return
        if low=="ссылка возврата":
            S.admin_state[uid]="set_repayment_url"; S.send_message(uid,"Введите ссылку:", UI.admin_loan_settings_keyboard()); return
        if low=="текст возврата":
            S.admin_state[uid]="set_repayment_text"; S.send_message(uid,"Введите текст:", UI.admin_loan_settings_keyboard()); return
        if low=="промокоды":
            S.send_message(uid,"Промокоды:", UI.admin_promo_keyboard()); return
        if low=="добавить промо":
            S.admin_state[uid]="promo_manage_add"; S.send_message(uid,"CODE REWARD [MAX]", UI.admin_promo_keyboard()); return
        if low=="удалить промо":
            S.admin_state[uid]="promo_manage_del"; S.send_message(uid,"Введите CODE:", UI.admin_promo_keyboard()); return
        if low=="список промо":
            S.send_message(uid,list_promos(), UI.admin_promo_keyboard()); return
        if low=="задания":
            S.send_message(uid,"Задания:", UI.admin_tasks_keyboard()); return
        if low=="список задач":
            S.send_message(uid,list_tasks_admin(), UI.admin_tasks_keyboard()); return
        if low=="добавить задачу":
            S.admin_state[uid]="task_add"; S.send_message(uid,"ключ|Название|Описание|награда|cooldown", UI.admin_tasks_keyboard()); return
        if low=="удалить задачу":
            S.admin_state[uid]="task_del"; S.send_message(uid,"Введите ключ:", UI.admin_tasks_keyboard()); return
        if low=="отзывы":
            S.send_message(uid,"Отзывы:", UI.admin_reviews_keyboard()); return
        if low=="список отзывов":
            S.send_message(uid,list_pending_reviews(), UI.admin_reviews_keyboard()); return
        if low=="управление пользователями":
            S.send_message(uid,"Блокировки:", UI.admin_user_management_keyboard()); return
        if low=="заблокировать пользователя":
            S.admin_state[uid]="um_block"
            S.send_message(uid,"Формат: id all|feat_bonus,feat_loan|none [days] [причина]", UI.admin_user_management_keyboard()); return
        if low=="разблокировать пользователя":
            S.admin_state[uid]="um_unblock"
            S.send_message(uid,"Формат: id [feature|all]", UI.admin_user_management_keyboard()); return
        if low=="статус пользователя":
            S.admin_state[uid]="um_status"; S.send_message(uid,"Введите id:", UI.admin_user_management_keyboard()); return
        if low=="изменить досье":
            S.admin_state[uid]="um_dossier"; S.send_message(uid,"Формат: id|Текст досье", UI.admin_user_management_keyboard()); return
        if low=="список блокировок":
            S.send_message(uid,list_blocked(), UI.admin_user_management_keyboard()); return

        # Text commands for review moderation
        if low.startswith("одобрить отзыв "):
            # Parse "одобрить отзыв [ID]"
            parts = text.split()
            if len(parts) >= 3:
                review_id = parts[2]
                result = approve_review(review_id, uid)
                S.send_message(uid, result)
            else:
                S.send_message(uid, "Формат: одобрить отзыв [ID]")
            return

        if low.startswith("отклонить отзыв "):
            # Parse "отклонить отзыв [ID]"
            parts = text.split()
            if len(parts) >= 3:
                review_id = parts[2]
                result = reject_review(review_id, uid)
                S.send_message(uid, result)
            else:
                S.send_message(uid, "Формат: отклонить отзыв [ID]")
            return

        S.send_message(uid,"Команда не распознана.", UI.admin_keyboard())
        return

    # ===== Меню пользователя =====
    menu=st.get('menu')
    if menu=='bonus':
        if "бонус часа" in low:
            ok,msg=S.feature_enabled(uid,"feat_bonus")
            if ok: captcha_or_run(uid,'hourly_bonus')
            else: S.send_message(uid,f"⚠️ {msg}")
            st.pop('menu',None); return
        if "бонус дня" in low:
            ok,msg=S.feature_enabled(uid,"feat_bonus")
            if ok: captcha_or_run(uid,'daily_bonus')
            else: S.send_message(uid,f"⚠️ {msg}")
            st.pop('menu',None); return
        if "промокод" in low:
            ok,msg=S.feature_enabled(uid,"feat_promo")
            if ok: captcha_or_run(uid,'promo_enter')
            else: S.send_message(uid,f"⚠️ {msg}")
            st.pop('menu',None); return
        if "задания" in low:
            ok,msg=S.feature_enabled(uid,"feat_tasks")
            if not ok:
                S.send_message(uid,f"⚠️ {msg}", UI.main_keyboard(adm))
                st.pop('menu',None); return
            st['menu']='tasks'; show_tasks(uid); return
        if "назад" in low:
            st.pop('menu',None)
            S.send_message(uid,"🔙 Главное меню", UI.main_keyboard(adm)); return
        show_bonus(uid); return

    if menu=='tasks':
        if "получить награду" in low:
            captcha_or_run(uid,'claim_task'); st.pop('menu',None); return
        if "обновить задачи" in low:
            show_tasks(uid); return
        if "назад" in low:
            st.pop('menu',None); show_bonus(uid); return
        show_tasks(uid); return

    if menu=='users':
        if "пробить" in low:
            st['probe']=True
            S.send_message(uid,"Ссылка / id:", UI.users_menu_keyboard()); return
        if 'probe' in st:
            tgt=extract_user_id(text)
            if tgt: S.send_message(uid, build_dossier(tgt), UI.users_menu_keyboard())
            else: S.send_message(uid,"Не удалось.", UI.users_menu_keyboard())
            st.pop('probe',None); return
        if "оставить отзыв" in low:
            ok,msg=S.feature_enabled(uid,"feat_users")
            if not ok: S.send_message(uid,f"⚠️ {msg}", UI.users_menu_keyboard()); return
            start_review(uid); st.pop('menu',None); return
        if "мои отзывы" in low:
            S.send_message(uid, list_my_reviews(uid), UI.users_menu_keyboard()); return
        if "мой рейтинг" in low:
            S.send_message(uid, rating_summary(uid), UI.users_menu_keyboard()); return
        if "топ пользов" in low or "топ" in low:
            S.send_message(uid, top_users(), UI.users_menu_keyboard()); return
        if "назад" in low:
            st.pop('menu',None)
            S.send_message(uid,"🔙 Главное меню", UI.main_keyboard(adm)); return
        S.send_message(uid,"Меню пользователей:", UI.users_menu_keyboard()); return

    if menu=='loan':
        if "подать заявку" in low:
            ok,msg=S.feature_enabled(uid,"feat_loan")
            if ok: captcha_or_run(uid,'loan_start')
            else: S.send_message(uid,f"⚠️ {msg}")
            st.pop('menu',None); return
        if "лимиты" in low:
            info=get_user_info(uid, S.userinfo_db, S.save_userinfo_db)
            lim=loan_limit(info) if info else 0
            S.send_message(uid,f"Лимит: {format_number(lim)}", UI.loan_menu_keyboard()); return
        if "условия займа" in low:
            S.send_message(uid,"📄 Индивидуальное рассмотрение. Укажите сумму и срок.", UI.loan_menu_keyboard()); return
        if "погасить долг" in low:
            captcha_or_run(uid,'loan_repay'); st.pop('menu',None); return
        if "назад" in low:
            st.pop('menu',None); S.send_message(uid,"🔙 Главное меню", UI.main_keyboard(adm)); return
        show_loan_menu(uid); return

    if menu=='collab':
        if "рефка" in low:
            st['menu']='ref'
            S.send_message(uid,"🔗 Реферальное меню (в разработке).", UI.ref_menu_keyboard()); return
        if "назад" in low:
            st.pop('menu',None); S.send_message(uid,"🔙 Главное меню", UI.main_keyboard(adm)); return
        S.send_message(uid,"🤝 Меню сотрудничества (в разработке).", UI.collab_menu_keyboard()); return

    if menu=='ref':
        if "назад" in low:
            st['menu']='collab'
            S.send_message(uid,"🤝 Меню сотрудничества", UI.collab_menu_keyboard()); return
        S.send_message(uid,"🔗 Реферальное меню (в разработке).", UI.ref_menu_keyboard()); return

    # ===== Основные команды =====
    if low in ("начать","start","привет","меню"):
        S.send_message(uid,"👋 Привет! Добро пожаловать. Используй кнопки.",
                       UI.main_keyboard(adm)); return

    if "бонус" in low:
        ok,msg=S.feature_enabled(uid,"feat_bonus")
        if not ok: S.send_message(uid,f"⚠️ {msg}", UI.main_keyboard(adm)); return
        st['menu']='bonus'; show_bonus(uid); return

    if "займ" in low and "подтверд" not in low:
        ok,msg=S.feature_enabled(uid,"feat_loan")
        if not ok: S.send_message(uid,f"⚠️ {msg}", UI.main_keyboard(adm)); return
        st['menu']='loan'; show_loan_menu(uid); return

    if "кешб" in low:
        ok,msg=S.feature_enabled(uid,"feat_cashback")
        if ok: captcha_or_run(uid,'cashback')
        else: S.send_message(uid,f"⚠️ {msg}")
        return

    if "сотруднич" in low:
        ok,msg=S.feature_enabled(uid,"feat_coop")
        if not ok: S.send_message(uid,f"⚠️ {msg}", UI.main_keyboard(adm)); return
        st['menu']='collab'
        S.send_message(uid,"🤝 Меню сотрудничества (в разработке).", UI.collab_menu_keyboard()); return

    if "пользоват" in low or "👥" in low or ("рейтинг" in low and "мой" not in low):
        ok,msg=S.feature_enabled(uid,"feat_users")
        if not ok: S.send_message(uid,f"⚠️ {msg}", UI.main_keyboard(adm)); return
        st['menu']='users'
        S.send_message(uid,"👥 Меню пользователей", UI.users_menu_keyboard()); return

    if "условия" in low:
        show_conditions(uid); return

    if "профиль" in low:
        ok,msg=S.feature_enabled(uid,"feat_profile")
        if not ok: S.send_message(uid,f"⚠️ {msg}", UI.main_keyboard(adm)); return
        S.send_message(uid, build_profile(uid), UI.profile_inline_keyboard()); return

    if "досье" in low:
        S.send_message(uid, build_dossier(uid), UI.profile_inline_keyboard()); return

    if "мой рейтинг" in low:
        S.send_message(uid, rating_summary(uid), UI.profile_inline_keyboard()); return

    if "мои отзывы" in low:
        S.send_message(uid, list_my_reviews(uid), UI.profile_inline_keyboard()); return

    if "оставить отзыв" in low or ("отзыв" in low and "мои" not in low):
        start_review(uid); return

    if "обновить" in low:
        inf=get_user_info(uid, S.userinfo_db, S.save_userinfo_db, force=True)
        S.send_message(uid, "🔄 Обновлено." if inf else "❌ Ошибка.", UI.main_keyboard(adm)); return

    if "погасить долг" in low:
        captcha_or_run(uid,'loan_repay'); return

    if low.startswith("погасил") or low.startswith("внёс") or low.startswith("внес"):
        amt=parse_amount(low)
        if not amt:
            S.send_message(uid,"Формат: погасил 150к", UI.main_keyboard(adm)); return
        ok,msg=register_repay(uid, amt)
        S.send_message(uid,msg, UI.main_keyboard(adm)); return

    if low in ("отмена","❌ отмена"):
        # глобальная отмена
        if 'review_flow' in st: st.pop('review_flow',None); S.send_message(uid,"Отменено.", UI.main_keyboard(adm)); return
        if 'menu' in st: st.pop('menu',None); S.send_message(uid,"🔙 Главное меню", UI.main_keyboard(adm)); return
        S.send_message(uid,"Нечего отменять.", UI.main_keyboard(adm)); return

    if "админ" in low and not adm:
        S.send_message(uid,"⛔ Нет доступа.", UI.main_keyboard(adm)); return

    S.send_message(uid,"❓ Не понял. Используй кнопки или 'меню'.", UI.main_keyboard(adm))
