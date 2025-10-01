import logging
import subprocess
from time import time
from select import select


def return_key(dictionary: dict, value):
    for key in dictionary.keys():
        if value in dictionary[key]:
            return key
            

def check_for_julius_is_installed():
    try:
        subprocess.Popen(
            ['julius', '-C', 'mic.jconf', '-dnnconf', 'dnn.jconf'],
            stdout=subprocess.PIPE,
            stderr=subprocess.STDOUT,
            text=True
        )
        return True
    
    except FileNotFoundError:
        logging.error("Julius не найден. Убедитесь, что он установлен")
        print("Julius не найден. Убедитесь, что он установлен")
        return False
    

def julius_switch_command(commands_dict, timeout=15):
    """
    Запускает Julius и обрабатывает его вывод.

    Если в течение `timeout` секунд после запуска не появится строка "<<< please speak >>>",
    процесс завершается автоматически.
    """
    try:
        with subprocess.Popen(['julius', '-C', 'mic.jconf', '-dnnconf', 'dnn.jconf'],
                              stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True) as process:

            if process.poll() is not None:
                logging.error("Не удалось запустить Julius. Проверьте настройки.")
                return False

            start_time = time()  # Засекаем время старта
            while True:
                elapsed_time = time() - start_time
                
                # Проверяем, есть ли данные в stdout без блокировки
                rlist, _, _ = select([process.stdout], [], [], 1)
                if process.stdout in rlist:
                    line = process.stdout.readline().strip()

                    if not line:
                        continue

                    if "STAT: AD-in thread created" in line:
                        break  # Выходим из цикла ожидания, таймер больше не нужен
                
                # Если время ожидания превысило `timeout`, завершаем процесс
                if elapsed_time > timeout:
                    logging.warning(f"Тайм-аут {timeout} секунд. Julius завершается.")
                    return None

            logging.info("Julius запущен. Ожидание команды...")
            while True:
                print("<<< please speak >>>")
                # После обнаружения "<<< please speak >>>" продолжаем стандартную обработку
                for line in process.stdout:
                    line = line.strip()

                    if line.startswith("sentence1:"):
                        recognized_sentence = line[15:-5].strip()
                        print(f"Распознано: {recognized_sentence}")
                        
                        command = return_key(commands_dict, recognized_sentence)
                        if command:
                            logging.info(f"Идентифицирована голосовая команда: {command}")
                            print(f"Идентифицирована голосовая команда: {command}")
                            return command

    except FileNotFoundError:
        logging.error("Julius не найден. Убедитесь, что он установлен.")
        return None

    except KeyboardInterrupt:
        logging.warning("Программа прервана пользователем.")
        return None

    except Exception as e:
        logging.error(f"Ошибка во время работы Julius: {e}")
        return None
    

if __name__ == "__main__":
    from load_config import from_config_file
    commands_dict = from_config_file(mode='commands')

    julius_switch_command(commands_dict=commands_dict)


