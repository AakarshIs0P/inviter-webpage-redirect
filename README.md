# Discord Invite Bot + Redirect Web Server

A Discord bot that auto-rotates server invites on a configurable schedule, paired with a Flask web server that instantly redirects visitors to the latest invite link.

---

## Features

- **Auto-rotating invites** — creates never-expiring, unlimited-use invites on a schedule you control
- **Instant redirect** — `GET /` on the web server always sends visitors straight to the current invite
- **Flexible intervals** — `1d`, `12h`, `30m`, `45s`, combinations like `1d 12h`, or `never`
- **Live dashboard** — `GET /dashboard` shows scheduler status, current invite, and next refresh time (auto-polls every 10 s)
- **Persistent state** — bot + web server share a `config/state.json` file so restarts don't lose context
- **Single command to run** — `python run.py` starts both services together

---

## Project Structure

```
discord-invite-bot/
├── bot/
│   └── bot.py           # Discord bot (commands + scheduler loop)
├── web/
│   └── app.py           # Flask web server (redirect + dashboard)
├── config/
│   └── state.json       # Auto-generated; shared runtime state
├── shared_state.py      # Thread-safe state helpers used by both services
├── run.py               # Launches bot + web server in one process
├── requirements.txt
├── .env.example
└── README.md
```

---

## Setup

### 1. Clone / download the project

```bash
git clone <your-repo>
cd discord-invite-bot
```

### 2. Create a virtual environment

```bash
python -m venv .venv
source .venv/bin/activate   # Windows: .venv\Scripts\activate
```

### 3. Install dependencies

```bash
pip install -r requirements.txt
```

### 4. Create your `.env` file

```bash
cp .env.example .env
```

Edit `.env`:

```env
DISCORD_TOKEN=your_bot_token_here
INVITE_CHANNEL_ID=123456789012345678
FLASK_HOST=0.0.0.0
FLASK_PORT=5000
FLASK_SECRET_KEY=some_random_string
DEFAULT_INTERVAL=1d
```

### 5. Discord bot setup

1. Go to https://discord.com/developers/applications and create a new app
2. Under **Bot**, enable:
   - `MESSAGE CONTENT INTENT`
3. Under **OAuth2 → URL Generator**, select scopes:
   - `bot`
   - Permissions: `Create Instant Invite`, `Send Messages`, `Embed Links`
4. Invite the bot to your server with the generated URL
5. Copy the **Bot Token** into `.env`
6. Right-click any text channel → **Copy ID** and paste as `INVITE_CHANNEL_ID`

---

## Running

```bash
python run.py
```

This starts:
- The Discord bot (main thread)
- The Flask web server on port 5000 (background thread)

---

## Bot Commands

| Command | Permission | Description |
|---|---|---|
| `!start` | Manage Server | Start the scheduler; creates first invite immediately |
| `!stop` | Manage Server | Stop the scheduler (current invite stays active) |
| `!setinterval <time>` | Manage Server | Change the refresh interval |
| `!newvite` | Manage Server | Force-create a new invite right now |
| `!invite` | Everyone | Show the current invite link in chat |
| `!status` | Everyone | Show scheduler status, interval, and timing |
| `!help` | Everyone | List all commands |

### `!setinterval` examples

```
!setinterval 1d          → every 1 day
!setinterval 12h         → every 12 hours
!setinterval 30m         → every 30 minutes
!setinterval 45s         → every 45 seconds
!setinterval 1d 12h 30m  → every 1.5 days + 30 min
!setinterval never       → disable auto-rotation
```

---

## Web Endpoints

| Route | Description |
|---|---|
| `GET /` | **Instant redirect** to the current invite |
| `GET /dashboard` | Status dashboard (human-readable) |
| `GET /status` | JSON API — returns the full state object |

---

## Deploying (optional)

### systemd (Linux VPS)

Create `/etc/systemd/system/invitebot.service`:

```ini
[Unit]
Description=Discord Invite Bot
After=network.target

[Service]
User=youruser
WorkingDirectory=/path/to/discord-invite-bot
ExecStart=/path/to/discord-invite-bot/.venv/bin/python run.py
Restart=always

[Install]
WantedBy=multi-user.target
```

```bash
sudo systemctl enable invitebot
sudo systemctl start invitebot
```

### Reverse proxy (nginx)

Point your domain's nginx config at `localhost:5000` to serve `/` with HTTPS. Visitors hitting `https://yourdomain.com` will be instantly redirected to the Discord invite.

---

## How it works

1. `run.py` starts Flask in a daemon thread and the bot on the main thread
2. The bot's `_refresh_loop` task ticks every 60 s, checks elapsed time vs. `interval_seconds`, and creates a new invite when due
3. The invite URL and all scheduler metadata are written to `config/state.json`
4. Flask reads the same file on every request — no IPC or database needed
5. The dashboard polls `/status` every 10 s via JavaScript and updates in place
