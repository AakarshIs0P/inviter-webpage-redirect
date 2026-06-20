"""
bot/bot.py
----------
Discord bot with invite management commands.

Commands
--------
!start              – start the automatic invite refresh scheduler
!stop               – stop the scheduler (keeps current invite active)
!setinterval <arg>  – set how often a new invite is created
                      examples: 1d  /  12h  /  30m  /  1d 12h  /  never
!invite             – show the current invite link in chat
!newvite            – force-create a new invite immediately
"""

import asyncio
import logging
import os
from datetime import datetime, timezone

import discord
from discord.ext import commands, tasks
from dotenv import load_dotenv

# Go up one directory to find .env and shared_state
import sys
sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
import shared_state as state

load_dotenv(os.path.join(os.path.dirname(__file__), "..", ".env"))

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
)
log = logging.getLogger("invite-bot")

TOKEN = os.getenv("DISCORD_TOKEN")
CHANNEL_ID = int(os.getenv("INVITE_CHANNEL_ID", "0"))

intents = discord.Intents.default()
intents.message_content = True

bot = commands.Bot(command_prefix="!", intents=intents, help_command=None)


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

async def _create_invite(channel: discord.abc.GuildChannel) -> discord.Invite:
    """Create a never-expiring, unlimited-use invite for *channel*."""
    invite = await channel.create_invite(
        max_age=0,       # never expires
        max_uses=0,      # unlimited uses
        unique=True,     # always a fresh code
        reason="Auto-managed invite by InviteBot",
    )
    now = datetime.now(timezone.utc).isoformat()
    state.update(
        invite_url=invite.url,
        last_created=now,
    )
    log.info("New invite created: %s", invite.url)
    return invite


def _schedule_next(seconds: int | None) -> None:
    """Update state with the next expected refresh timestamp."""
    if seconds is None:
        state.update(next_refresh=None)
        return
    from datetime import timedelta
    nxt = (datetime.now(timezone.utc) + timedelta(seconds=seconds)).isoformat()
    state.update(next_refresh=nxt)


# ---------------------------------------------------------------------------
# Background task
# ---------------------------------------------------------------------------

@tasks.loop(seconds=60)
async def _refresh_loop():
    """Check every 60 s whether it's time to rotate the invite."""
    current = state.get()
    if not current["running"]:
        return
    interval = current["interval_seconds"]
    if interval is None:
        return  # "never" mode

    last_str = current.get("last_created")
    if last_str is None:
        # No invite yet — create one now
        await _do_refresh()
        return

    from datetime import timedelta
    last = datetime.fromisoformat(last_str)
    elapsed = (datetime.now(timezone.utc) - last).total_seconds()
    if elapsed >= interval:
        await _do_refresh()


async def _do_refresh():
    channel = bot.get_channel(CHANNEL_ID)
    if channel is None:
        log.warning("Channel %s not found; cannot create invite.", CHANNEL_ID)
        return
    await _create_invite(channel)
    current = state.get()
    _schedule_next(current["interval_seconds"])


# ---------------------------------------------------------------------------
# Events
# ---------------------------------------------------------------------------

@bot.event
async def on_ready():
    log.info("Logged in as %s (id=%s)", bot.user, bot.user.id)
    _refresh_loop.start()

    # If the bot was running before a restart, resume scheduler
    current = state.get()
    if current["running"]:
        log.info("Resuming scheduler (interval=%s)", current["interval_label"])


# ---------------------------------------------------------------------------
# Commands
# ---------------------------------------------------------------------------

@bot.command(name="start")
@commands.has_permissions(manage_guild=True)
async def cmd_start(ctx: commands.Context):
    """Start the automatic invite refresh scheduler."""
    current = state.get()
    if current["running"]:
        await ctx.send("⚙️ Scheduler is **already running**.")
        return

    state.update(running=True)

    # Create the first invite immediately if we don't have one
    channel = bot.get_channel(CHANNEL_ID)
    if channel is None:
        await ctx.send(
            f"❌ Could not find channel `{CHANNEL_ID}`. "
            "Make sure `INVITE_CHANNEL_ID` is set correctly."
        )
        state.update(running=False)
        return

    invite = await _create_invite(channel)
    interval = current["interval_seconds"]
    label = current["interval_label"]
    _schedule_next(interval)

    if interval is None:
        interval_text = "**never** (manual only)"
    else:
        interval_text = f"every **{label}**"

    embed = discord.Embed(
        title="✅ Scheduler Started",
        color=discord.Color.green(),
    )
    embed.add_field(name="Invite", value=invite.url, inline=False)
    embed.add_field(name="Rotation", value=interval_text, inline=True)
    embed.set_footer(text="Use !stop to halt · !setinterval to change frequency")
    await ctx.send(embed=embed)


@bot.command(name="stop")
@commands.has_permissions(manage_guild=True)
async def cmd_stop(ctx: commands.Context):
    """Stop the automatic invite refresh scheduler."""
    current = state.get()
    if not current["running"]:
        await ctx.send("⚙️ Scheduler is **not running**.")
        return

    state.update(running=False, next_refresh=None)
    embed = discord.Embed(
        title="🛑 Scheduler Stopped",
        description="The current invite is still active. Use `!start` to resume.",
        color=discord.Color.red(),
    )
    if current["invite_url"]:
        embed.add_field(name="Active invite", value=current["invite_url"])
    await ctx.send(embed=embed)


