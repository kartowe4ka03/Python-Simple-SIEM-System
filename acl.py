import logging
import time
from netmiko import ConnectHandler
from multiprocessing import Process, Queue
from queue import Empty  # Для безопасного чтения очереди

def acl_worker(task_queue: Queue, result_queue: Queue, router: dict, interface: str):
    """ Воркер для применения ACL-команд """

    process_id = None
    try:
        with ConnectHandler(**router, timeout=10) as conn:  # Устанавливаем тайм-аут
            conn.enable()

            while True:
                try:
                    task = task_queue.get(timeout=3)  # Ожидание задачи
                except Empty:
                    break  # Очередь пуста, завершаем процесс

                if task is None:
                    break  # Завершение работы

                process_id, acl_commands = task
                logging.info(f"[{process_id}] Обработка задачи")
                print(f"[{process_id}] Обработка задачи")

                # Применяем ACL
                conn.send_config_set(acl_commands)

                # Применяем ACL на интерфейс (делаем в одном блоке)
                conn.send_config_set([f'interface {interface}', 'ip access-group ACL_WAN_IN in'])

                # Сохраняем конфигурацию
                conn.send_command('write memory')

                logging.info(f"[{process_id}] Задача выполнена успешно.")
                print(f"[{process_id}] Задача выполнена успешно.")
                result_queue.put((process_id, True))

    except KeyboardInterrupt:
        logging.warning(f"[Worker] Прервано пользователем")

    except Exception as e:
        logging.error(f"[Worker] Ошибка: {e}")
        result_queue.put((process_id, False))


def ACL_WAN_IN(router: dict, acl_commands_dict: dict, interface: str, max_processes: int, mode: str):
    """ Управление ACL через multiprocessing """

    start_time = time.time()
    if mode == "apply":
        logging.info("Запуск многопроцессорного применения правил для списка доступа ACL_WAN_IN...")
        print("Запуск многопроцессорного применения правил для списка доступа ACL_WAN_IN...")
    
    elif mode == "cancel":
        logging.info("Запуск многопроцессорной отмены правил для списка доступа ACL_WAN_IN...")
        print("Запуск многопроцессорной отмены правил для списка доступа ACL_WAN_IN...")
    
    else:
        raise ValueError(f'Передано некорректное значение в аргумент "mode": "{mode}"')

    task_queue = Queue()
    result_queue = Queue()

    # Заполняем очередь задач
    for process_id, acl_commands in acl_commands_dict.items():
        task_queue.put((process_id, acl_commands))

    # Добавляем 'sentinel' (None) для корректного завершения процессов
    for _ in range(max_processes):
        task_queue.put(None)

    # Запускаем процессы
    processes = [Process(target=acl_worker, args=(task_queue, result_queue, router, interface)) for _ in range(max_processes)]
    
    try:
        for p in processes:
            p.start()

        for p in processes:
            p.join()

    except KeyboardInterrupt:
        logging.warning("Прерывание пользователем! Завершаем процессы...")
        for p in processes:
            p.terminate()  # Принудительное завершение
        for p in processes:
            p.join()  # Дожидаемся завершения

        return

    # Собираем результаты
    results = {}
    while not result_queue.empty():
        process_id, result = result_queue.get()
        results[process_id] = result

    elapsed_time = time.time() - start_time
    print(f"Время работы скрипта: {elapsed_time:.2f} секунд")
    logging.info(f"Время работы скрипта: {elapsed_time:.2f} секунд")
    return results, elapsed_time



if __name__ == "__main__":
    from load_botnet import load_spamhaus_drop_list, generate_acl_commands
    from load_config import from_config_file

    CONFIG_PARAMS = from_config_file()

    if not CONFIG_PARAMS:
        raise(ValueError("Принудительная остановка"))
    
    PATH, PROCESSES, IPS, COMMANDS, DEVICE_TYPE, HOST, USERNAME, PASSWORD, SECRET, INTERFACE = CONFIG_PARAMS

    botnet_ips_dict = load_spamhaus_drop_list(PATH, PROCESSES, IPS)

    router = {
        'device_type': DEVICE_TYPE,
        'host': HOST,
        'username': USERNAME,
        'secret': SECRET,
        'password': PASSWORD
        
    }

    while True:
        run = input("Введите команду: ")
        if run == "run access":
            acl_commands_dict = generate_acl_commands(ips_lists_dict=botnet_ips_dict, mode="apply")
            results, elapsed_time = ACL_WAN_IN(router=router, acl_commands_dict=acl_commands_dict, interface=INTERFACE, max_processes=PROCESSES, mode='apply') 

        elif run == "cancel access": 
            acl_commands_dict = generate_acl_commands(ips_lists_dict=botnet_ips_dict, mode="cancel")
            results, elapsed_time = ACL_WAN_IN(router=router, acl_commands_dict=acl_commands_dict, interface=INTERFACE, max_processes=PROCESSES, mode='cancel')

        elif not run:
            logging.info("Скрипт остановлен")
            print("Скрипт остановлен")
            # Не в тестовых условиях на 1 ноутбуке не будет этого блока с условием 
            # см. строки 54-58
            break