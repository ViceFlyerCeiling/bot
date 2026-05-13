"""FSM-состояния модуля заявок."""

from aiogram.fsm.state import State, StatesGroup


class LeadForm(StatesGroup):
    waiting_name = State()
    waiting_phone = State()
    waiting_service = State()
    waiting_comment = State()
    confirm = State()
