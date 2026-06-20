# Discord Widget Bot

A Discord bot that creates dynamic profile widgets using Discord's Widgets v2 (Social SDK) feature. Fetches data from external APIs (GitHub, your website, etc.) and pushes it to your Discord profile widget.

## Features

- **GitHub widget** — displays your GitHub stats on your Discord profile
- **Site widget** — displays data from your website (visitor counter, etc.)
- Easy setup with `/widget setup` and `/widget refresh` commands

## Prerequisites

- Discord Application with **Social SDK** access enabled
- Python 3.11+
- A Discord server to invite the bot to

## Setup

### 1. Clone and install

```bash
git clone https://github.com/Sqrilizz/github-discord-widget
cd widget-bot
python -m venv venv
source venv/bin/activate
pip install -r requirements.txt
```

### 2. Configure

Copy `.env.example` to `.env` and fill in your values:

```bash
cp .env.example .env
```

| Variable | Description |
|----------|-------------|
| `DISCORD_BOT_TOKEN` | Your bot token from Discord Developer Portal |
| `DISCORD_APPLICATION_ID` | Your application ID |
| `GITHUB_USERNAME` | GitHub username for the GitHub widget |
| `SITE_URL` | Your website URL for the site widget |

### 3. Create the widget in Discord Developer Portal

1. Go to [Discord Developer Portal](https://discord.com/developers/applications)
2. Open your application → **Games** → **Social SDK** → fill the form
3. Enable the **Widgets v2** experiment:
   - Open browser console on the Developer Portal
   - Run the experiment override script (see [guide](https://chloecinders.com/blog/discord-widgets))
4. Go to **Widgets** section and create your widget
5. Design **Widget Top**, **Widget Bottom**, and **Add Widget Preview**
6. Set fields to **User Data** type with matching names (e.g., `public_repos`, `followers`, etc.)
7. Save, Publish, and generate the OAuth2 URL with `openid` + `sdk.social_layer` scopes

### 4. Create Identity

After authorizing the app, send a PATCH request to create your identity:

```bash
curl -X PATCH "https://discord.com/api/v9/applications/{APP_ID}/users/{USER_ID}/identities/0/profile" \
  -H "Authorization: Bot {TOKEN}" \
  -H "Content-Type: application/json" \
  -d '{"username":"yourname","data":{"dynamic":[...]}}'
```

### 5. Invite the bot

Generate an OAuth2 URL with scopes **bot** + **applications.commands** and invite it to your server.

### 6. Run

```bash
python bot.py
```

Or using systemd (Linux):

```ini
[Unit]
Description=Discord Widget Bot
After=network.target

[Service]
Type=simple
WorkingDirectory=/path/to/widget-bot
ExecStart=/path/to/widget-bot/venv/bin/python bot.py
Restart=always
User=root

[Install]
WantedBy=multi-user.target
```

## Usage

| Command | Description |
|---------|-------------|
| `/widget setup` | Get the OAuth2 authorization link |
| `/widget refresh` | Fetch latest data and update the widget |

## Widget Data Fields

### GitHub widget

| Field | Type | Description |
|-------|------|-------------|
| `name` | string | GitHub display name |
| `bio` | string | GitHub bio |
| `public_repos` | number | Public repository count |
| `followers` | number | Follower count |
| `following` | number | Following count |
| `total_stars` | number | Total stars across all repos |
| `top_repo_stars` | number | Stars on the most-starred repo |
| `total_commits` | number | Total commits (via Search API) |
| `latest_repo` | string | Name of the latest non-fork repo |
| `avatar` | media (type 3) | GitHub avatar URL |

## License

MIT
