import logging
from telegram import Update, InlineKeyboardButton, InlineKeyboardMarkup
from telegram.ext import Application, CommandHandler, CallbackQueryHandler, MessageHandler, filters, ContextTypes

# Enable logging
logging.basicConfig(format='%(asctime)s - %(name)s - %(levelname)s - %(message)s', level=logging.INFO)
logger = logging.getLogger(__name__)

# In-memory shopping list: {item: (quantity, bought)}
shopping_list = {}


# Helper: Format the list for display
def format_list():
    if not shopping_list:
        return "🛒 *Shopping List is empty!*"

    lines = ["🛒 *Shopping List*:\n"]
    for item, (qty, bought) in shopping_list.items():
        status = "✅" if bought else "⏳"
        item_text = f"~~{item}~~" if bought else item
        lines.append(f"{status} {item_text} — `{qty}`")
    return "\n".join(lines)


# Start command
async def start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    await update.message.reply_text(
        "🛍️ *Shared Shopping List Bot*\n\n"
        "Commands:\n"
        "/list - View the list\n"
        "/add <item> [quantity] - Add item\n"
        "/remove <item> - Remove item\n"
        "/qty <item> <new_qty> - Change quantity\n"
        "/buy <item> - Mark as bought\n"
        "/unbuy <item> - Unmark as bought\n\n"
        "_Anyone using this bot sees the same list!_",
        parse_mode='Markdown'
    )

async def help_cmd(update: Update, context: ContextTypes.DEFAULT_TYPE):
    await update.message.reply_text(
        "*Available commands*\n"
        "/list – show list\n"
        "/add <item> [qty] – add item\n"
        "/remove <item> – delete item\n"
        "/qty <item> <n> – set quantity\n"
        "/buy <item> – mark bought\n"
        "/unbuy <item> – unmark\n"
        "/menu – interactive list",
        parse_mode='Markdown'
    )

# View list
async def view_list(update: Update, context: ContextTypes.DEFAULT_TYPE):
    await update.message.reply_text(format_list(), parse_mode='Markdown')


