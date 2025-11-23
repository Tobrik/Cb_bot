import telebot
from telebot import types
import requests
import json

# --- КОНФИГУРАЦИЯ ---
# Вставьте сюда токен вашего Telegram бота
BOT_TOKEN = '8315955307:AAFyhThDTnPPLoTBBXmCavOr47bnr9xwDp4'

# Вставьте сюда токен CryptoBot (из раздела Crypto Pay)
# Если используете тестовую сеть, токен будет другим, а ссылка ниже должна быть testnet-pay.crypt.bot
CRYPTO_BOT_TOKEN = '491044:AAJLQrihyJyJ5YCRIdUq1ywPjHtKARXttoP'

# Имя файла, который будет отправлен после оплаты (должен лежать в папке с ботом)
FILE_TO_SEND = 'file.txt' 

bot = telebot.TeleBot(BOT_TOKEN)

# Словарь для хранения ID счетов пользователей
# В реальном проекте лучше использовать базу данных
invoices = {}

# --- ФУНКЦИИ API CRYPTOBOT ---

def create_invoice(amount, asset='USDT'):
    """Создает счет на оплату в CryptoBot"""
    url = 'https://pay.crypt.bot/api/createInvoice'
    # Если используете Testnet, раскомментируйте строку ниже:
    # url = 'https://testnet-pay.crypt.bot/api/createInvoice'
    
    headers = {'Crypto-Pay-API-Token': CRYPTO_BOT_TOKEN}
    data = {
        'asset': asset,
        'amount': amount,
        'description': 'Оплата товара',
        'allow_comments': False,
        'allow_anonymous': False
    }
    
    try:
        response = requests.get(url, headers=headers, params=data).json()
        if response['ok']:
            return response['result']
        else:
            print(f"Ошибка API: {response}")
            return None
    except Exception as e:
        print(f"Ошибка запроса: {e}")
        return None

def get_invoice_status(invoice_id):
    """Проверяет статус оплаты счета"""
    url = 'https://pay.crypt.bot/api/getInvoices'
    # Если используете Testnet, раскомментируйте строку ниже:
    # url = 'https://testnet-pay.crypt.bot/api/getInvoices'
    
    headers = {'Crypto-Pay-API-Token': CRYPTO_BOT_TOKEN}
    params = {'invoice_ids': invoice_id}
    
    try:
        response = requests.get(url, headers=headers, params=params).json()
        if response['ok'] and response['result']['items']:
            return response['result']['items'][0]['status']
    except Exception as e:
        print(f"Ошибка проверки: {e}")
    return None

# --- ОБРАБОТЧИКИ БОТА ---

@bot.message_handler(commands=['start'])
def start(message):
    # Проверяем, есть ли параметры в команде /start (Deep Link)
    # Формат: /start pay_СУММА (например, /start pay_25.50)
    args = message.text.split()

    if len(args) > 1 and args[1].startswith('pay_'):
        # Извлекаем сумму из Deep Link
        try:
            amount = args[1].split('_')[1]
            # Проверяем, что сумма - это число
            float(amount)

            # Сразу создаем счет на эту сумму
            invoice = create_invoice(amount)

            if invoice:
                invoice_id = invoice['invoice_id']
                pay_url = invoice['pay_url']

                # Сохраняем ID счета для этого чата
                invoices[str(message.chat.id)] = invoice_id

                markup = types.InlineKeyboardMarkup()
                btn_pay = types.InlineKeyboardButton(text=f"Оплатить {amount}$", url=pay_url)
                btn_check = types.InlineKeyboardButton(text="Проверить оплату", callback_data='check_payment')

                markup.add(btn_pay)
                markup.add(btn_check)

                bot.send_message(
                    message.chat.id,
                    f"Счет на сумму {amount} USDT создан!\nПерейдите по ссылке для оплаты и нажмите 'Проверить оплату'.",
                    reply_markup=markup
                )
            else:
                bot.send_message(message.chat.id, "Ошибка при создании счета. Попробуйте позже.")
        except (ValueError, IndexError):
            bot.send_message(message.chat.id, "Ошибка: неверный формат суммы.")
    else:
        # Стандартное приветствие, если нет параметров
        markup = types.InlineKeyboardMarkup()
        btn = types.InlineKeyboardButton("Оплатить 0.1 USDT", callback_data='get_0.1')
        markup.add(btn)

        bot.send_message(
            message.chat.id,
            "Добро пожаловать! Нажмите кнопку ниже, чтобы купить данный товар.",
            reply_markup=markup
        )

@bot.callback_query_handler(func=lambda call: call.data.startswith('get_'))
def handle_buy(call):
    # Парсим сумму из callback_data (например, get_0.1 -> 0.1)
    amount = call.data.split('_')[1]
    
    # Создаем счет
    invoice = create_invoice(amount)
    
    if invoice:
        invoice_id = invoice['invoice_id']
        pay_url = invoice['pay_url'] # Ссылка на оплату
        
        # Сохраняем ID счета для этого чата
        invoices[str(call.message.chat.id)] = invoice_id
        
        markup = types.InlineKeyboardMarkup()
        # Кнопка-ссылка на оплату
        btn_pay = types.InlineKeyboardButton(text=f"Оплатить {amount}$", url=pay_url)
        # Кнопка проверки оплаты
        btn_check = types.InlineKeyboardButton(text="Проверить оплату", callback_data='check_payment')
        
        markup.add(btn_pay)
        markup.add(btn_check)
        
        bot.send_message(
            call.message.chat.id, 
            f"Счет создан! Перейдите по ссылке для оплаты и нажмите 'Проверить оплату'.", 
            reply_markup=markup
        )
    else:
        bot.send_message(call.message.chat.id, "Ошибка при создании счета. Проверьте токен или попробуйте позже.")

@bot.callback_query_handler(func=lambda call: call.data == 'check_payment')
def check_payment(call):
    chat_id = str(call.message.chat.id)
    
    # Проверяем, есть ли счет у пользователя
    if chat_id not in invoices:
        bot.answer_callback_query(call.id, "Счет не найден. Начните заново /start", show_alert=True)
        return

    invoice_id = invoices[chat_id]
    status = get_invoice_status(invoice_id)
    
    if status == 'paid':
        # Если оплачено
        bot.answer_callback_query(call.id, "Оплата прошла успешно!", show_alert=False)
        bot.send_message(call.message.chat.id, "Спасибо за покупку! Вот ваш файл:")
        
        # Отправляем файл
        try:
            with open(FILE_TO_SEND, 'rb') as file:
                bot.send_document(call.message.chat.id, file)
            # Удаляем счет из памяти, чтобы нельзя было получить файл второй раз бесплатно (опционально)
            del invoices[chat_id]
        except FileNotFoundError:
            bot.send_message(call.message.chat.id, "Ошибка: Файл товара не найден на сервере.")
            
    elif status == 'active':
        bot.answer_callback_query(call.id, "Оплата еще не поступила. Попробуйте через минуту.", show_alert=True)
    else:
        bot.answer_callback_query(call.id, f"Статус счета: {status}", show_alert=True)

# Запуск бота
if __name__ == '__main__':
    print("Бот запущен...")
    bot.infinity_polling()