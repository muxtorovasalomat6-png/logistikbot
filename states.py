from aiogram.fsm.state import State, StatesGroup


class AddChannel(StatesGroup):
    waiting_forward = State()


class AddMessage(StatesGroup):
    waiting_text = State()


class ScheduleOnce(StatesGroup):
    waiting_datetime = State()


class ScheduleInterval(StatesGroup):
    waiting_minutes = State()
