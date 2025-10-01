import logging
import asyncio
from telegram import Bot

# Импорт составляющих скрипт функций из файлов
from load_config import from_config_file # Загрузка данных из файла конфигурации
from julius import check_for_julius_is_installed, julius_switch_command # Обработка голосовых команд в текстовые при помощи Julius
from load_botnet import load_spamhaus_drop_list, generate_acl_commands # Загрузка IP-адресов Botnet из txt-файла, Конфигурирование команд для маршрутизатора
from acl import ACL_WAN_IN # Запуск скриптов для подключения к маршрутизатору
from telegram_bot import load_logs, send_notification, run_bot_async # Запуск telegram-бота


# Основная функция
async def main(chat_id, logs, tocken):
    """
    Главная функция запуска системы.
    """
    try:
        print("Система Управления Инцидентами Информационной Безопасности была успешно запущена")

        logging.info("Система Управления Инцидентами Информационной Безопасности была успешно запущена")

        tg_bot = Bot(token=tocken)

        await send_notification(tg_bot, chat_id, "🤖 Система Управления Инцидентами Информационной Безопасности была успешно запущена")

        CONFIG_PARAMS = from_config_file()
        if CONFIG_PARAMS is None:
            await send_notification(tg_bot, chat_id, "❌ Ошибка при загрузке данных из файла конфигурации")
            return
        
        PATH, PROCESSES, IPS, DEVICE_TYPE, HOST, USERNAME, PASSWORD, SECRET, INTERFACE = CONFIG_PARAMS

        botnet_ips_dict = load_spamhaus_drop_list(PATH, PROCESSES, IPS)

        if botnet_ips_dict is None:
            await send_notification(tg_bot, chat_id, "❌ Ошибка при загрузке IP-адресов Botnet")
            return

        commands_dict = from_config_file(mode='commands')

        if not commands_dict:
            await send_notification(tg_bot, chat_id, "❌ Ошибка при загрузке конфигурационных команд")
            return

        router = {
            'device_type': DEVICE_TYPE,
            'host': HOST,
            'username': USERNAME,
            'secret': SECRET,
            'password': PASSWORD
        }

        julius_is_installed = check_for_julius_is_installed()
        while True:
            if julius_is_installed:
                run = julius_switch_command(commands_dict=commands_dict)
            
            else:
                run = input("Введите команду: ")
                # Не в тестовых условиях на 1 ноутбуке вместо 
                # run = input("Введите команду: ") будет break для прерывания цикла while 
                # т.к. Julius принимает голосовые команды с АТС, 
                # т.е. у администратора нет доступа к терминалу во время работы скрипта

            if run == "run access":
                await send_notification(tg_bot, chat_id, "⚙️ Запуск многопроцессорного применения правил для списка доступа ACL_WAN_IN...")

                notification = ""

                acl_commands_dict = generate_acl_commands(ips_lists_dict=botnet_ips_dict, mode="apply")
                results_list = ACL_WAN_IN(router=router, acl_commands_dict=acl_commands_dict, interface=INTERFACE, max_processes=PROCESSES, mode='apply')

                if not results_list:
                    break

                results, elapsed_time = results_list
                for process_id, result in results.items():
                    if result:
                        notification += f'✅ [Process-{process_id}] Список доступа "ACL_WAN_IN" был применен успешно\n\n'
                    else:
                        notification += f'❌ [Process-{process_id}] Ошибка применения списка доступа "ACL_WAN_IN"\n\n'
                
                await send_notification(tg_bot, chat_id, notification + f"⏳ Время выполнения: {elapsed_time:.2f} секунд")
            
            elif run == "cancel access":
                await send_notification(tg_bot, chat_id, "⚙️ Запуск многопроцессорной отмены правил для списка доступа ACL_WAN_IN...")

                notification = ""

                acl_commands_dict = generate_acl_commands(ips_lists_dict=botnet_ips_dict, mode="cancel")
                results_list = ACL_WAN_IN(router=router, acl_commands_dict=acl_commands_dict, interface=INTERFACE, max_processes=PROCESSES, mode='cancel')

                if not results_list:
                    break

                results, elapsed_time = results_list
                for process_id, result in results.items():
                    if result:
                        notification += f'✅ [Process-{process_id}] IP-адреса Botnet были удалены из списка доступа "ACL_WAN_IN"\n\n'
                    else:
                        notification += f'❌ [Process-{process_id}] Ошибка при удалении IP-адресов из списка доступа "ACL_WAN_IN"\n\n'

                await send_notification(tg_bot, chat_id, notification + f"⏳ Время выполнения: {elapsed_time:.2f} секунд") 

            elif run == 'send log file':
                await load_logs(tg_bot, chat_id, logs)

            elif not run:
                logging.info("Скрипт остановлен")
                print("Скрипт остановлен")
                # Не в тестовых условиях на 1 ноутбуке не будет этого блока с условием 
                # см. строки 54-58
                break
    
    except KeyboardInterrupt:
        print("Программа прервана пользователем.")
        logging.warning("Программа прервана пользователем.")

    finally:
        await send_notification(tg_bot, chat_id, "⏹️ Скрипт остановлен")
        return
        
    
# Параллельный запуск
async def main_with_bot(chat_id, logs, tocken):
    try:
        bot_task = asyncio.create_task(run_bot_async(tocken))  # Асинхронный запуск бота
        await main(chat_id, logs, tocken)
        await bot_task
    
    except RuntimeError:
        pass


if __name__ == "__main__":
    LOG_FILE_PATH = from_config_file(mode="logs")

    if LOG_FILE_PATH is None:
        raise ValueError("Ошибка: Не удалось загрузить путь к лог-файлу из конфигурационного файла.")
    
    # Настройка логирования
    logging.basicConfig(
        filename=LOG_FILE_PATH,
        level=logging.DEBUG,
        format='%(asctime)s - %(levelname)s - %(message)s',
        datefmt='%Y-%m-%d %H:%M:%S'
    )

    # Получаем параметры из конфигурационного файла
    TG_CONFIG = from_config_file(mode="tg")

    if TG_CONFIG is None:
        raise ValueError("Ошибка: Не удалось загрузить параметры Telegram из конфигурационного файла.")

    TOCKEN, AUTHORIZED_CHAT_ID = TG_CONFIG

    asyncio.run(main_with_bot(chat_id=AUTHORIZED_CHAT_ID, logs=LOG_FILE_PATH, tocken=TOCKEN))
