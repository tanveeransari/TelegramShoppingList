import logging
import os
import sqlite3
from pathlib import Path
from telegram import Update, InlineKeyboardButton, InlineKeyboardMarkup
from telegram.ext import (
    Application,
    CommandHandler,
    CallbackQueryHandler,
    ContextTypes,
)

# ----------------------------------------------------------------------
# Logging
# ----------------------------------------------------------------------
logging.basicConfig(
    format="%(asctime)s - %(name)s - %(levelname)s - %(message)s", level=logging.INFO
)
logger = logging.getLogger(__name__)

# ----------------------------------------------------------------------
# SQLite persistence
# ----------------------------------------------------------------------
DB_FILE = Path(os.environ.get("SHOPPING_DB_PATH", Path(__file__).resolve().with_name("shopping.db")))
conn = sqlite3.connect(DB_FILE, check_same_thread=False)
cursor = conn.cursor()

def init_db() -> None:
    cursor.execute(
        """
        CREATE TABLE IF NOT EXISTS items (
            item TEXT PRIMARY KEY,
            quantity INTEGER NOT NULL,
            bought INTEGER NOT NULL   -- 1 = bought, 0 = pending
        )
        """
    )
    conn.commit()

def load_list() -> dict:
    """Return {item: (quantity, bought_bool)} from DB."""
    cursor.execute("SELECT item, quantity, bought FROM items")
    return {row[0]: (row[1], bool(row[2])) for row in cursor.fetchall()}

def save_db() -> None:
    """Write current shopping_list back to DB (called after every mutation)."""
    cursor.execute("DELETE FROM items")  # simple replace-all
    for item, (qty, bought) in shopping_list.items():
        cursor.execute(
            "INSERT INTO items (item, quantity, bought) VALUES (?, ?, ?)",
            (item, qty, int(bought)),
        )
    conn.commit()

# Global in-memory cache (still used for speed)
shopping_list: dict = {}

# ----------------------------------------------------------------------
# Helper: pretty-print the list
# ----------------------------------------------------------------------
def format_list() -> str:
    if not shopping_list:
        return "Shopping List is empty!"
    lines = ["*Shopping List*\n"]
    for item, (qty, bought) in shopping_list.items():
        status = "Bought" if bought else "Pending"
        item_text = f"~~{item}~~" if bought else item
        lines.append(f"{status} {item_text} — `{qty}`")
    return "\n".join(lines)
# ----------------------------------------------------------------------
# Bot commands
# ----------------------------------------------------------------------
async def start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    text = (
        "<b>Shared Shopping List Bot</b>\n\n"
        "<b>Commands:</b>\n"
        "/list – view list\n"
        "/add &lt;item&gt; [qty] – add (default qty 1)\n"
        "/remove &lt;item&gt; – delete\n"
        "/qty &lt;item&gt; &lt;new_qty&gt; – change quantity\n"
        "/buy &lt;item&gt; – mark bought\n"
        "/unbuy &lt;item&gt; – unmark\n"
        "/menu – interactive list\n"
        "/clear — remove all bought items\n" 
        "/help – show this"
    )
    await update.message.reply_text(text, parse_mode="HTML")

async def help_cmd(update: Update, context: ContextTypes.DEFAULT_TYPE):
    await start(update, context)  # now safe

async def view_list(update: Update, context: ContextTypes.DEFAULT_TYPE):
    await update.message.reply_text(format_list(), parse_mode="Markdown")