# Add item
async def add_item(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if not context.args:
        await update.message.reply_text("❌ Usage: `/add <item> [quantity]`", parse_mode='Markdown')
        return

    item = context.args[0].strip().lower()
    qty = 1
    if len(context.args) > 1:
        try:
            qty = int(context.args[1])
            if qty <= 0:
                raise ValueError
        except ValueError:
            await update.message.reply_text("❌ Quantity must be a positive number.")
            return

    if item in shopping_list:
        old_qty, bought = shopping_list[item]
        shopping_list[item] = (old_qty + qty, bought)
        await update.message.reply_text(f"➕ Added {qty} more `{item}` → Total: `{old_qty + qty}`",
                                        parse_mode='Markdown')
    else:
        shopping_list[item] = (qty, False)
        await update.message.reply_text(f"✅ Added `{item}` × `{qty}`", parse_mode='Markdown')


# Remove item
async def remove_item(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if not context.args:
        await update.message.reply_text("❌ Usage: `/remove <item>`", parse_mode='Markdown')
        return

    item = context.args[0].strip().lower()
    if item in shopping_list:
        del shopping_list[item]
        await update.message.reply_text(f"🗑️ Removed `{item}`", parse_mode='Markdown')
    else:
        await update.message.reply_text(f"❌ `{item}` not in list.", parse_mode='Markdown')


# Change quantity
async def change_qty(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if len(context.args) < 2:
        await update.message.reply_text("❌ Usage: `/qty <item> <new_quantity>`", parse_mode='Markdown')
        return

    item = context.args[0].strip().lower()
    try:
        new_qty = int(context.args[1])
        if new_qty <= 0:
            raise ValueError
    except ValueError:
        await update.message.reply_text("❌ Quantity must be a positive number.")
        return

    if item in shopping_list:
        _, bought = shopping_list[item]
        shopping_list[item] = (new_qty, bought)
        await update.message.reply_text(f"🔢 `{item}` → `{new_qty}`", parse_mode='Markdown')
    else:
        await update.message.reply_text(f"❌ `{item}` not in list.", parse_mode='Markdown')


# Mark as bought
async def buy_item(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if not context.args:
        await update.message.reply_text("❌ Usage: `/buy <item>`", parse_mode='Markdown')
        return

    item = context.args[0].strip().lower()
    if item in shopping_list:
        qty, _ = shopping_list[item]
        shopping_list[item] = (qty, True)
        await update.message.reply_text(f"✅ *Bought:* ~~{item}~~ × `{qty}`", parse_mode='Markdown')
    else:
        await update.message.reply_text(f"❌ `{item}` not in list.", parse_mode='Markdown')


# Unmark as bought
async def unbuy_item(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if not context.args:
        await update.message.reply_text("❌ Usage: `/unbuy <item>`", parse_mode='Markdown')
        return

    item = context.args[0].strip().lower()
    if item in shopping_list:
        qty, _ = shopping_list[item]
        shopping_list[item] = (qty, False)
        await update.message.reply_text(f"⏳ *Back to list:* {item} × `{qty}`", parse_mode='Markdown')
    else:
        await update.message.reply_text(f"❌ `{item}` not in list.", parse_mode='Markdown')


# Optional: Inline list with buttons (bonus!)
async def inline_list(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if not shopping_list:
        await update.message.reply_text("🛒 List is empty!")
        return

    keyboard = []
    for item, (qty, bought) in shopping_list.items():
        status = "✅" if bought else "⬜"
        btn_text = f"{status} {item} ({qty})"
        # Data: action|item
        if bought:
            keyboard.append([InlineKeyboardButton(btn_text, callback_data=f"unbuy|{item}")])
        else:
            keyboard.append([InlineKeyboardButton(btn_text, callback_data=f"buy|{item}")])
            keyboard.append([InlineKeyboardButton(f"❌ Remove {item}", callback_data=f"remove|{item}")])

    keyboard.append([InlineKeyboardButton("🔄 Refresh", callback_data="refresh")])

    reply_markup = InlineKeyboardMarkup(keyboard)
    await update.message.reply_text("🛒 *Shopping List*", reply_markup=reply_markup, parse_mode='Markdown')


# Handle inline button presses
async def button_handler(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    await query.answer()

    data = query.data
    if "|" not in data:
        return

    action, item = data.split("|", 1)

    if action == "buy" and item in shopping_list:
        qty, _ = shopping_list[item]
        shopping_list[item] = (qty, True)
        await query.edit_message_text(text=format_list(), parse_mode='Markdown')

    elif action == "unbuy" and item in shopping_list:
        qty, _ = shopping_list[item]
        shopping_list[item] = (qty, False)
        await query.edit_message_text(text=format_list(), parse_mode='Markdown')

    elif action == "remove" and item in shopping_list:
        del shopping_list[item]
        await query.edit_message_text(text=format_list(), parse_mode='Markdown')

    elif action == "refresh":
        await query.edit_message_text(text=format_list(), parse_mode='Markdown')


# Main
def main():
    # Replace 'YOUR_TOKEN' with your bot token from @BotFather
    application = Application.builder().token("8158003892:AAHeJ3Rejp9yCAh7_8IHruW8-jxzcc22LEU").build()

    # Commands
    application.add_handler(CommandHandler("start", start))
    application.add_handler(CommandHandler("list", view_list))
    application.add_handler(CommandHandler("add", add_item))
    application.add_handler(CommandHandler("remove", remove_item))
    application.add_handler(CommandHandler("qty", change_qty))
    application.add_handler(CommandHandler("buy", buy_item))
    application.add_handler(CommandHandler("unbuy", unbuy_item))
    application.add_handler(CommandHandler("menu", inline_list))  # Bonus interactive menu
    application.add_handler(CommandHandler("help", help_cmd))

    # Inline buttons
    application.add_handler(CallbackQueryHandler(button_handler))

    # Start the bot
    print("Bot is running...")
    application.run_polling()


if __name__ == '__main__':
    main()