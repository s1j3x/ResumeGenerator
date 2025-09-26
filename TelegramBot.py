#TelegramBot.py
import asyncio
import logging
import json

from datetime import datetime

from aiogram import Bot, Dispatcher, types, F
from aiogram.filters import CommandStart
from aiogram.fsm.context import FSMContext
from aiogram.fsm.storage.memory import MemoryStorage
from aiogram.client.default import DefaultBotProperties

from LlmClient import LlmCall
from states import ResumeGeneration
import prompts

# Импортируем конфигурацию и парсер
from config import BOT_TOKEN
from ParseVacancyHeadHunter import parse_hh_vacancy

# --- Конфигурация ---
logging.basicConfig(level=logging.INFO)

storage = MemoryStorage()

# Инициализация бота и диспетчера
bot = Bot(token=BOT_TOKEN, default=DefaultBotProperties(parse_mode="HTML"))
dp = Dispatcher()

# Функция для генерации резюме

async def handle_resume_generation(message: types.Message, state: FSMContext):
    await message.answer("Приступаю к генерации резюме...")

    fsm_data = await state.get_data()
    user_data = fsm_data.get('user_data')
    vacancy_analysis = fsm_data.get('vacancy_analysis_result')

    if not vacancy_analysis or not user_data:
        await message.answer("❌ Произошла внутренняя ошибка: не найдены данные для генерации. Пожалуйста, начните сначала.")
        await state.clear()
        return

    generated_resume = await LlmCall(promt_template=prompts.RESUME_GENERATION_PROMPT, vacancy_analysis=vacancy_analysis, user_data=user_data)
    await message.answer("Ваш резюме готов!")
    await message.answer(f"<pre>{generated_resume}</pre>")

    await state.clear()


# --- Обработчики (хэндлеры) ---

# Хэндлер на команду /start
@dp.message(CommandStart())
async def cmd_start(message: types.Message):
    user_name = message.from_user.first_name
    await message.answer(
        f"Здравствуйте, {user_name}!\n\n"
        "Я помогу вам создать резюме, адаптированное под конкретную вакансию. "
        "Просто отправьте мне ссылку на вакансию с сайта hh.ru."
    )

# Хэндлер для сообщений с ссылкой на вакансию
@dp.message(F.text.contains('hh.ru/vacancy/'))
async def handle_hh_link(message: types.Message, state: FSMContext):
    status_message = await message.answer("⏳ Получил ссылку. Начинаю парсинг...")

    vacancy_json = parse_hh_vacancy(message.text)

    if not vacancy_json:
        await status_message.edit_text("❌ К сожалению, не удалось спарсить эту вакансию. Пожалуйста, проверьте ссылку.")
        return

    try:
        vacancy_data = json.loads(vacancy_json)
        description = vacancy_data.get('description')
        title = vacancy_data.get('title', 'unknown_job')
        company = vacancy_data.get('company', 'unknown_company')

        if not description:
            await status_message.edit_text("❌ Не удалось найти описание в вакансии. Анализ невозможен.")
            return

    except json.JSONDecodeError:
        await status_message.edit_text("❌ Ошибка обработки данных после парсинга. Структура страницы могла измениться.")
        return

    await status_message.edit_text("🧠 Парсинг успешен! Отправляю на анализ нейросети...")
    #добавление уникального request_id в промт
    timestamp = datetime.now().strftime("%Y%m%d%H%M%S")
    sanitized_title = "".join(filter(str.isalnum, title))[:20]
    request_id = f"{sanitized_title}-{timestamp}"

    vacancy_analysis = await LlmCall(promt_template=prompts.VACANCY_ANALYSIS_PROMPT, vacancy_description=description, request_id=request_id)

    if not vacancy_analysis:
        await status_message.edit_text("❌ Произошла ошибка при анализе вакансии нейросетью. Попробуйте позже.")
        return

    try:
        llm_data = json.loads(vacancy_analysis)

        final_title = llm_data.get('job_title', title)
        company = vacancy_data.get('company', 'Не найдено')

        hard_skills = ", ".join(llm_data.get('hard_skills', [])) or "Не найдены"
        soft_skills = ", ".join(llm_data.get('soft_skills', [])) or "Не найдены"

        responsibilities_list = llm_data.get('responsibilities', [])
        if responsibilities_list:
            responsibilities_html = "\n".join([f"• {resp}" for resp in responsibilities_list])
        else:
            responsibilities_html = "Не найдены"

        response_text = (
            f"<b>✅ Анализ вакансии завершен!</b>\n\n"
            f"<b>Должность:</b> {final_title}\n"
            f"<b>Компания:</b> {company}\n\n"
            f"<b>Ключевые технические навыки (Hard Skills):</b>\n{hard_skills}\n\n"
            f"<b>Личностные качества (Soft Skills):</b>\n{soft_skills}\n\n"
            f"<b>Основные обязанности:</b>\n{responsibilities_html}"
        )

        await status_message.edit_text(response_text)

    except json.JSONDecodeError:

        await status_message.edit_text("❌ Нейросеть вернула некорректный JSON. Не могу его разобрать.")
        await message.answer(f"<b>Ответ от LLM:</b>\n<pre>{vacancy_analysis}</pre>")

    await state.update_data(vacancy_analysis_result=llm_data)

    await message.answer(
        "Теперь, чтобы я мог составить мощное резюме, подробно расскажите о себе в одном сообщении.<b> Обязательно укажите номер телефона, почту и электронную почту для свзяи.</b>\n\n"
        "Постарайтесь указать:\n"
        "• ФИО и контактные данные (телефон, email).\n"
        "• Опыт работы (компании, должности, годы, обязанности).\n"
        "• Ваше образование.\n\n"
        "Пишите в свободной форме, я постараюсь всё понять."
    )

    await state.set_state(ResumeGeneration.waiting_for_user_story)

