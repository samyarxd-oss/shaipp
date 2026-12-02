import json
import random
import time
import html
import os

from dotenv import load_dotenv
from telegram import Update, InlineKeyboardButton, InlineKeyboardMarkup
from telegram.constants import ParseMode
from telegram.ext import (
    Application,
    CommandHandler,
    MessageHandler,
    ChatMemberHandler,
    CallbackQueryHandler,
    MessageReactionHandler,
    ContextTypes,
    filters,
)
import sqlite3


load_dotenv()

BOT_TOKEN = os.getenv("BOT_TOKEN", "YOUR_BOT_TOKEN_HERE")
BOT_USERNAME = "shiper_robot"
CHANNEL_USERNAME = "Magic_playlist"
MAIN_CHAT_LINK = "https://t.me/emamfam"
BUTTON_TEXT = "خواستی بیا گپ اصلی ما خوش میگذره🗣"
ADD_TO_GROUP_TEXT = "افزودن ربات به گروه خودت(منو به گروهت اضافه کن)✅️"
JOIN_BUTTON_TEXT = "📢 عضویت در کانال"
JOINED_BUTTON_TEXT = "✅ عضو شدم"
JOIN_PROMPT_TTL = 120
JOIN_RECHECK_SECONDS = 300
MIN_MEMBERS = 2
COOLDOWN_SECONDS = 60
MESSAGES_FILE = "messages.json"
DB_FILE = "data.db"

TRIGGER_WORDS = {"شیپ", "/شیپ", "/ship", "/shaip"}

START_TEXT = (
    "درود ! من رباتیم‌ که همه رو شیپ میکنم ✌🏻\n"
    "فقط کافیه منو به گروهت اضافه کنی و از دستور /shaip ، /شیپ ، شیپ استفاده کنی .\n"
    "چنل دیلی سازنده : @magic_playlist\n"
    "گپ رسمی مون : @emamfam ."
)

NOT_ENOUGH_TEXT = "😿 آدم کافی ندارید ! لطفا بقیه رو تگ کنید که یه نقطه یا پیام بدن یا حداقل ۳ عضو جور کنید 🙏"

PRIVACY_TEXT = (
    "خیلی معذرت میخوام ولی باید ادمین شم تا بتونم شیپ کنم:)🙏 "
    "لطفا منو ادمین(مدیر) کنید تا بتونم شیپ تون کنم و حسابی لذت ببرید🗣"
)

JOIN_TEXT = "⚠️ برای استفاده از شیپ، اول عضو کانال ما شو 👇"

PRIVATE_TEXT = "🙂 شیپ فقط تو گروه کار می‌کنه! منو به گروهت اضافه کن و اونجا بزن شیپ."

WELCOME_TEXT = (
    "درود {name} 👋\n"
    "به گپمون خوش اومدی 🗣\n"
    "من ربات شیپرم‌ ، شیپ تون میکنم🙏"
)


def init_db():
    conn = sqlite3.connect(DB_FILE)
    c = conn.cursor()
    c.execute("CREATE TABLE IF NOT EXISTS chat_members (chat_id INTEGER, uid INTEGER, first_name TEXT, last_name TEXT, username TEXT, last_seen INTEGER, sources TEXT, PRIMARY KEY (chat_id, uid))")
    c.execute("CREATE TABLE IF NOT EXISTS channel_members (uid INTEGER PRIMARY KEY, first_name TEXT, last_name TEXT, username TEXT, joined_at INTEGER)")
    c.execute("CREATE TABLE IF NOT EXISTS cooldowns (uid INTEGER PRIMARY KEY, last_ship INTEGER)")
    conn.commit()
    conn.close()


def save_member(chat_id, uid, first_name=None, last_name=None, username=None, source="message"):
    if not chat_id or not uid:
        return
    now = int(time.time())
    conn = sqlite3.connect(DB_FILE)
    c = conn.cursor()
    c.execute("SELECT sources FROM chat_members WHERE chat_id = ? AND uid = ?", (chat_id, uid))
    row = c.fetchone()
    if row:
        old_sources = set((row[0] or "").split(","))
        old_sources.add(source)
        new_sources = ",".join(s for s in old_sources if s)
        c.execute("UPDATE chat_members SET first_name = COALESCE(?, first_name), last_name = COALESCE(?, last_name), username = COALESCE(?, username), last_seen = ?, sources = ? WHERE chat_id = ? AND uid = ?", (first_name, last_name, username, now, new_sources, chat_id, uid))
    else:
        c.execute("INSERT INTO chat_members (chat_id, uid, first_name, last_name, username, last_seen, sources) VALUES (?, ?, ?, ?, ?, ?, ?)", (chat_id, uid, first_name, last_name, username, now, source))
    conn.commit()
    conn.close()


