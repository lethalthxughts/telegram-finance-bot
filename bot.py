import os
import sqlite3
from datetime import datetime
from dotenv import load_dotenv
from telegram import Update, ReplyKeyboardMarkup, KeyboardButton
from telegram.ext import Application, CommandHandler, MessageHandler, filters, ContextTypes

# Загружаем токен из .env файла
load_dotenv()
TOKEN = os.getenv('BOT_TOKEN')

# Создаем базу данных
def init_db():
    conn = sqlite3.connect('finance.db')
    cursor = conn.cursor()
    cursor.execute('''
        CREATE TABLE IF NOT EXISTS expenses (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            user_id INTEGER,
            amount REAL,
            category TEXT,
            description TEXT,
            date TEXT
        )
    ''')
    conn.commit()
    conn.close()

# Клавиатура с основными командами
def get_main_keyboard():
    keyboard = [
        [KeyboardButton("💸 Добавить расход"), KeyboardButton("📊 Статистика")],
        [KeyboardButton("📝 Последние расходы"), KeyboardButton("🗑️ Удалить расход")]
    ]
    return ReplyKeyboardMarkup(keyboard, resize_keyboard=True)

# Команда /start
async def start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user = update.message.from_user
    welcome_text = f"""
👋 Привет, {user.first_name}!

Я помогу тебе отслеживать твои расходы.

📋 Что я умею:
• 💸 Добавлять расходы по категориям
• 📊 Показывать статистику
• 📝 Выводить историю расходов
• 🗑️ Удалять последнюю запись

Просто нажми на кнопку ниже или используй команды!
    """
    await update.message.reply_text(welcome_text, reply_markup=get_main_keyboard())

# Обработка кнопки "Добавить расход"
async def add_expense_start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    await update.message.reply_text(
        "💸 Введи сумму расхода:\n\n"
        "Пример: 1500 или 1500 обед в кафе"
    )
    context.user_data['waiting_for'] = 'amount'