# --------------------- ADD ---------------------
async def add_item(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if not context.args:
        await update.message.reply_text("Usage: `/add <item> [quantity]`", parse_mode="Markdown")
        return

    item = context.args[0].strip().lower()
    qty = 1
    if len(context.args) > 1:
        try:
            qty = int(context.args[1])
            if qty <= 0:
                raise ValueError
        except ValueError:
            await update.message.reply_text("Quantity must be a positive integer.")
            return

    old = shopping_list.get(item, (0, False))
    shopping_list[item] = (old[0] + qty, old[1])
    save_db()
    await update.message.reply_text(
        f"Added `{qty}` × `{item}` → total `{old[0] + qty}`", parse_mode="Markdown"
    )

# --------------------- REMOVE ---------------------
async def remove_item(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if not context.args:
        await update.message.reply_text("Usage: `/remove <item>`", parse_mode="Markdown")
        return

    item = context.args[0].strip().lower()
    if item in shopping_list:
        del shopping_list[item]
        save_db()
        await update.message.reply_text(f"Removed `{item}`", parse_mode="Markdown")
    else:
        await update.message.reply_text(f"`{item}` not found.", parse_mode="Markdown")

# --------------------- CHANGE QTY ---------------------
async def change_qty(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if len(context.args) < 2:
        await update.message.reply_text("Usage: `/qty <item> <new_qty>`", parse_mode="Markdown")
        return

    item = context.args[0].strip().lower()
    try:
        new_qty = int(context.args[1])
        if new_qty <= 0:
            raise ValueError
    except ValueError:
        await update.message.reply_text("New quantity must be a positive integer.")
        return

    if item in shopping_list:
        _, bought = shopping_list[item]
        shopping_list[item] = (new_qty, bought)
        save_db()
        await update.message.reply_text(f"`{item}` → `{new_qty}`", parse_mode="Markdown")
    else:
        await update.message.reply_text(f"`{item}` not in list.", parse_mode="Markdown")

# --------------------- BUY / UNBUY ---------------------
async def buy_item(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if not context.args:
        await update.message.reply_text("Usage: `/buy <item>`", parse_mode="Markdown")
        return

    item = context.args[0].strip().lower()
    if item in shopping_list:
        qty, _ = shopping_list[item]
        shopping_list[item] = (qty, True)
        save_db()
        await update.message.reply_text(f"*Bought:* ~~{item}~~ × `{qty}`", parse_mode="Markdown")
    else:
        await update.message.reply_text(f"`{item}` not found.", parse_mode="Markdown")

async def unbuy_item(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if not context.args:
        await update.message.reply_text("Usage: `/unbuy <item>`", parse_mode="Markdown")
        return

    item = context.args[0].strip().lower()
    if item in shopping_list:
        qty, _ = shopping_list[item]
        shopping_list[item] = (qty, False)
        save_db()
        await update.message.reply_text(f"*Back to list:* {item} × `{qty}`", parse_mode="Markdown")
    else:
        await update.message.reply_text(f"`{item}` not found.", parse_mode="Markdown")
# --------------------------------------------------------------
# CLEAR BOUGHT ITEMS
# --------------------------------------------------------------
async def clear_bought(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Remove all items that are marked as bought."""
    bought_items = [item for item, (_, bought) in shopping_list.items() if bought]
    
    if not bought_items:
        await update.message.reply_text(
            "No bought items to clear.", parse_mode="Markdown"
        )
        return

    # Remove them from the dict
    for item in bought_items:
        del shopping_list[item]

    save_db()   # persist

    # Nice summary
    names = ", ".join(f"`{i}`" for i in bought_items)
    await update.message.reply_text(
        f"Cleared {len(bought_items)} bought item(s): {names}",
        parse_mode="Markdown"
    )
# --------------------- INTERACTIVE MENU ---------------------
async def inline_list(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if not shopping_list:
        await update.message.reply_text("List is empty!")
        return

    keyboard = []
    for item, (qty, bought) in shopping_list.items():
        status = "Bought" if bought else "Pending"
        btn = InlineKeyboardButton(f"{status} {item} ({qty})", callback_data=f"toggle|{item}")
        keyboard.append([btn])
        if not bought:
            keyboard.append([InlineKeyboardButton(f"Remove {item}", callback_data=f"remove|{item}")])

    keyboard.append([InlineKeyboardButton("Refresh", callback_data="refresh")])
    reply_markup = InlineKeyboardMarkup(keyboard)
    await update.message.reply_text("*Shopping List*", reply_markup=reply_markup, parse_mode="Markdown")

async def button_handler(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    await query.answer()
    data = query.data

    if data == "refresh":
        await query.edit_message_text(text=format_list(), parse_mode="Markdown")
        return

    action, item = data.split("|", 1)

    if action == "toggle" and item in shopping_list:
        qty, bought = shopping_list[item]
        shopping_list[item] = (qty, not bought)
        save_db()
    elif action == "remove" and item in shopping_list:
        del shopping_list[item]
        save_db()

    await query.edit_message_text(text=format_list(), parse_mode="Markdown")

# ----------------------------------------------------------------------
# Main entry point
# ----------------------------------------------------------------------
def main() -> None:
    # ---- 1. Init DB & load data ----
    init_db()
    global shopping_list
    shopping_list = load_list()
    logger.info(f"Loaded {len(shopping_list)} items from DB.")

    # ---- 2. Build bot ----
    TOKEN = os.environ.get("TELEGRAM_BOT_TOKEN")
    if not TOKEN:
        raise RuntimeError("Missing TELEGRAM_BOT_TOKEN environment variable.")
    app = Application.builder().token(TOKEN).build()

    # ---- 3. Register handlers ----
    app.add_handler(CommandHandler("start", start))
    app.add_handler(CommandHandler("help", help_cmd))
    app.add_handler(CommandHandler("list", view_list))
    app.add_handler(CommandHandler("add", add_item))
    app.add_handler(CommandHandler("remove", remove_item))
    app.add_handler(CommandHandler("qty", change_qty))
    app.add_handler(CommandHandler("buy", buy_item))
    app.add_handler(CommandHandler("unbuy", unbuy_item))
    app.add_handler(CommandHandler("menu", inline_list))
    app.add_handler(CommandHandler("clear", clear_bought))
    app.add_handler(CallbackQueryHandler(button_handler))

    # ---- 4. Run ----
    logger.info("Bot is starting...")
    app.run_polling()

if __name__ == "__main__":
    main()