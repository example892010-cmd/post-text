import logging
import os
import threading
from http.server import BaseHTTPRequestHandler, HTTPServer

from telegram import Update, InlineKeyboardButton, InlineKeyboardMarkup
from telegram.constants import ParseMode
from telegram.ext import (
    Application, CommandHandler, MessageHandler, CallbackQueryHandler,
    ContextTypes, filters
)

from bot.database import init_db, save_template, list_templates, get_template, set_channel, get_channel

logging.basicConfig(
    format="%(asctime)s - %(name)s - %(levelname)s - %(message)s",
    level=logging.INFO,
)
log = logging.getLogger("aniflix-post-maker")

BOT_TOKEN = os.getenv("BOT_TOKEN", "").strip()
OWNER_ID = int(os.getenv("OWNER_ID", "0") or "0")
DEFAULT_CHANNEL = os.getenv("CHANNEL_ID", "").strip()
PORT = int(os.getenv("PORT", "10000"))

FIELDS = ("title", "season", "episode", "genre", "audio", "quality")
LABELS = {
    "title": ("title", "anime", "name"),
    "season": ("season", "complete"),
    "episode": ("episode", "episodes", "ep"),
    "genre": ("genre",),
    "audio": ("audio", "language", "lang"),
    "quality": ("quality", "resolution"),
}

def is_owner(update: Update) -> bool:
    return bool(update.effective_user and OWNER_ID and update.effective_user.id == OWNER_ID)

def owner_only(func):
    async def wrapped(update: Update, context: ContextTypes.DEFAULT_TYPE):
        if not is_owner(update):
            if update.effective_message:
                await update.effective_message.reply_text("Sorry, this bot is restricted to its owner.")
            return
        return await func(update, context)
    wrapped.__name__ = func.__name__
    return wrapped

def parse_details(raw: str) -> dict:
    found = {}
    for line in (raw or "").splitlines():
        if ":" not in line and "：" not in line:
            continue
        key, value = line.replace("：", ":", 1).split(":", 1)
        key = key.strip().lower()
        value = value.strip()
        for field, aliases in LABELS.items():
            if key in aliases and value:
                found[field] = value
                break
    return found

def render_template(template_html: str, details: dict) -> str:
    import html
    result = template_html
    for field in FIELDS:
        result = result.replace("{" + field + "}", html.escape(details[field]))
    return result

async def start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if not is_owner(update):
        await update.effective_message.reply_text("This is a private Post Maker bot.")
        return
    await update.effective_message.reply_text(
        "Welcome to ANIFLIX Post Maker!\n\n"
        "1. /newtemplate - save a formatted template\n"
        "2. /templates - view saved templates\n"
        "3. /usetemplate NAME - choose a template\n"
        "4. Send a photo with Title, Season, Episode, Genre, Audio and Quality in its caption.\n"
        "5. Preview and publish the generated post.\n\n"
        "Admin commands: /setchannel @yourchannel, /cancel"
    )

@owner_only
async def newtemplate(update: Update, context: ContextTypes.DEFAULT_TYPE):
    name = " ".join(context.args).strip()
    if not name:
        await update.effective_message.reply_text(
            "Usage: /newtemplate TemplateName\nThen send the complete formatted template as your next message. "
            "Telegram links and formatting will be saved."
        )
        context.user_data["awaiting_template_name"] = True
        return
    context.user_data["awaiting_template_name"] = name
    await update.effective_message.reply_text(
        f"Now send the complete template for **{name}** as a message. "
        "Keep your embedded links in that message; they will be preserved.",
        parse_mode=ParseMode.MARKDOWN
    )

@owner_only
async def templates_cmd(update: Update, context: ContextTypes.DEFAULT_TYPE):
    items = list_templates()
    if not items:
        await update.effective_message.reply_text("No templates saved yet. Use /newtemplate TemplateName.")
        return
    lines = ["Saved templates:"]
    lines.extend(f"• {name}" for name in items)
    lines.append("\nChoose one with /usetemplate TemplateName")
    await update.effective_message.reply_text("\n".join(lines))

@owner_only
async def usetemplate(update: Update, context: ContextTypes.DEFAULT_TYPE):
    name = " ".join(context.args).strip()
    if not name:
        await update.effective_message.reply_text("Usage: /usetemplate TemplateName")
        return
    if not get_template(name):
        await update.effective_message.reply_text("Template not found. Use /templates to see saved names.")
        return
    context.user_data["active_template"] = name
    await update.effective_message.reply_text(f"Active template set to: {name}")

@owner_only
async def setchannel_cmd(update: Update, context: ContextTypes.DEFAULT_TYPE):
    channel = " ".join(context.args).strip()
    if not channel:
        current = get_channel() or DEFAULT_CHANNEL or "not set"
        await update.effective_message.reply_text(f"Current channel: {current}\nUsage: /setchannel @channelusername")
        return
    set_channel(channel)
    await update.effective_message.reply_text(
        f"Publishing channel saved as {channel}. Make sure the bot is an administrator there."
    )

@owner_only
async def cancel_cmd(update: Update, context: ContextTypes.DEFAULT_TYPE):
    context.user_data.pop("awaiting_template_name", None)
    context.user_data.pop("pending_post", None)
    await update.effective_message.reply_text("Current operation cancelled.")