# Сохранение расхода в базу
async def save_expense(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user_text = update.message.text.strip()
    user_id = update.message.from_user.id
    
    try:
        # Разделяем на слова
        words = user_text.split()
        
        if not words:
            await update.message.reply_text("❌ Введите сумму")
            return
        
        # Обрабатываем сумму - заменяем запятые на точки и убираем лишние символы
        amount_str = words[0].replace(',', '.')  # Заменяем запятые на точки
        
        # Убираем все символы, кроме цифр и точки
        clean_amount = ''
        has_dot = False
        for char in amount_str:
            if char.isdigit():
                clean_amount += char
            elif char == '.' and not has_dot:
                clean_amount += char
                has_dot = True
        
        if not clean_amount:
            raise ValueError("Неверная сумма")
        
        # Преобразуем в float
        amount = float(clean_amount)
        
        # Проверяем, что сумма положительная
        if amount <= 0:
            await update.message.reply_text("❌ Сумма должна быть больше нуля!")
            return
        
        # Определяем категорию и описание
        if len(words) == 1:
            # Только сумма: "1500" или "1500.50"
            category = "разное"
            description = "без описания"
        elif len(words) == 2:
            # Сумма + одно слово: "1500 обед" или "1500,50 обед"
            category = words[1]
            description = "без описания"
        else:
            # Сумма + несколько слов: "1500 обед в кафе"
            category = words[1]
            description = ' '.join(words[2:])
        
        # Сохраняем в базу
        conn = sqlite3.connect('finance.db')
        cursor = conn.cursor()
        cursor.execute(
            "INSERT INTO expenses (user_id, amount, category, description, date) VALUES (?, ?, ?, ?, ?)",
            (user_id, amount, category, description, datetime.now().strftime("%Y-%m-%d %H:%M"))
        )
        conn.commit()
        conn.close()
        
        await update.message.reply_text(
            f"✅ Расход добавлен!\n"
            f"💵 Сумма: {amount:.2f} руб\n"
            f"📁 Категория: {category}\n"
            f"📝 Описание: {description}",
            reply_markup=get_main_keyboard()
        )
        
    except ValueError as e:
        await update.message.reply_text(
            "❌ Неверный формат суммы. Используй:\n"
            "• 1500 (целое число)\n"
            "• 1500.50 (с точкой)\n"
            "• 1500,50 (с запятой)\n"
            "• 1500.50 обед\n"
            "• 1500,50 обед в кафе"
        )
    except Exception as e:
        await update.message.reply_text("❌ Произошла ошибка при добавлении расхода")
        
        # Сохраняем в базу
        conn = sqlite3.connect('finance.db')
        cursor = conn.cursor()
        cursor.execute(
            "INSERT INTO expenses (user_id, amount, category, description, date) VALUES (?, ?, ?, ?, ?)",
            (user_id, amount, category, description, datetime.now().strftime("%Y-%m-%d %H:%M"))
        )
        conn.commit()
        conn.close()
        
        await update.message.reply_text(
            f"✅ Расход добавлен!\n"
            f"💵 Сумма: {amount} руб\n"
            f"📁 Категория: {category}\n"
            f"📝 Описание: {description}",
            reply_markup=get_main_keyboard()
        )
        
    except (ValueError, IndexError):
        await update.message.reply_text(
            "❌ Неверный формат. Используй:\n"
            "• 1500\n"
            "• 1500 обед\n" 
            "• 1500 обед в кафе с друзьями"
        )

# Показать статистику
async def show_statistics(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user_id = update.message.from_user.id
    
    conn = sqlite3.connect('finance.db')
    cursor = conn.cursor()
    
    # Общая сумма расходов
    cursor.execute("SELECT SUM(amount) FROM expenses WHERE user_id = ?", (user_id,))
    total = cursor.fetchone()[0] or 0
    
    # Расходы по категориям
    cursor.execute("""
        SELECT category, SUM(amount) 
        FROM expenses 
        WHERE user_id = ? 
        GROUP BY category 
        ORDER BY SUM(amount) DESC
    """, (user_id,))
    
    categories = cursor.fetchall()
    conn.close()
    
    if total == 0:
        await update.message.reply_text("📊 У тебя пока нет расходов!")
        return
    
    stats_text = f"📊 Общая статистика:\n\n"
    stats_text += f"💵 Всего потрачено: {total:.2f} руб\n\n"
    stats_text += "📁 По категориям:\n"
    
    for category, amount in categories:
        percentage = (amount / total) * 100
        stats_text += f"• {category}: {amount:.2f} руб ({percentage:.1f}%)\n"
    
    await update.message.reply_text(stats_text)

# Показать последние расходы
async def show_recent_expenses(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user_id = update.message.from_user.id
    
    conn = sqlite3.connect('finance.db')
    cursor = conn.cursor()
    cursor.execute("""
        SELECT amount, category, description, date 
        FROM expenses 
        WHERE user_id = ? 
        ORDER BY date DESC 
        LIMIT 10
    """, (user_id,))
    
    expenses = cursor.fetchall()
    conn.close()
    
    if not expenses:
        await update.message.reply_text("📝 У тебя пока нет расходов!")
        return
    
    expenses_text = "📝 Последние расходы:\n\n"
    for i, (amount, category, description, date) in enumerate(expenses, 1):
        expenses_text += f"{i}. 💵 {amount} руб\n"
        expenses_text += f"   📁 {category}\n"
        expenses_text += f"   📝 {description}\n"
        expenses_text += f"   📅 {date}\n\n"
    
    await update.message.reply_text(expenses_text)

# Удалить последний расход
async def delete_last_expense(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user_id = update.message.from_user.id
    
    conn = sqlite3.connect('finance.db')
    cursor = conn.cursor()
    
    # Находим последний расход
    cursor.execute("""
        SELECT id, amount, category FROM expenses 
        WHERE user_id = ? 
        ORDER BY date DESC 
        LIMIT 1
    """, (user_id,))
    
    last_expense = cursor.fetchone()
    
    if last_expense:
        expense_id, amount, category = last_expense
        cursor.execute("DELETE FROM expenses WHERE id = ?", (expense_id,))
        conn.commit()
        await update.message.reply_text(
            f"🗑️ Удален расход:\n"
            f"💵 {amount} руб\n"
            f"📁 {category}"
        )
    else:
        await update.message.reply_text("❌ Нет расходов для удаления")
    
    conn.close()

# Обработчик текстовых сообщений
async def handle_message(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user_text = update.message.text
    
    if user_text == "💸 Добавить расход":
        await add_expense_start(update, context)
    elif user_text == "📊 Статистика":
        await show_statistics(update, context)
    elif user_text == "📝 Последние расходы":
        await show_recent_expenses(update, context)
    elif user_text == "🗑️ Удалить расход":
        await show_expenses_for_deletion(update, context)
    elif context.user_data.get('waiting_for') == 'amount':
        await save_expense(update, context)
        context.user_data['waiting_for'] = None
    elif context.user_data.get('waiting_for') == 'expense_to_delete':
        await delete_selected_expense(update, context)
    else:
        await update.message.reply_text(
            "Используй кнопки ниже для управления расходами!",
            reply_markup=get_main_keyboard()
        )


# Функция для показа расходов с номерами
async def show_expenses_for_deletion(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user_id = update.message.from_user.id
    
    conn = sqlite3.connect('finance.db')
    cursor = conn.cursor()
    cursor.execute("""
        SELECT id, amount, category, description, date 
        FROM expenses 
        WHERE user_id = ? 
        ORDER BY date DESC 
        LIMIT 15
    """, (user_id,))
    
    expenses = cursor.fetchall()
    conn.close()
    
    if not expenses:
        await update.message.reply_text("📝 У тебя пока нет расходов для удаления!")
        return
    
    # Сохраняем расходы в user_data для последующего использования
    context.user_data['expenses_for_deletion'] = expenses
    
    expenses_text = "📝 Выбери номер расхода для удаления:\n\n"
    for i, (expense_id, amount, category, description, date) in enumerate(expenses, 1):
        short_date = datetime.strptime(date, "%Y-%m-%d %H:%M").strftime("%d.%m")
        expenses_text += f"{i}. 💵 {amount:.2f} руб | 📁 {category}\n"
        expenses_text += f"   📝 {description} | 📅 {short_date}\n\n"
    
    expenses_text += "➡️ Просто отправь номер расхода, который хочешь удалить"
    
    await update.message.reply_text(expenses_text)
    context.user_data['waiting_for'] = 'expense_to_delete'    

async def delete_selected_expense(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user_text = update.message.text.strip()
    user_id = update.message.from_user.id
    
    try:
        expense_number = int(user_text)
        expenses = context.user_data.get('expenses_for_deletion', [])
        
        if not expenses:
            await update.message.reply_text("❌ Список расходов устарел. Начни заново.")
            context.user_data['waiting_for'] = None
            return
        
        if expense_number < 1 or expense_number > len(expenses):
            await update.message.reply_text(f"❌ Введи число от 1 до {len(expenses)}")
            return
        
        # Получаем выбранный расход
        expense_id, amount, category, description, date = expenses[expense_number - 1]
        
        # Удаляем из базы
        conn = sqlite3.connect('finance.db')
        cursor = conn.cursor()
        cursor.execute("DELETE FROM expenses WHERE id = ? AND user_id = ?", (expense_id, user_id))
        conn.commit()
        conn.close()
        
        await update.message.reply_text(
            f"✅ Расход удален!\n"
            f"💵 Сумма: {amount:.2f} руб\n"
            f"📁 Категория: {category}\n"
            f"📝 Описание: {description}",
            reply_markup=get_main_keyboard()
        )
        
        context.user_data['waiting_for'] = None
        context.user_data['expenses_for_deletion'] = None
        
    except ValueError:
        await update.message.reply_text("❌ Пожалуйста, введи номер расхода (только число)")    


# Основная функция
def main():
    # Инициализируем базу данных
    init_db()
    
    # Создаем приложение
    application = Application.builder().token(TOKEN).build()
    
    # Добавляем обработчики
    application.add_handler(CommandHandler("start", start))
    application.add_handler(CommandHandler("stats", show_statistics))
    application.add_handler(CommandHandler("recent", show_recent_expenses))
    application.add_handler(CommandHandler("delete", show_expenses_for_deletion))

    
    # Обработчик текстовых сообщений
    application.add_handler(MessageHandler(filters.TEXT & ~filters.COMMAND, handle_message))
    
    
    # Запускаем бота
    print("🟢 Бот запущен!")
    application.run_polling()

if __name__ == "__main__":
    main()        