#Хэндлер сообщения с информацией о пользователе (+генерация уточняющих вопросов)
@dp.message(ResumeGeneration.waiting_for_user_story, F.text)
async def handle_user_story(message: types.Message, state: FSMContext):
    await message.answer("Отлично, я получил ваш рассказ! Начинаю его анализировать...")

    user_text = message.text

    #parsed_user_data_raw = await ParseUserTextViaLlm(user_text)
    parsed_user_data_raw = await LlmCall(promt_template=prompts.PARSE_TEXT_PROMT, user_text=user_text)

    if not parsed_user_data_raw:
        await message.answer("❌ Произошла ошибка при анализе вашего рассказа. Попробуйте еще раз.")
        return

    questions_for_user_json = await LlmCall(promt_template=prompts.VALIDATE_DATA_PROMT, user_data=json.loads(parsed_user_data_raw))

    if not questions_for_user_json:

        await message.answer("Предоставленная вами информация идеальна! Приступаю к генерации резюме...")
        await handle_resume_generation(message, state)
        return

    try:

        questions_data = json.loads(questions_for_user_json)
        questions_list = questions_data.get('questions')

        if questions_list:
            await message.answer("Для более точной генерации резюме я задам несколько уточняющих вопросов.")
            formatted_questions = "\n".join([f"• {q}" for q in questions_list])
            initial_user_data = json.loads(parsed_user_data_raw)
            await state.update_data(
                user_data=initial_user_data,
                question_asked=questions_list
            )

            await message.answer(f"Постарайтесь ответить на как можно большее количество вопросов:\n"
                             f"<pre>{formatted_questions}</pre>")

            await state.set_state(ResumeGeneration.waiting_for_validation_answer)
        else:

            await message.answer("Предоставленная вами информация идеальна! Приступаю к генерации резюме...")
            await state.update_data(user_data=json.loads(parsed_user_data_raw))
            await handle_resume_generation(message, state)

    except json.JSONDecodeError:
        await message.answer("Нейросеть вернула ответ в некорректном формате. Пропускаю шаг валидации.")

#Хэндлер сообщения с расширенным рассказом пользователя о себе
@dp.message(ResumeGeneration.waiting_for_validation_answer, F.text)
async def handle_user_questions_answer(message: types.Message, state: FSMContext):
    await message.answer("Приступаю к обновлению ваших данных...")

    fsm_data = await state.get_data()
    user_data = fsm_data.get('user_data')
    question_asked = fsm_data.get('question_asked')
    user_answer = message.text

    try:
        updated_user_data = await LlmCall(promt_template=prompts.INTERPRETATE_QUESTIONS_DATA_PROMT, user_data=user_data, question_asked=question_asked, user_answer=user_answer)
        await state.update_data(
            user_data=updated_user_data
        )

        await handle_resume_generation(message, state)
    except json.JSONDecodeError:
        await message.answer("Нейросеть вернула ответ в некорректном формате.")

# Хэндлер для всех остальных сообщений
@dp.message(F.text)
async def handle_other_text(message: types.Message):
    await message.answer("Пожалуйста, отправьте мне корректную ссылку на вакансию с сайта hh.ru.")


# --- Точка входа ---
async def main():
    await bot.delete_webhook(drop_pending_updates=True)
    print("Бот запущен...")
    await dp.start_polling(bot)


if __name__ == "__main__":
    asyncio.run(main())