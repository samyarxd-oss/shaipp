import os
from dotenv import load_dotenv

load_dotenv()

BOT_TOKEN = os.getenv("BOT_TOKEN", "9000170726:AAGnPFVxWr-vqQHhLWC8q7dmVc6TXunWOUg")

CHANNEL_USERNAME = "Magic_playlist"
MAIN_CHAT_LINK = "https://t.me/emamfam"
BUTTON_TEXT = "خواستی بیا گپ اصلی ما خوش میگذره🗣"

MIN_MEMBERS = 2
COOLDOWN_SECONDS = 60

MESSAGES_FILE = "messages.json"
DB_FILE = "data.db"
