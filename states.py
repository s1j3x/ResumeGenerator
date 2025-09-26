# states.py
from aiogram.fsm.state import State, StatesGroup

class ResumeGeneration(StatesGroup):
    waiting_for_user_story = State()
    waiting_for_validation_answer = State()
    start_generation = State()