def get_all_members(chat_id):
    conn = sqlite3.connect(DB_FILE)
    c = conn.cursor()
    c.execute("SELECT uid, first_name, last_name, username FROM chat_members WHERE chat_id = ?", (chat_id,))
    rows = c.fetchall()
    conn.close()
    return rows


def clear_members(chat_id):
    conn = sqlite3.connect(DB_FILE)
    c = conn.cursor()
    c.execute("DELETE FROM chat_members WHERE chat_id = ?", (chat_id,))
    conn.commit()
    conn.close()


def find_uid_by_username(chat_id, username):
    if not username:
        return None
    uname = username.lstrip("@").lower()
    conn = sqlite3.connect(DB_FILE)
    c = conn.cursor()
    c.execute("SELECT uid FROM chat_members WHERE chat_id = ? AND LOWER(username) = ?", (chat_id, uname))
    row = c.fetchone()
    conn.close()
    return row[0] if row else None


def add_channel_member(uid, first_name=None, last_name=None, username=None):
    if not uid:
        return
    now = int(time.time())
    conn = sqlite3.connect(DB_FILE)
    c = conn.cursor()
    c.execute("INSERT INTO channel_members (uid, first_name, last_name, username, joined_at) VALUES (?, ?, ?, ?, ?) ON CONFLICT(uid) DO UPDATE SET first_name = COALESCE(excluded.first_name, channel_members.first_name), last_name = COALESCE(excluded.last_name, channel_members.last_name), username = COALESCE(excluded.username, channel_members.username)", (uid, first_name, last_name, username, now))
    conn.commit()
    conn.close()


def get_last_ship(uid):
    conn = sqlite3.connect(DB_FILE)
    c = conn.cursor()
    c.execute("SELECT last_ship FROM cooldowns WHERE uid = ?", (uid,))
    row = c.fetchone()
    conn.close()
    return row[0] if row else 0


def set_last_ship(uid):
    now = int(time.time())
    conn = sqlite3.connect(DB_FILE)
    c = conn.cursor()
    c.execute("INSERT INTO cooldowns (uid, last_ship) VALUES (?, ?) ON CONFLICT(uid) DO UPDATE SET last_ship = excluded.last_ship", (uid, now))
    conn.commit()
    conn.close()


def remember(chat, u, source):
    if not chat or chat.type == "private" or not u or u.is_bot:
        return
    save_member(chat.id, u.id, u.first_name, u.last_name, u.username, source)


def load_messages():
    with open(MESSAGES_FILE, "r", encoding="utf-8") as f:
        return json.load(f)


MESSAGES = load_messages()
TWO_PERSON_MESSAGES = [m for m in MESSAGES if not any("{u3}" in p["text"] for p in m["parts"])]


def display_name(row):
    uid, first_name, last_name, username = row
    if first_name:
        name = first_name
        if last_name:
            name += " " + last_name
        return name
    if username:
        return "@" + username
    return f"کاربر {uid}"


def user_link(uid, name):
    safe_name = html.escape(name)
    return f'<a href="tg://user?id={uid}">{safe_name}</a>'


def wrap_style(text, style):
    if style == "bold":
        return f"<b>{text}</b>"
    if style == "italic":
        return f"<i>{text}</i>"
    if style == "code":
        return f"<code>{text}</code>"
    if style == "quote":
        return f"<blockquote>{text}</blockquote>"
    return text


def template_needs_three(template):
    return any("{u3}" in p["text"] for p in template["parts"])


def build_message_text(template, users):
    parts = []
    for part in template["parts"]:
        raw = part["text"]
        for i, user in enumerate(users, start=1):
            placeholder = "{u" + str(i) + "}"
            if placeholder in raw:
                link = user_link(user[0], display_name(user))
                raw = raw.replace(placeholder, link)
        parts.append(wrap_style(raw, part.get("style", "plain")))
    return "\n".join(parts)


def make_keyboard():
    button = InlineKeyboardButton(text=BUTTON_TEXT, url=MAIN_CHAT_LINK)
    add_url = f"https://t.me/{BOT_USERNAME}?startgroup=true&admin=invite_users"
    add_button = InlineKeyboardButton(text=ADD_TO_GROUP_TEXT, url=add_url)
    return InlineKeyboardMarkup([[button], [add_button]])


def make_start_keyboard():
    add_url = f"https://t.me/{BOT_USERNAME}?startgroup=true&admin=invite_users"
    button = InlineKeyboardButton(text=ADD_TO_GROUP_TEXT, url=add_url)
    return InlineKeyboardMarkup([[button]])


