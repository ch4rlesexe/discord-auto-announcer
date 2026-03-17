import json
import os
from datetime import datetime, timedelta
from zoneinfo import ZoneInfo

import discord
from discord.ext import commands, tasks

CONFIG_FILE = "config.json"
SENT_FILE = "sent_announcements.json"


def load_json(path, default):
    if not os.path.exists(path):
        return default
    with open(path, "r", encoding="utf-8") as f:
        return json.load(f)


def save_json(path, data):
    with open(path, "w", encoding="utf-8") as f:
        json.dump(data, f, indent=2)


config = load_json(CONFIG_FILE, {})
sent_announcements = load_json(SENT_FILE, {})

TOKEN = config.get("token")
CHANNEL_ID = config.get("channel_id")
ROLE_ID = config.get("role_id")
TIMEZONE = config.get("timezone", "America/Chicago")
ANNOUNCE_MINUTES_BEFORE = config.get("announce_minutes_before", 15)
EVENTS = config.get("events", [])


def get_role_ids():
    rid = config.get("role_id")
    if rid is None:
        return []
    if isinstance(rid, list):
        return rid
    return [rid]


def build_mentions_from_config(guild: discord.Guild | None) -> str:
    role_ids = get_role_ids()

    parts = []

    # Handle the "everyone" keyword
    if any(r == "everyone" for r in role_ids):
        parts.append("@everyone")

    # Handle role IDs (ints or numeric strings)
    if guild is not None:
        for r in role_ids:
            if r == "everyone":
                continue
            # Allow both ints and strings in config
            try:
                role_id_int = int(r)
            except (TypeError, ValueError):
                continue

            role = guild.get_role(role_id_int)
            if role is not None:
                parts.append(role.mention)

    return " ".join(dict.fromkeys(parts)) or ""  # remove duplicates, join, fallback empty

tz = ZoneInfo(TIMEZONE)

intents = discord.Intents.default()
intents.guilds = True

bot = commands.Bot(command_prefix="!", intents=intents)


def make_event_key(event):
    return f"{event['date']}|{event['time']}|{event['title']}"


def parse_event_datetime(event):
    dt_str = f"{event['date']} {event['time']}"
    return datetime.strptime(dt_str, "%Y-%m-%d %H:%M").replace(tzinfo=tz)


def format_time(dt):
    return dt.strftime("%I:%M %p").lstrip("0")


def build_message(mentions, event, event_dt):
    return (
        f"{mentions} **Reminder:** **{event['title']}** starts in "
        f"**{ANNOUNCE_MINUTES_BEFORE} minutes!**\n\n"
        f"**Type:** {event.get('type', 'Event')}\n"
        f"**Time:** {format_time(event_dt)}\n"
        f"**Location:** {event.get('location', 'TBA')}"
    )


@bot.event
async def on_ready():
    print(f"Logged in as {bot.user} (ID: {bot.user.id})")
    print(f"Channel ID from config: {CHANNEL_ID}")
    print(f"Role ID from config: {ROLE_ID}")
    print(f"Timezone: {TIMEZONE}")
    print(f"Loaded {len(EVENTS)} events")

    if not os.path.exists(SENT_FILE):
        save_json(SENT_FILE, sent_announcements)
        print("Created sent_announcements.json")

    if not check_events.is_running():
        check_events.start()


@tasks.loop(seconds=20)
async def check_events():
    global sent_announcements

    try:
        if not TOKEN:
            print("ERROR: No bot token in config.json")
            return

        if not CHANNEL_ID:
            print("ERROR: No channel_id in config.json")
            return

        channel = bot.get_channel(CHANNEL_ID)
        if channel is None:
            print(f"ERROR: Could not find channel {CHANNEL_ID}")
            return

        guild = channel.guild
        mentions = build_mentions_from_config(guild)

        now = datetime.now(tz)
        print(f"\nChecking events at {now.strftime('%Y-%m-%d %H:%M:%S %Z')}")

        for event in EVENTS:
            try:
                event_dt = parse_event_datetime(event)
                announce_dt = event_dt - timedelta(minutes=ANNOUNCE_MINUTES_BEFORE)
                event_key = make_event_key(event)

                print(
                    f"Event: {event['title']} | "
                    f"Announce at: {announce_dt.strftime('%Y-%m-%d %H:%M:%S')} | "
                    f"Start: {event_dt.strftime('%Y-%m-%d %H:%M:%S')} | "
                    f"Already sent: {sent_announcements.get(event_key, False)}"
                )

                if sent_announcements.get(event_key):
                    continue

                # Send anytime after reminder time but before the event starts
                if announce_dt <= now < event_dt:
                    msg = build_message(mentions, event, event_dt)
                    await channel.send(msg)

                    sent_announcements[event_key] = True
                    save_json(SENT_FILE, sent_announcements)

                    print(f"Sent announcement for: {event['title']}")

            except Exception as e:
                print(f"ERROR processing event {event}: {e}")

    except Exception as e:
        print(f"LOOP ERROR: {e}")


@check_events.before_loop
async def before_check_events():
    await bot.wait_until_ready()


@bot.command()
@commands.has_permissions(administrator=True)
async def testannounce(ctx):
    mention = build_mentions_from_config(ctx.guild)
    if not mention:
        await ctx.send("No valid roles configured. Check `role_id` in config.json.")
        return

    await ctx.send(
        f"{mention} **Test Reminder:** This is a test announcement.\n\n"
        f"**Type:** Event\n"
        f"**Time:** 3:25 PM\n"
        f"**Location:** Test Room"
    )


@bot.command()
@commands.has_permissions(administrator=True)
async def reloadschedule(ctx):
    global config, CHANNEL_ID, ROLE_ID, TIMEZONE, ANNOUNCE_MINUTES_BEFORE, EVENTS, tz

    config = load_json(CONFIG_FILE, {})
    CHANNEL_ID = config.get("channel_id")
    ROLE_ID = config.get("role_id")
    TIMEZONE = config.get("timezone", "America/Chicago")
    ANNOUNCE_MINUTES_BEFORE = config.get("announce_minutes_before", 15)
    EVENTS = config.get("events", [])
    tz = ZoneInfo(TIMEZONE)

    await ctx.send("Reloaded config.json")


bot.run(TOKEN)