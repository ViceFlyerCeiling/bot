"""
Тексты сообщений модуля заявок.
Меняются под клиента без правки handlers.
"""

START_TEXT = "Привет! Чем могу помочь?"
ASK_NAME = "Как вас зовут?"
ASK_PHONE = "Введите номер телефона:"
ASK_SERVICE = "Какая услуга вас интересует?"
ASK_COMMENT = "Есть пожелания? (или отправьте «-» для пропуска)"
CONFIRM_TEXT = (
    "Проверьте заявку:\n"
    "👤 {name}\n"
    "📞 {phone}\n"
    "🔧 {service}\n"
    "{comment_line}"
    "\nВсё верно?"
)
SUCCESS_TEXT = "✅ Заявка принята! Скоро свяжемся с вами."
CANCEL_TEXT = "❌ Отменено."
ERROR_DB = "Произошла ошибка. Попробуйте чуть позже."
ERROR_WEBHOOK = "Заявка сохранена, но уведомление не отправлено."
SPAM_TEXT = "⏳ Вы уже оставляли заявку. Мы скоро свяжемся!"
SKIP_TEXT = "Пропустить"


def format_confirm(name: str, phone: str, service: str, comment: str = "") -> str:
    comment_line = f"💬 {comment}\n" if comment else ""
    return CONFIRM_TEXT.format(
        name=name, phone=phone, service=service, comment_line=comment_line
    )
