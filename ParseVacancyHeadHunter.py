import requests
from bs4 import BeautifulSoup
import json

# хедер user-agent необходим для маскировки работы скрипта под обычное посещение сайта с браузера
HEADERS = {
    'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/91.0.4472.124 Safari/537.36'
}


def parse_hh_vacancy(url):
    """
    Парсит страницу вакансии с hh.ru и извлекает название, компанию и описание.
    """
    try:
        # GET-запрос на указанный URL
        response = requests.get(url, headers=HEADERS)
        response.raise_for_status()  # Проверяем, что запрос прошел успешно (код 200)

        # Создаем объект BeautifulSoup для парсинга HTML
        soup = BeautifulSoup(response.text, 'lxml')

        # Находим и извлекаем нужные данные по их HTML-тегам и классам
        # Название вакансии
        vacancy_title = soup.find('h1', {'data-qa': 'vacancy-title'})
        clean_vacancy_title = vacancy_title.get_text(strip=True).replace('\n', ' ')

        # Название компании
        company_name = soup.find('a', {'data-qa': 'vacancy-company-name'})
        clean_company_name = company_name.get_text(strip=True).replace('\n', ' ')

        # Блок с описанием вакансии
        description_block = soup.find('div', {'data-qa': 'vacancy-description'})
        clean_description_block = description_block.get_text(strip=True).replace('\n', ' ')

        # Возвращаем результат в виде словаря
        data = {
            'title': clean_vacancy_title,
            'company': clean_company_name,
            'description': clean_description_block,
            'source_url': url
        }
        # Преобразуем словарь в JSON-строку с красивым форматированием

        return json.dumps(data, ensure_ascii=False, indent=4)

    except requests.exceptions.RequestException as e:
        print(f"Ошибка при запросе к URL: {e}")
        return None
    except AttributeError as e:
        print(
            f"Ошибка парсинга: не удалось найти один из элементов на странице. Возможно, структура сайта изменилась. {e}")
        return None
