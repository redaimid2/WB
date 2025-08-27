from vk_api import VkApi
from vk_api.longpoll import VkLongPoll

from config import GROUP_TOKEN, USER_TOKEN
import bot_logic

def main():
    vk_session = VkApi(token=GROUP_TOKEN)
    vk = vk_session.get_api()
    longpoll = VkLongPoll(vk_session)

    user_session = VkApi(token=USER_TOKEN)
    user_vk = user_session.get_api()

    bot_logic.init_bot(vk, user_vk)
    print("✅ Бот запущен")

    for event in longpoll.listen():
        try:
            bot_logic.handle_event(event)
        except Exception as e:
            print("❌ Ошибка:", e)

if __name__ == "__main__":
    main()
