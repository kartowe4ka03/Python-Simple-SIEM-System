import logging
import requests
import json
import os


def load_spamhaus_drop_list(filename: str, processes: int, n):
    """Основная функция для получения данных с приоритетом сетевого запроса"""
    url = "https://www.spamhaus.org/drop/drop_v4.json"
    
    try:
        print(f'Начата загрузка данных...')
        logging.info(f'Начата загрузка данных...')
        # Попытка сетевого запроса
        response = requests.get(url, timeout=15)
        response.raise_for_status()
        
        print(f'Сохранение данных в файл: "{filename}"...')
        logging.info(f'Сохранение данных в файл: "{filename}"...')
        # Сохраняем свежие данные в файл
        with open(filename, "w") as f:
            f.write(response.text)
            
        print("Данные успешно обновлены")
        logging.info("Данные успешно обновлены")

        print(f'Загрузка завершена. Начата обработка данных...')
        logging.info(f'Загрузка завершена. Начата обработка данных...')
        return parse_data(response.text, processes, n)
        
    except requests.exceptions.RequestException as e:
        print(f"Ошибка при выполнении сетевого запроса: {e}")
        logging.error(f"Ошибка при выполнении сетевого запроса: {e}")

        print(f'Попытка использовать локальный файл: "{filename}"...')
        logging.info(f'Попытка использовать локальный файл: "{filename}"...')
        
        try:
            # Проверяем существование файла
            if not os.path.exists(filename) or os.path.getsize(filename) == 0:
                print(f'Локальный файл отсутствует или пуст: {filename}')
                logging.error(f'Локальный файл отсутствует или пуст: {filename}')
                return
                
            # Читаем данные из файла
            print(f'Начата загрузка данных из файла: "{filename}"...')
            logging.info(f'Начата загрузка данных из файла: "{filename}"...')
            with open(filename, "r") as f:
                file_content = f.read()
            
            print(f'Загрузка завершена. Начата обработка данных...')
            logging.info(f'Загрузка завершена. Начата обработка данных...')
            return parse_data(file_content, processes, n)
            
        except Exception as file_error:
            print(f"Ошибка чтения файла: {file_error}")
            logging.error(f"Ошибка чтения файла: {file_error}")
            return
    
    except Exception as e:
        print(f"Неизвестная ошибка: {e}")
        logging.error(f"Неизвестная ошибка: {e}")
        return


def parse_data(raw_data, processes: int, n: int):
    """Парсинг данных из сырого текста"""
    result = []
    
    for line in raw_data.split('\n'):
        line = line.strip()
        if not line:
            continue
            
        try:
            entry = json.loads(line)
            if "cidr" in entry:
                cidr = entry["cidr"]
                if '/' in cidr:
                    ip_part, prefix_str = cidr.split('/', 1)
                    prefix = int(prefix_str)
                    inverted_mask = prefix_to_inverted_mask(prefix)
                    if inverted_mask:
                        result.append(f"{ip_part} {inverted_mask}")
        except json.JSONDecodeError:
            continue
    
    try:
        if 0 < n <= len(result):
            result = result[:n]

        else:
            logging.warning(f"Задан некорректный параметр количества IP-адресов: {n}")
            logging.warning(f"Для работы было взято максимальное количество IP-адресов: {len(result)}")
        
        logging.info(f'{len(result)} IP-адресов были загружены')
        print(f'{len(result)} IP-адресов были загружены')

        # Определяем размер каждого подсписка
        chunk_size = len(result) // processes
        remainder = len(result) % processes

        print(f"Распределение {len(result)} IP-адресов по {processes} {'процессу' if processes == 1 else 'процессам'}")
        logging.info(f"Распределение {len(result)} IP-адресов по {processes} {'процессу' if processes == 1 else 'процессам'}")

        ips_lists_dict = {}
        start = 0
        for i in range(processes):
            extra = 1 if remainder > 0 else 0
            end = start + chunk_size + extra
            ips_lists_dict[i + 1] = result[start:end]
            start = end
            remainder -= 1

        return ips_lists_dict
    
    except Exception as e:
        logging.error(f"Ошибка Чтения IP-адресов Botnet: {e}")
        print(f"Ошибка Чтения IP-адресов Botnet: {e}")
        return


def prefix_to_inverted_mask(prefix):
    """Конвертирует префикс CIDR в инвертированную маску"""
    try:
        if prefix < 0 or prefix > 32:
            return
            
        mask = (0xFFFFFFFF << (32 - prefix)) & 0xFFFFFFFF
        inverted_mask = ~mask & 0xFFFFFFFF
        
        return ".".join([
            str((inverted_mask >> 24) & 0xFF),
            str((inverted_mask >> 16) & 0xFF),
            str((inverted_mask >> 8) & 0xFF),
            str(inverted_mask & 0xFF)
        ])
    except Exception as e:
        print(f'Ошибка при вычислении инверсивной битовой маски: {e}')
        logging.info(f'Ошибка при вычислении инверсивной битовой маски: {e}')
        return
    

def generate_acl_commands(ips_lists_dict: dict, mode: str):
    if mode not in {"apply", "cancel"}:
        raise ValueError(f"Передано некорректное значение аргумента mode: {mode}")

    acl_commands_dict = {key: ['ip access-list extended ACL_WAN_IN'] for key in ips_lists_dict}
    
    if mode == "apply":
        acl_commands_dict[1].append("no 10 permit ip any any")

    # Генерация ACL для IP-адресов
    command_number = 10
    acl_action = "deny" if mode == "apply" else "no"

    for key, ip_list in ips_lists_dict.items():
        acl_commands_dict[key] += [
            f"{acl_action if acl_action == 'no' else ''} {command_number + (i * 10)} deny ip {ip} any log"
            for i, ip in enumerate(ip_list)
        ]
        command_number += len(ip_list) * 10

    # Заключительные правила
    last_key = max(acl_commands_dict.keys())
    final_rules = {
        "apply": [f"{command_number} permit ip any any"],
        "cancel": [f"no {command_number} permit ip any any", "10 permit ip any any"]
    }

    acl_commands_dict[last_key].extend(final_rules[mode])

    return acl_commands_dict
    

if __name__ == "__main__":
    botnet_ips_dict = load_spamhaus_drop_list(filename = "spamhaus_drop_v4.json", processes=5, n=10)
    acl_commands_dict = generate_acl_commands(ips_lists_dict=botnet_ips_dict, mode="cancel")

    for key, val in acl_commands_dict.items():
        print(key, val, sep=': ')