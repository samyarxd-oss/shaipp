import json
import random
import time
import html

from telegram import (
    Update,
    InlineKeyboardButton,
    InlineKeyboardMarkup,
)
from telegram.constants import ParseMode
from telegram.ext import (
    Application,
    MessageHandler,
    ChatMemberHandler,
    CallbackQueryHandler,
    PollAnswerHandler,
    MessageReactionHandler,
    ContextTypes,
    filters,
)

import config
import database as db


TRIGGER_WORDS = {"شیپ", "/شیپ", "/ship"}


def load_messages():
    with open(config.MESSAGES_FILE, "r", encoding="utf-8") as f:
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
    button = InlineKeyboardButton(
        text=config.BUTTON_TEXT,
        url=config.MAIN_CHAT_LINK,
    )
    return InlineKeyboardMarkup([[button]])


async def check_channel_membership(context: ContextTypes.DEFAULT_TYPE, uid: int) -> bool:
    try:
        member = await context.bot.get_chat_member(
            chat_id="@" + config.CHANNEL_USERNAME, user_id=uid
        )
        return member.status in ("member", "administrator", "creator")
    except Exception:
        return False


def extract_entities_users(update: Update):
    msg = update.effective_message
    if not msg or not msg.entities:
        return
    for ent in msg.entities:
        if ent.type == "text_mention" and ent.user:
            u = ent.user
            db.save_member(u.id, u.first_name, u.last_name, u.username, source="text_mention")
        elif ent.type == "mention":
            text = msg.text or ""
            mention_text = text[ent.offset: ent.offset + ent.length]
            uid = db.find_uid_by_username(mention_text)
            if uid:
                db.save_member(uid, source="mention")


async def track_message(update: Update, context: ContextTypes.DEFAULT_TYPE):
    msg = update.effective_message
    if not msg:
        return

    if msg.from_user and not msg.from_user.is_bot:
        u = msg.from_user
        db.save_member(u.id, u.first_name, u.last_name, u.username, source="message")

    if msg.new_chat_members:
        for u in msg.new_chat_members:
            if not u.is_bot:
                db.save_member(u.id, u.first_name, u.last_name, u.username, source="new_member")

    if msg.reply_to_message and msg.reply_to_message.from_user:
        u = msg.reply_to_message.from_user
        if not u.is_bot:
            db.save_member(u.id, u.first_name, u.last_name, u.username, source="reply")

    if msg.forward_from and not msg.forward_from.is_bot:
        u = msg.forward_from
        db.save_member(u.id, u.first_name, u.last_name, u.username, source="forward")

    extract_entities_users(update)


async def handle_ship(update: Update, context: ContextTypes.DEFAULT_TYPE):
    msg = update.effective_message
    if not msg or not msg.text:
        return

    text = msg.text.strip()
    if text not in TRIGGER_WORDS:
        return

    user = update.effective_user
    if not user or user.is_bot:
        return

    db.save_member(user.id, user.first_name, user.last_name, user.username, source="message")

    if not await check_channel_membership(context, user.id):
        await msg.reply_text(
            f"⚠️ برای استفاده از شیپ، اول عضو کانال ما شو:\n"
            f"https://t.me/{config.CHANNEL_USERNAME}",
            disable_web_page_preview=True,
        )
        return

    db.add_channel_member(user.id, user.first_name, user.last_name, user.username)

    now = int(time.time())
    last = db.get_last_ship(user.id)
    if now - last < config.COOLDOWN_SECONDS:
        remain = config.COOLDOWN_SECONDS - (now - last)
        await msg.reply_text(f"⏳ صبر کن! {remain} ثانیه دیگه دوباره امتحان کن.")
        return

    pool = db.get_all_channel_members()
    if len(pool) < config.MIN_MEMBERS:
        await msg.reply_text(
            "😕 هنوز آدم کافی تأیید نشده که بخوام شیپ کنم!\n"
            "بذار بقیه هم بیان شیپ کنن."
        )
        return

    template = random.choice(MESSAGES)
    needed = 3 if template_needs_three(template) else 2

    if len(pool) < needed:
        template = random.choice(TWO_PERSON_MESSAGES)
        needed = 2

    chosen = random.sample(pool, needed)
    result_text = build_message_text(template, chosen)

    await msg.reply_text(
        result_text,
        parse_mode=ParseMode.HTML,
        reply_markup=make_keyboard(),
        disable_web_page_preview=True,
    )

    db.set_last_ship(user.id)
    db.clear_members()


async def on_chat_member(update: Update, context: ContextTypes.DEFAULT_TYPE):
    cm = update.chat_member
    if not cm:
        return
    u = cm.new_chat_member.user
    if u and not u.is_bot:
        db.save_member(u.id, u.first_name, u.last_name, u.username, source="chat_member")


async def on_callback(update: Update, context: ContextTypes.DEFAULT_TYPE):
    q = update.callback_query
    if q and q.from_user and not q.from_user.is_bot:
        u = q.from_user
        db.save_member(u.id, u.first_name, u.last_name, u.username, source="callback")


async def on_poll_answer(update: Update, context: ContextTypes.DEFAULT_TYPE):
    pa = update.poll_answer
    if pa and pa.user and not pa.user.is_bot:
        u = pa.user
        db.save_member(u.id, u.first_name, u.last_name, u.username, source="poll")


async def on_reaction(update: Update, context: ContextTypes.DEFAULT_TYPE):
    mr = update.message_reaction
    if not mr:
        return
    if mr.user and not mr.user.is_bot:
        u = mr.user
        db.save_member(u.id, u.first_name, u.last_name, u.username, source="reaction")


async def post_init(app: Application):
    db.init_db()


def main():
    db.init_db()

    app = Application.builder().token(config.BOT_TOKEN).post_init(post_init).build()

    app.add_handler(ChatMemberHandler(on_chat_member, ChatMemberHandler.CHAT_MEMBER))
    app.add_handler(CallbackQueryHandler(on_callback))
    app.add_handler(PollAnswerHandler(on_poll_answer))
    app.add_handler(MessageReactionHandler(on_reaction))

    app.add_handler(MessageHandler(filters.TEXT & ~filters.COMMAND, track_message), group=0)
    app.add_handler(MessageHandler(filters.COMMAND, track_message), group=0)
    app.add_handler(MessageHandler(filters.TEXT, handle_ship), group=1)

    app.run_polling(
        allowed_updates=Update.ALL_TYPES,
        drop_pending_updates=True,
    )


if __name__ == "__main__":
    main()
