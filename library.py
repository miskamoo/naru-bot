
import os
from pathlib import Path

from dotenv import load_dotenv

FILE_TOKEN = Path(__file__).with_name("token.env")
load_dotenv(FILE_TOKEN, override=True, encoding="utf-8-sig")

DISCORD_TOKEN = os.getenv("DISCORD_TOKEN", "").strip()
GUILD_ID = os.getenv("GUILD_ID", "").strip()