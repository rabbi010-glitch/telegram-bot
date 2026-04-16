import os
import uuid
import asyncio
from telegram import Update, InlineKeyboardButton, InlineKeyboardMarkup
from telegram.ext import ApplicationBuilder, MessageHandler, CallbackQueryHandler, CommandHandler, filters, ContextTypes
import yt_dlp

TOKEN = "8753152682:AAEFATyzmWe5vXWp4CVJW-NGB6okxu7xz1k"

user_links = {}
queue = asyncio.Queue()
processing = False

# ---------------- PLATFORM CHECK ----------------
def is_instagram(url):
    return "instagram.com" in url

def is_tiktok(url):
    return "tiktok.com" in url


# ---------------- START ----------------
async def start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    keyboard = [
        [InlineKeyboardButton("🚀 Start", callback_data="start")]
    ]
    await update.message.reply_text(
        "👋 Send a video link to download",
        reply_markup=InlineKeyboardMarkup(keyboard)
    )


async def start_button(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    await query.answer()
    await query.edit_message_text("📩 Now send your video link")


# ---------------- QUEUE WORKER ----------------
async def queue_worker():
    global processing

    while True:
        job = await queue.get()
        processing = True

        message, url, choice = job

        await download_and_send(message, url, choice)

        processing = False
        queue.task_done()


# ---------------- HANDLE LINK ----------------
async def handle_link(update: Update, context: ContextTypes.DEFAULT_TYPE):
    url = update.message.text

    user_links[update.message.from_user.id] = url

    if is_instagram(url) or is_tiktok(url):
        await queue.put((update.message, url, "auto"))
        await update.message.reply_text("⏳ Added to queue...")
        return

    keyboard = [
        [
            InlineKeyboardButton("360p 🎥", callback_data="360"),
            InlineKeyboardButton("720p 🎬", callback_data="720"),
        ],
        [
            InlineKeyboardButton("Audio 🎧", callback_data="audio")
        ]
    ]

    await update.message.reply_text(
        "Select quality:",
        reply_markup=InlineKeyboardMarkup(keyboard)
    )


# ---------------- BUTTON ----------------
async def button_handler(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    await query.answer()

    user_id = query.from_user.id
    choice = query.data

    if choice == "start":
        await start_button(update, context)
        return

    url = user_links.get(user_id)

    if not url:
        await query.edit_message_text("❌ Send link again")
        return

    await queue.put((query.message, url, choice))

    await query.edit_message_text("📥 Added to queue...")


# ---------------- PROGRESS BAR ----------------
def progress_hook(d, message):
    if d['status'] == 'downloading':
        percent = d.get('_percent_str', '0%').strip()
        try:
            asyncio.create_task(
                message.reply_text(f"📥 Downloading... {percent}")
            )
        except:
            pass


# ---------------- DOWNLOAD ----------------
async def download_and_send(message, url, choice):
    unique_id = str(uuid.uuid4())
    filename_template = f"{unique_id}.%(ext)s"

    try:
        if is_instagram(url) or is_tiktok(url):
            format_option = "best"
        else:
            if choice == "360":
                format_option = "worstvideo+bestaudio/best"
            elif choice == "720":
                format_option = "best"
            elif choice == "audio":
                format_option = "bestaudio"
            else:
                format_option = "best"

        ydl_opts = {
            'outtmpl': filename_template,
            'format': format_option,
            'noplaylist': True,
            'ignoreerrors': True,
            'no_warnings': True,
            'progress_hooks': [lambda d: progress_hook(d, message)]
        }

        with yt_dlp.YoutubeDL(ydl_opts) as ydl:
            info = ydl.extract_info(url, download=True)
            filename = ydl.prepare_filename(info)

        # size check (safe upload)
        size_mb = os.path.getsize(filename) / (1024 * 1024)

        if size_mb > 45:
            await message.reply_text("⚠️ File too large to send via Telegram")
        else:
            if choice == "audio":
                await message.reply_audio(audio=open(filename, 'rb'))
            else:
                await message.reply_video(video=open(filename, 'rb'))

        os.remove(filename)

    except Exception as e:
        await message.reply_text(f"❌ Error: {str(e)}")


# ---------------- RUN BOT ----------------
app = ApplicationBuilder().token(TOKEN).build()

app.add_handler(CommandHandler("start", start))
app.add_handler(CallbackQueryHandler(button_handler))
app.add_handler(MessageHandler(filters.TEXT & ~filters.COMMAND, handle_link))

# start queue worker
asyncio.get_event_loop().create_task(queue_worker())

app.run_polling()