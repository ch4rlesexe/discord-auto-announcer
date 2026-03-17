## Discord Auto Announcer

This bot sends reminder messages for events in a Discord channel.

### Setup

1. Install Python packages:
   ```bash
   pip install -r requirements.txt
   ```
2. Make your config file:
   - Put your bot token, channel ID, role ID (who to ping), timezone, and events in `config.json`.
   - For `role_id` you can use:
     - a single role ID number (ping that role), or
     - the word `"everyone"` (ping `@everyone`), or
     - a list like `[1234567890, 2345678901, "everyone"]` to ping multiple roles and/or `@everyone`.

### Run

```bash
python bot.py
```

The bot will log in and start checking your events on a loop.

### Commands

- `!testannounce` – send a test reminder in the server.
- `!reloadschedule` – reload `config.json` without restarting the bot.

