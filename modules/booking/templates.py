"""Тексты сообщений модуля бронирования."""

CHOOSE_SERVICE = "Выберите услугу:"
CHOOSE_DATE = "Выберите дату:"
CHOOSE_TIME = "Выберите время:"
ASK_NAME = "Как вас зовут?"
ASK_PHONE = "Введите номер телефона:"
NO_SERVICES = "Услуги пока не добавлены."
NO_DATES = "Нет доступных дат для этой услуги."
NO_SLOTS = "Нет свободных слотов на эту дату."
SLOT_TAKEN = "К сожалению, этот слот уже занят. Выберите другой."

CONFIRM_TEXT = (
    "Подтвердите запись:\n"
    "🔧 {service}\n"
    "📅 {date}\n"
    "🕐 {time}\n"
    "👤 {name}\n"
    "📞 {phone}\n"
    "\nВсё верно?"
)

SUCCESS_TEXT = "✅ Вы записаны! Ждём вас {date} в {time}."
CANCEL_TEXT = "❌ Запись отменена."
CANCEL_BOOKING_SUCCESS = "✅ Запись #{booking_id} отменена."
CANCEL_BOOKING_NOT_FOUND = "Запись не найдена или уже отменена."
SERVICE_ADDED = "✅ Услуга «{name}» добавлена (длительность: {duration} мин)."
SLOTS_GENERATED = "✅ Слоты сгенерированы на {days} дней вперёд."