def make_welcome_keyboard():
    add_url = f"https://t.me/{BOT_USERNAME}?startgroup=true&admin=invite_users"
    button = InlineKeyboardButton(text=ADD_TO_GROUP_TEXT, url=add_url)
    return InlineKeyboardMarkup([[button]])


def make_join_keyboard(uid):
    return InlineKeyboardMarkup([
        [InlineKeyboardButton(text=JOIN_BUTTON_TEXT, url=f"https://t.me/{CHANNEL_USERNAME}")],
        [InlineKeyboardButton(text=JOINED_BUTTON_TEXT, callback_data=f"joined:{uid}")],
    ])


async def check_channel_membership(context: ContextTypes.DEFAULT_TYPE, uid: int) -> bool:
    try:
        member = await context.bot.get_chat_member(chat_id="@" + CHANNEL_USERNAME, user_id=uid)
        return member.status in ("member", "administrator", "creator")
    except Exception:
        return False


async def privacy_blocks_reading(update: Update, context: ContextTypes.DEFAULT_TYPE) -> bool:
    # True only if: it's a group, privacy mode is ON, and the bot is not an admin there
    chat = update.effective_chat
    if not chat or chat.type not in ("group", "supergroup"):
        return False
    try:
        if context.bot.can_read_all_group_messages:
            return False
    except Exception:
        return False
    try:
        me = await context.bot.get_chat_member(chat.id, context.bot.id)
        if me.status == "administrator":
            return False
    except Exception:
        pass
    return True


# ---------- forced-join prompt (glass buttons, auto-removed) ----------

def prompts(context):
    return context.bot_data.setdefault("join_prompts", {})


def last_prompted(context):
    return context.bot_data.setdefault("join_prompt_times", {})


async def delete_join_prompt(context, chat_id, uid):
    mid = prompts(context).pop((chat_id, uid), None)
    if mid:
        try:
            await context.bot.delete_message(chat_id=chat_id, message_id=mid)
        except Exception:
            pass


async def auto_delete_prompt(context: ContextTypes.DEFAULT_TYPE):
    data = context.job.data
    key = (data["chat_id"], data["uid"])
    store = prompts(context)
    if store.get(key) == data["message_id"]:
        store.pop(key, None)
        try:
            await context.bot.delete_message(chat_id=data["chat_id"], message_id=data["message_id"])
        except Exception:
            pass


async def send_join_prompt(msg, context, uid):
    chat_id = msg.chat_id
    await delete_join_prompt(context, chat_id, uid)
    sent = await msg.reply_text(
        JOIN_TEXT,
        reply_markup=make_join_keyboard(uid),
        disable_web_page_preview=True,
    )
    prompts(context)[(chat_id, uid)] = sent.message_id
    last_prompted(context)[(chat_id, uid)] = time.time()
    if context.job_queue:
        context.job_queue.run_once(
            auto_delete_prompt,
            JOIN_PROMPT_TTL,
            data={"chat_id": chat_id, "uid": uid, "message_id": sent.message_id},
        )


async def on_joined(update: Update, context: ContextTypes.DEFAULT_TYPE):
    q = update.callback_query
    if not q or not q.data:
        return
    try:
        owner = int(q.data.split(":", 1)[1])
    except Exception:
        await q.answer()
        return
    if q.from_user.id != owner:
        await q.answer("این دکمه برای تو نیست 🙂")
        return
    if await check_channel_membership(context, owner):
        u = q.from_user
        add_channel_member(u.id, u.first_name, u.last_name, u.username)
        await q.answer("✅ تایید شد! حالا دوباره شیپ رو بزن")
        if q.message:
            prompts(context).pop((q.message.chat.id, owner), None)
            try:
                await q.message.delete()
            except Exception:
                pass
    else:
        await q.answer("❌ هنوز عضو کانال نشدی!", show_alert=True)


# ---------- tracking ----------

def extract_entities_users(chat, msg):
    if not msg.entities:
        return
    for ent in msg.entities:
        if ent.type == "text_mention" and ent.user:
            remember(chat, ent.user, "text_mention")
        elif ent.type == "mention":
            text = msg.text or ""
            mention_text = text[ent.offset: ent.offset + ent.length]
            uid = find_uid_by_username(chat.id, mention_text)
            if uid:
                save_member(chat.id, uid, source="mention")


async def maybe_prompt_join(msg, context, chat, user):
    """Check channel membership on ordinary group messages and nudge if not joined."""
    if not chat or chat.type == "private" or not user or user.is_bot:
        return
    key = (chat.id, user.id)
    last = last_prompted(context).get(key, 0)
    if time.time() - last < JOIN_RECHECK_SECONDS:
        return
    if await check_channel_membership(context, user.id):
        add_channel_member(user.id, user.first_name, user.last_name, user.username)
        return
    await send_join_prompt(msg, context, user.id)