@owner_only
async def handle_text(update: Update, context: ContextTypes.DEFAULT_TYPE):
    message = update.effective_message
    if context.user_data.get("awaiting_template_name"):
        name = context.user_data.pop("awaiting_template_name")
        if name is True:
            await message.reply_text("Please set a template name first using /newtemplate TemplateName.")
            return
        template_html = message.text_html or ""
        if not template_html.strip():
            await message.reply_text("The template is empty. Send it again.")
            context.user_data["awaiting_template_name"] = name
            return
        save_template(str(name), template_html)
        context.user_data["active_template"] = str(name)
        await message.reply_text(
            f"Template '{name}' saved and selected.\n"
            "Embedded hyperlinks, link destinations, formatting, emojis and line breaks are stored. "
            "Only the six placeholders will be replaced."
        )
        return
    await message.reply_text(
        "Send the anime details as a photo caption, or use /newtemplate to save a template."
    )

@owner_only
async def handle_photo(update: Update, context: ContextTypes.DEFAULT_TYPE):
    message = update.effective_message
    name = context.user_data.get("active_template")
    if not name:
        await message.reply_text("Choose a saved template first with /templates and /usetemplate TemplateName.")
        return
    template = get_template(name)
    if not template:
        await message.reply_text("Your selected template no longer exists. Choose another with /templates.")
        return
    raw_caption = message.caption or ""
    details = parse_details(raw_caption)
    missing = [field for field in FIELDS if not details.get(field)]
    if missing:
        await message.reply_text(
            "I couldn't find these details in the photo caption: " + ", ".join(missing) +
            "\n\nUse this format:\nTitle: ...\nSeason: ...\nEpisode: ...\nGenre: ...\nAudio: ...\nQuality: ..."
        )
        return
    final_caption = render_template(template, details)
    if len(final_caption) > 1024:
        await message.reply_text(
            "The generated caption is over Telegram's 1024-character photo-caption limit. "
            "Please shorten the template and try again."
        )
        return
    photo_id = message.photo[-1].file_id
    context.user_data["pending_post"] = {
        "photo_id": photo_id,
        "caption_html": final_caption,
        "template_name": name,
    }
    keyboard = InlineKeyboardMarkup([[
        InlineKeyboardButton("Publish to channel", callback_data="publish_post"),
        InlineKeyboardButton("Cancel", callback_data="cancel_post"),
    ]])
    await message.reply_photo(
        photo=photo_id,
        caption=final_caption,
        parse_mode=ParseMode.HTML,
        reply_markup=keyboard,
    )

async def button_handler(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    await query.answer()
    if not is_owner(update):
        await query.edit_message_caption(caption="You are not authorized to use this bot.")
        return
    pending = context.user_data.get("pending_post")
    if query.data == "cancel_post":
        context.user_data.pop("pending_post", None)
        await query.edit_message_caption(caption="Post cancelled.")
        return
    if query.data == "publish_post":
        if not pending:
            await query.edit_message_caption(caption="This preview has expired. Please create it again.")
            return
        channel = get_channel() or DEFAULT_CHANNEL
        if not channel:
            await query.message.reply_text("No channel configured. Set one using /setchannel @channelusername.")
            return
        try:
            await context.bot.send_photo(
                chat_id=channel,
                photo=pending["photo_id"],
                caption=pending["caption_html"],
                parse_mode=ParseMode.HTML,
            )
            context.user_data.pop("pending_post", None)
            await query.edit_message_caption(caption="Published successfully to your channel.")
        except Exception as exc:
            log.exception("Publishing failed")
            await query.message.reply_text(
                "Publishing failed. Check that the bot is an administrator in the channel "
                "with permission to post messages.\n\nError: " + str(exc)[:500]
            )

class HealthHandler(BaseHTTPRequestHandler):
    def do_GET(self):
        body = b"ANIFLIX Post Maker is running"
        self.send_response(200)
        self.send_header("Content-Type", "text/plain; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)
    def log_message(self, format, *args):
        return

def run_health_server():
    server = HTTPServer(("0.0.0.0", PORT), HealthHandler)
    server.serve_forever()

def main():
    if not BOT_TOKEN:
        raise RuntimeError("BOT_TOKEN is missing.")
    if not OWNER_ID:
        raise RuntimeError("OWNER_ID is missing. Set it to your Telegram numeric user ID.")
    init_db()
    if DEFAULT_CHANNEL and not get_channel():
        set_channel(DEFAULT_CHANNEL)

    threading.Thread(target=run_health_server, daemon=True).start()

    application = Application.builder().token(BOT_TOKEN).build()
    application.add_handler(CommandHandler("start", start))
    application.add_handler(CommandHandler("newtemplate", newtemplate))
    application.add_handler(CommandHandler("templates", templates_cmd))
    application.add_handler(CommandHandler("usetemplate", usetemplate))
    application.add_handler(CommandHandler("setchannel", setchannel_cmd))
    application.add_handler(CommandHandler("cancel", cancel_cmd))
    application.add_handler(CallbackQueryHandler(button_handler))
    application.add_handler(MessageHandler(filters.PHOTO, handle_photo))
    application.add_handler(MessageHandler(filters.TEXT & ~filters.COMMAND, handle_text))
    log.info("Starting ANIFLIX Post Maker (SQLite)")
    application.run_polling(drop_pending_updates=False)

if __name__ == "__main__":
    main()
