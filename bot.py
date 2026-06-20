import logging
import os

import aiohttp
import discord
from discord import app_commands
from discord.ext import commands
from dotenv import load_dotenv

load_dotenv()

logging.basicConfig(level=logging.INFO)
log = logging.getLogger(__name__)

# ─── Config ───────────────────────────────────────────────────────────────────
BOT_TOKEN = os.getenv("DISCORD_BOT_TOKEN")
APP_ID = os.getenv("DISCORD_APPLICATION_ID")
GITHUB_USER = os.getenv("GITHUB_USERNAME", "")
SITE_URL = os.getenv("SITE_URL", "")


# ─── Bot setup ────────────────────────────────────────────────────────────────
class WidgetBot(commands.Bot):
    def __init__(self):
        intents = discord.Intents.default()
        super().__init__(command_prefix="!", intents=intents)

    async def setup_hook(self):
        await self.tree.sync()
        log.info("Slash commands synced")


bot = WidgetBot()


# ─── GitHub helpers ───────────────────────────────────────────────────────────
async def fetch_github_data() -> dict:
    """Fetch GitHub user data."""
    user_url = f"https://api.github.com/users/{GITHUB_USER}"
    repos_url = (
        f"https://api.github.com/users/{GITHUB_USER}/repos?per_page=100&sort=pushed"
    )
    commits_url = (
        f"https://api.github.com/search/commits?q=author:{GITHUB_USER}&per_page=1"
    )

    async with aiohttp.ClientSession() as session:
        async with session.get(user_url) as resp:
            if resp.status != 200:
                raise Exception(f"GitHub user API error: {resp.status}")
            user_data = await resp.json()

        async with session.get(repos_url) as resp:
            if resp.status != 200:
                raise Exception(f"GitHub repos API error: {resp.status}")
            repos = await resp.json()

        async with session.get(commits_url) as resp:
            if resp.status == 200:
                commit_data = await resp.json()
                total_commits = commit_data.get("total_count", 0)
            else:
                total_commits = 0

    total_stars = sum(repo.get("stargazers_count", 0) for repo in repos)
    total_forks = sum(repo.get("forks_count", 0) for repo in repos)

    latest_repo = None
    for repo in repos:
        if not repo.get("fork"):
            latest_repo = repo
            break

    return {
        "login": user_data.get("login", GITHUB_USER),
        "avatar_url": user_data.get("avatar_url", ""),
        "name": user_data.get("name") or user_data.get("login", ""),
        "bio": user_data.get("bio") or "No bio",
        "public_repos": user_data.get("public_repos", 0),
        "followers": user_data.get("followers", 0),
        "following": user_data.get("following", 0),
        "total_stars": total_stars,
        "top_repo_stars": max(
            (repo.get("stargazers_count", 0) for repo in repos),
            default=0,
        ),
        "total_commits": total_commits,
        "latest_repo": latest_repo["name"] if latest_repo else "—",
        "latest_repo_desc": latest_repo.get("description") or "" if latest_repo else "",
    }


# ─── Widget payload builder ───────────────────────────────────────────────────
def build_github_payload(data: dict) -> dict:
    """Build payload for Discord API PATCH request (GitHub widget)."""
    dynamic = [
        {"type": 1, "name": "name", "value": data["name"]},
        {"type": 1, "name": "bio", "value": data["bio"]},
        {"type": 2, "name": "public_repos", "value": data["public_repos"]},
        {"type": 2, "name": "followers", "value": data["followers"]},
        {"type": 2, "name": "following", "value": data["following"]},
        {"type": 2, "name": "total_stars", "value": data["total_stars"]},
        {"type": 2, "name": "top_repo_stars", "value": data["top_repo_stars"]},
        {"type": 2, "name": "total_commits", "value": data["total_commits"]},
        {"type": 1, "name": "latest_repo", "value": data["latest_repo"]},
    ]
    if data["avatar_url"]:
        dynamic.append(
            {
                "type": 3,
                "name": "avatar",
                "value": {"url": data["avatar_url"]},
            }
        )
    return {
        "username": data["login"],
        "data": {"dynamic": dynamic},
    }


