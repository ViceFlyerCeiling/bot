"""FSM-состояния модуля бронирования."""

from aiogram.fsm.state import State, StatesGroup


class BookingForm(StatesGroup):
    choosing_service = State()
    choosing_date = State()
    choosing_time = State()
    waiting_name = State()
    waiting_phone = State()
    confirm = State()
