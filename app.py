import json
import random
from vk_api import VkApi
from vk_api.longpoll import VkLongPoll, VkEventType

from config import GROUP_TOKEN, USER_TOKEN
from bot_logic import init_external, handle_message, handle_payload

def main():
    vk_session = VkApi(token=GROUP_TOKEN)
    vk = vk_session.get_api()
    longpoll = VkLongPoll(vk_session)

    user_session = VkApi(token=USER_TOKEN)
    user_vk = user_session.get_api()

    init_external(vk, user_vk, longpoll)

    print("✅ Бот запущен. Ожидание событий...")
    for event in longpoll.listen():
        try:
            if event.type == VkEventType.MESSAGE_NEW and event.to_me:
                uid = event.user_id
                text = event.text or ""
                payload_raw = None
                try:
                    payload_raw = event.extra.get('payload')
                except Exception:
                    pass
                if payload_raw:
                    try:
                        payload = json.loads(payload_raw)
                    except Exception:
                        payload = None
                    if payload:
                        handle_payload(uid, payload)
                        continue
                handle_message(uid, text)
        except Exception as e:
            print("Ошибка обработки:", e)

if __name__ == "__main__":
    main()