# ─── Update widget via Discord API ───────────────────────────────────────────
async def update_widget(discord_user_id: int, payload: dict) -> str:
    """Send PATCH request to Discord API to update the widget."""
    url = f"https://discord.com/api/v9/applications/{APP_ID}/users/{discord_user_id}/identities/0/profile"
    headers = {
        "Authorization": f"Bot {BOT_TOKEN}",
        "Content-Type": "application/json",
        "User-Agent": "DiscordBot (https://github.com/discord/discord-api-docs, 1.0.0)",
    }
    async with aiohttp.ClientSession() as session:
        async with session.patch(url, json=payload, headers=headers) as resp:
            if resp.status == 204 or resp.status == 200:
                return "✅ Widget updated successfully!"
            text = await resp.text()
            return f"❌ Discord API error ({resp.status}): {text}"


# ─── Commands ─────────────────────────────────────────────────────────────────
@bot.tree.command(name="widget", description="Manage your Discord profile widget")
@app_commands.describe(
    action="setup — get authorization link, refresh — update widget data"
)
@app_commands.choices(
    action=[
        app_commands.Choice(name="setup", value="setup"),
        app_commands.Choice(name="refresh", value="refresh"),
    ]
)
async def widget(interaction: discord.Interaction, action: str):
    await interaction.response.defer(ephemeral=True)

    if action == "setup":
        auth_url = (
            f"https://discord.com/oauth2/authorize"
            f"?client_id={APP_ID}"
            f"&response_type=token"
            f"&scope=openid+sdk.social_layer"
            f"&redirect_uri=https://discord.com"
        )

        view = discord.ui.View()
        view.add_item(
            discord.ui.Button(
                style=discord.ButtonStyle.link,
                label="Authorize",
                url=auth_url,
            )
        )

        await interaction.followup.send(
            f"## GitHub Widget Setup\n\n"
            f"1️⃣ Click **Authorize** and authorize the application\n"
            f"2️⃣ Close the page that opens\n"
            f"3️⃣ Come back and use `/widget refresh`\n\n"
            f"After that, the widget will appear on your Discord profile!",
            view=view,
            ephemeral=True,
        )
        return

    if action == "refresh":
        if not GITHUB_USER:
            await interaction.followup.send(
                "❌ GITHUB_USERNAME is not set in .env", ephemeral=True
            )
            return
        try:
            data = await fetch_github_data()
        except Exception as e:
            await interaction.followup.send(
                f"❌ Error fetching GitHub data: {e}", ephemeral=True
            )
            return

        payload = build_github_payload(data)
        result = await update_widget(interaction.user.id, payload)

        embed = discord.Embed(
            title="📊 GitHub Stats",
            color=discord.Color.dark_embed(),
        )
        embed.set_thumbnail(url=data["avatar_url"])
        embed.add_field(name="Repos", value=str(data["public_repos"]), inline=True)
        embed.add_field(name="⭐ Stars", value=str(data["total_stars"]), inline=True)
        embed.add_field(
            name="⭐ Top Repo", value=str(data["top_repo_stars"]), inline=True
        )
        embed.add_field(name="Followers", value=str(data["followers"]), inline=True)
        embed.add_field(name="Following", value=str(data["following"]), inline=True)
        embed.add_field(
            name="Latest Repo", value=f"`{data['latest_repo']}`", inline=False
        )
        embed.set_footer(text=result)

        await interaction.followup.send(embed=embed, ephemeral=True)


# ─── Run ──────────────────────────────────────────────────────────────────────
if __name__ == "__main__":
    if not BOT_TOKEN or not APP_ID:
        log.error("DISCORD_BOT_TOKEN and DISCORD_APPLICATION_ID must be set in .env")
        exit(1)
    bot.run(BOT_TOKEN)
