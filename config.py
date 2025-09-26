# config.py
import os
from dotenv import load_dotenv

# Загружаем переменные окружения из файла .env
load_dotenv()

# Получаем токены из переменных окружения
BOT_TOKEN = os.getenv("BOT_TOKEN")
NVIDIA_API_KEY = os.getenv("NVIDIA_API_KEY")

# Проверка, что токены были загружены
if BOT_TOKEN is None:
    raise ValueError("Не удалось загрузить BOT_TOKEN. Убедитесь, что он задан в .env файле.")
if NVIDIA_API_KEY is None:
    raise ValueError("Не удалось загрузить NVIDIA_API_KEY. Убедитесь, что он задан в .env файле.")