@bot.command(name="setinterval")
@commands.has_permissions(manage_guild=True)
async def cmd_setinterval(ctx: commands.Context, *, interval_str: str = ""):
    """
    Set how often a new invite is created.

    Examples:
        !setinterval 1d
        !setinterval 12h
        !setinterval 1d 12h 30m
        !setinterval never
    """
    if not interval_str:
        await ctx.send(
            "❓ Usage: `!setinterval <duration>`\n"
            "Examples: `1d` · `12h` · `30m` · `1d 12h` · `never`"
        )
        return

    try:
        seconds = state.parse_interval(interval_str)
    except ValueError as e:
        await ctx.send(f"❌ {e}")
        return

    label = state.seconds_to_label(seconds)
    state.update(interval_seconds=seconds, interval_label=label)

    if seconds is None:
        msg = "🔕 Invite rotation set to **never**. Invites will only be created manually (`!newvite`)."
    else:
        msg = f"⏱️ Invite rotation set to every **{label}**."

    # If scheduler is running, update the next refresh time
    current = state.get()
    if current["running"]:
        _schedule_next(seconds)
        msg += "\nScheduler is running — new interval is active immediately."

    await ctx.send(msg)


@bot.command(name="invite")
async def cmd_invite(ctx: commands.Context):
    """Show the current invite link."""
    current = state.get()
    url = current.get("invite_url")
    if not url:
        await ctx.send("❌ No invite has been created yet. Use `!start` first.")
        return
    embed = discord.Embed(title="🔗 Current Invite", color=discord.Color.blurple())
    embed.add_field(name="Link", value=url, inline=False)
    if current.get("last_created"):
        embed.set_footer(text=f"Created: {current['last_created'][:19].replace('T', ' ')} UTC")
    await ctx.send(embed=embed)


@bot.command(name="newvite")
@commands.has_permissions(manage_guild=True)
async def cmd_newvite(ctx: commands.Context):
    """Force-create a new invite immediately."""
    channel = bot.get_channel(CHANNEL_ID)
    if channel is None:
        await ctx.send(f"❌ Could not find channel `{CHANNEL_ID}`.")
        return
    invite = await _create_invite(channel)
    current = state.get()
    _schedule_next(current["interval_seconds"])
    await ctx.send(f"✅ New invite created: {invite.url}")


@bot.command(name="status")
async def cmd_status(ctx: commands.Context):
    """Show the current bot and scheduler status."""
    current = state.get()
    embed = discord.Embed(title="📊 Invite Bot Status", color=discord.Color.og_blurple())

    embed.add_field(
        name="Scheduler",
        value="🟢 Running" if current["running"] else "🔴 Stopped",
        inline=True,
    )
    embed.add_field(
        name="Interval",
        value=current["interval_label"],
        inline=True,
    )
    embed.add_field(
        name="Current Invite",
        value=current["invite_url"] or "None",
        inline=False,
    )
    if current.get("last_created"):
        embed.add_field(
            name="Last Created",
            value=current["last_created"][:19].replace("T", " ") + " UTC",
            inline=True,
        )
    if current.get("next_refresh"):
        embed.add_field(
            name="Next Refresh",
            value=current["next_refresh"][:19].replace("T", " ") + " UTC",
            inline=True,
        )
    await ctx.send(embed=embed)


@bot.command(name="help")
async def cmd_help(ctx: commands.Context):
    """Show all available commands."""
    embed = discord.Embed(
        title="📖 InviteBot Commands",
        color=discord.Color.blurple(),
    )
    cmds = [
        ("!start", "Start the automatic invite refresh scheduler"),
        ("!stop", "Stop the scheduler (keeps current invite active)"),
        ("!setinterval <time>", "Set refresh interval — e.g. `1d`, `12h`, `30m`, `never`"),
        ("!newvite", "Force-create a new invite right now"),
        ("!invite", "Show the current invite link"),
        ("!status", "Show scheduler status and timing info"),
    ]
    for name, desc in cmds:
        embed.add_field(name=name, value=desc, inline=False)
    embed.set_footer(text="Redirect page auto-updates whenever a new invite is created.")
    await ctx.send(embed=embed)


# ---------------------------------------------------------------------------
# Error handler
# ---------------------------------------------------------------------------

@bot.event
async def on_command_error(ctx: commands.Context, error):
    if isinstance(error, commands.MissingPermissions):
        await ctx.send("🚫 You need **Manage Server** permission to use that command.")
    elif isinstance(error, commands.CommandNotFound):
        pass  # silently ignore unknown commands
    else:
        log.exception("Unhandled command error", exc_info=error)
        await ctx.send(f"❌ An error occurred: `{error}`")


# ---------------------------------------------------------------------------
# Entry point
# ---------------------------------------------------------------------------

if __name__ == "__main__":
    if not TOKEN:
        raise RuntimeError("DISCORD_TOKEN is not set in .env")
    if not CHANNEL_ID:
        raise RuntimeError("INVITE_CHANNEL_ID is not set in .env")
    bot.run(TOKEN)