async def track_message(update: Update, context: ContextTypes.DEFAULT_TYPE):
    msg = update.effective_message
    chat = update.effective_chat
    if not msg or not chat or chat.type == "private":
        return
    remember(chat, msg.from_user, "message")
    if msg.new_chat_members:
        for u in msg.new_chat_members:
            if u.is_bot:
                continue
            remember(chat, u, "new_member")
            name = html.escape(u.first_name or (u.username and "@" + u.username) or "دوست")
            await context.bot.send_message(
                chat_id=chat.id,
                text=WELCOME_TEXT.format(name=name),
                reply_markup=make_welcome_keyboard(),
            )
    if msg.reply_to_message:
        remember(chat, msg.reply_to_message.from_user, "reply")
    origin = getattr(msg, "forward_origin", None)
    if origin is not None:
        remember(chat, getattr(origin, "sender_user", None), "forward")
    extract_entities_users(chat, msg)
    await maybe_prompt_join(msg, context, chat, msg.from_user)


async def handle_start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    msg = update.effective_message
    if not msg:
        return
    await msg.reply_text(
        START_TEXT,
        reply_markup=make_start_keyboard(),
        disable_web_page_preview=True,
    )


async def handle_ship(update: Update, context: ContextTypes.DEFAULT_TYPE):
    msg = update.effective_message
    if not msg or not msg.text:
        return
    text = msg.text.strip()
    if text.startswith("/"):
        text = text.split("@")[0]
    if text not in TRIGGER_WORDS:
        return
    user = update.effective_user
    chat = update.effective_chat
    if not user or user.is_bot or not chat:
        return
    if chat.type == "private":
        await msg.reply_text(PRIVATE_TEXT, reply_markup=make_start_keyboard())
        return
    remember(chat, user, "message")
    if not await check_channel_membership(context, user.id):
        await send_join_prompt(msg, context, user.id)
        return
    await delete_join_prompt(context, chat.id, user.id)
    add_channel_member(user.id, user.first_name, user.last_name, user.username)
    now = int(time.time())
    last = get_last_ship(user.id)
    if now - last < COOLDOWN_SECONDS:
        remain = COOLDOWN_SECONDS - (now - last)
        await msg.reply_text(f"⏳ صبر کن! {remain} ثانیه دیگه دوباره امتحان کن.")
        return
    pool = get_all_members(chat.id)
    if len(pool) < MIN_MEMBERS:
        if await privacy_blocks_reading(update, context):
            await msg.reply_text(PRIVACY_TEXT)
        else:
            await msg.reply_text(NOT_ENOUGH_TEXT)
        return
    template = random.choice(MESSAGES)
    needed = 3 if template_needs_three(template) else 2
    if len(pool) < needed:
        template = random.choice(TWO_PERSON_MESSAGES)
        needed = 2
    chosen = random.sample(pool, needed)
    result_text = build_message_text(template, chosen)
    await msg.reply_text(result_text, parse_mode=ParseMode.HTML, reply_markup=make_keyboard(), disable_web_page_preview=True)
    set_last_ship(user.id)
    clear_members(chat.id)


async def on_chat_member(update: Update, context: ContextTypes.DEFAULT_TYPE):
    cm = update.chat_member
    if not cm:
        return
    remember(cm.chat, cm.new_chat_member.user, "chat_member")


async def on_callback(update: Update, context: ContextTypes.DEFAULT_TYPE):
    q = update.callback_query
    if not q or not q.from_user:
        return
    chat = q.message.chat if q.message else None
    remember(chat, q.from_user, "callback")


async def on_reaction(update: Update, context: ContextTypes.DEFAULT_TYPE):
    mr = update.message_reaction
    if not mr:
        return
    remember(mr.chat, mr.user, "reaction")


async def post_init(app: Application):
    init_db()


def main():
    init_db()
    app = Application.builder().token(BOT_TOKEN).post_init(post_init).build()
    app.add_handler(ChatMemberHandler(on_chat_member, ChatMemberHandler.CHAT_MEMBER))
    app.add_handler(CallbackQueryHandler(on_joined, pattern=r"^joined:"))
    app.add_handler(CallbackQueryHandler(on_callback))
    app.add_handler(MessageReactionHandler(on_reaction))
    app.add_handler(MessageHandler(filters.TEXT & ~filters.COMMAND, track_message), group=0)
    app.add_handler(MessageHandler(filters.COMMAND, track_message), group=0)
    app.add_handler(CommandHandler("start", handle_start), group=1)
    app.add_handler(MessageHandler(filters.TEXT, handle_ship), group=1)
    app.run_polling(allowed_updates=Update.ALL_TYPES, drop_pending_updates=True)


if __name__ == "__main__":
    main()
