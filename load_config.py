import logging
from configparser import ConfigParser, Error

def read_config_section(config: ConfigParser, section: str, keys: list):
    """
    Читает секцию конфигурационного файла и возвращает словарь с параметрами.
    
    :param config: Объект ConfigParser
    :param section: Имя секции
    :param keys: Список ключей, которые нужно извлечь
    :return: Словарь с параметрами
    """
    if section not in config:
        logging.error(f"Отсутствует секция [{section}] в файле конфигурации")
        return None

    return {key: config.get(section, key, fallback=None) for key in keys}


def load_commands_from_file(config: ConfigParser) -> dict:
    """
    Загружает команды из .ini-файла в словарь.
    
    Формат файла:
    
    [Commands]
    run access = run access, start access, run a.c.l.
    show config = show config, display settings

    :param file_path: Путь к конфигурационному файлу
    :return: Словарь команд {основная_команда: [вариации]}
    """
    
    try:
        commands_dict = {
            key.lower(): [v.strip().lower() for v in value.split(',')]
            for key, value in config["Commands"].items()
        }

        return commands_dict

    except Exception as e:
        logging.error(f"Ошибка загрузки конфигурации: {e}")
        return


def from_config_file(filename="config.ini", mode="all"):
    """
    Читает конфигурационный файл "config.ini" и возвращает параметры в зависимости от режима.
    
    :param filename: Имя конфигурационного файла
    :param mode: Режим загрузки параметров ("all", "tg", "logs", "commands")
    :return: Кортеж с параметрами или None в случае ошибки
    """

    config = ConfigParser()

    try:
        logging.info(f"Попытка прочитать файл конфигурации: {filename}")
        config.read(filename, encoding='utf-8')

        if mode == "all":
            settings_keys = ["path", "processes", "ips", "log_filename"]
            router_keys = ["device_type", "host", "username", "password", "secret", "interface"]

            settings = read_config_section(config, "Settings", settings_keys)
            router = read_config_section(config, "Router", router_keys)

            if not settings or not router:
                return None

            return (
                settings["path"],
                int(settings["processes"] or 1),
                int(settings["ips"] or 0),
                router["device_type"],
                router["host"],
                router["username"],
                router["password"],
                router["secret"],
                router["interface"],
            )

        elif mode == "tg":
            telegram_keys = ["tocken", "chat_id"]
            telegram = read_config_section(config, "Telegram", telegram_keys)
            return telegram["tocken"], int(telegram["chat_id"])

        elif mode == "logs":
            log_filename = config.get("Settings", "log_filename", fallback=None)
            return log_filename
        
        elif mode == 'commands':
            commands_dict = load_commands_from_file(config)
            return commands_dict

        else:
            logging.error(f'Передано некорректное значение аргумента "mode": {mode}')

    except FileNotFoundError:
        logging.error(f"Файл не найден: {filename}")

    except Error as e:
        logging.error(f"Ошибка чтения файла конфигурации: {e}")

    except Exception as e:
        logging.error(f"Неизвестная ошибка: {e}")

    return


if __name__ == "__main__":
    logs = from_config_file(mode="logs")
    print(f"log filename: {logs}")

    logs = from_config_file(mode="log")
    
    tocken, chat_id = from_config_file(mode='tg')
    print(f"tocken: {tocken}",
          f"chat_id: {chat_id}",
          sep= "\n")

    PATH, PROCESSES, IPS, DEVICE_TYPE, HOST, USERNAME, PASSWORD, SECRET, INTERFACE = from_config_file()

    print(f"path: {PATH}",
          f"processes: {PROCESSES}",
          f"ips: {IPS}",
          f"device_type: {DEVICE_TYPE}",
          f"host: {HOST}",
          f"username: {USERNAME}",
          f"password: {PASSWORD}",
          f"secret: {SECRET}",
          f"interface: {INTERFACE}",
          sep="\n")
    
    commands_dict = from_config_file(mode='commands')

    for key, val in commands_dict.items():
        print(key, val, sep=": ")
    