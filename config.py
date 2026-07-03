import os
from dotenv import load_dotenv

load_dotenv()


def _int(name):
    val = os.getenv(name)
    return int(val) if val else None


def _int_list(name):
    return [int(x) for x in os.getenv(name, "").split(",") if x.strip()]


# Core
DISCORD_TOKEN = os.getenv("DISCORD_TOKEN")
GUILD_ID = _int("GUILD_ID")

# ERLC API
ERLC_SERVER_KEY = os.getenv("ERLC_SERVER_KEY")
ERLC_API_BASE = os.getenv("ERLC_API_BASE", "https://api.policeroleplay.community/v1")

# Roles
STAFF_ROLE_ID = _int("STAFF_ROLE_ID")
NOTIFICATION_ROLE_ID = _int("NOTIFICATION_ROLE_ID")
SESSION_MANAGER_ROLE_IDS = _int_list("SESSION_MANAGER_ROLE_IDS")
BOOST_ROLE_ID = _int("BOOST_ROLE_ID")
STARTUP_ROLE_ID = _int("STARTUP_ROLE_ID")
VOTE_ROLE_ID = _int("VOTE_ROLE_ID")

# Channels
SESSION_PANEL_CHANNEL_ID = _int("SESSION_PANEL_CHANNEL_ID")
BOOST_CHANNEL_ID = _int("BOOST_CHANNEL_ID")
FULL_CHANNEL_ID = _int("FULL_CHANNEL_ID")
SHUTDOWN_CHANNEL_ID = _int("SHUTDOWN_CHANNEL_ID")
STARTUP_CHANNEL_ID = _int("STARTUP_CHANNEL_ID")
VOTE_CHANNEL_ID = _int("VOTE_CHANNEL_ID")

# Server info
SERVER_NAME = os.getenv("SERVER_NAME", "Clearview RP")
SERVER_OWNER = os.getenv("SERVER_OWNER", "")
JOIN_CODE = os.getenv("JOIN_CODE", "")
JOIN_URL = os.getenv("JOIN_URL", "")

# Panel timestamps
WEEKDAY_TIME = os.getenv("WEEKDAY_TIME", "")
WEEKEND_TIME = os.getenv("WEEKEND_TIME", "")

# Images
HEADER_IMAGE_URL = os.getenv("HEADER_IMAGE_URL", "https://media.discordapp.net/attachments/1522163932167671918/1522422750529060926/Clearview_9.png?ex=6a486a2c&is=6a4718ac&hm=48eb51a71e6aacbca9c5669b9fb986e81df12a6d881df4868a64191030eb905e&=&format=webp&quality=lossless&width=1260&height=378")
FOOTER_IMAGE_URL = os.getenv("FOOTER_IMAGE_URL", "https://media.discordapp.net/attachments/1522163932167671918/1522172374202581072/New_Project_6.png?ex=6a48d27e&is=6a4780fe&hm=c025fa88fc4f2ac46e68c6b243c6fbf4dd584cad7863ce45f2236b28b384391c&=&format=webp&quality=lossless&width=1260&height=35")

# Emojis
BELL_EMOJI = os.getenv("BELL_EMOJI") or "🔔"
CHECK_EMOJI = os.getenv("CHECK_EMOJI") or "✅"
VIEW_EMOJI = os.getenv("VIEW_EMOJI") or None

# Vote settings
REQUIRED_VOTES = int(os.getenv("REQUIRED_VOTES", "7"))

EMBED_COLOR = 0x37373E