import os
from dotenv import load_dotenv

load_dotenv()

BOT_TOKEN = os.getenv("BOT_TOKEN")
DB_PATH = "moriah_shop.db"
ADMIN_IDS = [917211683, 1638118635]  # Այստեղ գրիր քո իրական Telegram ID-ն (եթե մի քանիսն են՝ ստորակետով)