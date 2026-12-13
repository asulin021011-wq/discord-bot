"""
Discord bot — main entry point.

Run it with:   python bot.py

It loads your token from the .env file, loads every cog in the ./cogs
folder, and connects to Discord. See README.md for full setup steps.
"""
from __future__ import annotations

import asyncio
import logging
import os
import sys

import discord
from discord.ext import commands
from dotenv import load_dotenv

# ---------------------------------------------------------------------------
#  Load configuration from the .env file
# ---------------------------------------------------------------------------
load_dotenv()

TOKEN = os.getenv("DISCORD_TOKEN", "").strip()
GUILD_ID_RAW = os.getenv("GUILD_ID", "").strip()
GUILD_ID = int(GUILD_ID_RAW) if GUILD_ID_RAW.isdigit() else None

# ---------------------------------------------------------------------------
#  Logging — prints nicely to the console AND writes to bot.log
# ---------------------------------------------------------------------------
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s  %(levelname)-8s %(name)s: %(message)s",
    datefmt="%Y-%m-%d %H:%M:%S",
    handlers=[
        logging.StreamHandler(),
        logging.FileHandler("bot.log", encoding="utf-8"),
    ],
)
log = logging.getLogger("bot")

# ---------------------------------------------------------------------------
#  Intents — these MUST also be enabled in the Developer Portal (see README):
#    * Server Members Intent  -> for joins/leaves/role changes
#    * Message Content Intent -> for message delete/edit logging
# ---------------------------------------------------------------------------
intents = discord.Intents.default()
intents.members = True
intents.message_content = True
intents.guilds = True


class DiscordBot(commands.Bot):
    def __init__(self) -> None:
        super().__init__(
            command_prefix="!",  # unused (we use slash commands) but required
            intents=intents,
            help_command=None,
        )
        # Make the configured guild id available to every cog.
        self.guild_id: int | None = GUILD_ID

        self._synced = False  # guard so we only sync commands once

    async def setup_hook(self) -> None:
        # Load every cog (feature module) in the ./cogs folder.
        cogs_dir = os.path.join(os.path.dirname(os.path.abspath(__file__)), "cogs")
        for filename in sorted(os.listdir(cogs_dir)):
            if filename.endswith(".py") and not filename.startswith("_"):
                ext = f"cogs.{filename[:-3]}"
                try:
                    await self.load_extension(ext)
                    log.info("Loaded cog: %s", ext)
                except Exception:
                    log.exception("Failed to load cog: %s", ext)
        # NOTE: command syncing happens in on_ready, once we know which
        # servers the bot is actually in.

    async def _sync_commands(self) -> None:
        """Register slash commands.

        If GUILD_ID is set, use that one server. Otherwise, auto-detect every
        server the bot is in. Either way we register per-guild so commands
        appear INSTANTLY, and we clear any stale global commands so they don't
        show up as duplicates later.
        """
        try:
            guild_ids = [self.guild_id] if self.guild_id else [g.id for g in self.guilds]

            if not guild_ids:
                synced = await self.tree.sync()
                log.info("Synced %d slash commands globally (may take ~1h to appear)", len(synced))
                return

            # Copy all commands into each target server (instant availability).
            for gid in guild_ids:
                self.tree.copy_global_to(guild=discord.Object(id=gid))

            # Clear any previously-registered GLOBAL commands to avoid dupes.
            self.tree.clear_commands(guild=None)
            await self.tree.sync()

            for gid in guild_ids:
                synced = await self.tree.sync(guild=discord.Object(id=gid))
                log.info("Synced %d slash commands to server %s (instant)", len(synced), gid)
        except Exception:
            log.exception("Failed to sync slash commands")

    async def on_ready(self) -> None:
        log.info("Logged in as %s (id: %s)", self.user, self.user.id if self.user else "?")
        log.info("Connected to %d server(s): %s", len(self.guilds),
                 ", ".join(f"{g.name} ({g.id})" for g in self.guilds) or "none")
        if not self._synced:
            await self._sync_commands()
            self._synced = True
        await self.change_presence(
            activity=discord.Activity(type=discord.ActivityType.watching, name="over the server")
        )
        print("-" * 60)
        print(f"  {self.user} is online and ready!")
        print("-" * 60)


async def main() -> None:
    if not TOKEN or TOKEN == "paste-your-bot-token-here":
        print("\nERROR: No bot token found.")
        print("  1. Copy  .env.example  to a new file called  .env")
        print("  2. Paste your bot token after  DISCORD_TOKEN=")
        print("  3. Run  python bot.py  again.\n")
        sys.exit(1)

    bot = DiscordBot()
    try:
        await bot.start(TOKEN)
    except discord.LoginFailure:
        print("\nERROR: Discord rejected the token.")
        print("  The token in your .env file is wrong or was reset.")
        print("  Get a fresh one: Developer Portal -> Bot -> Reset Token.\n")
        sys.exit(1)
    except discord.PrivilegedIntentsRequired:
        print("\nERROR: Required privileged intents are not enabled.")
        print("  Go to the Developer Portal -> your app -> Bot, and turn ON:")
        print("    * SERVER MEMBERS INTENT")
        print("    * MESSAGE CONTENT INTENT")
        print("  Then run the bot again.\n")
        sys.exit(1)


if __name__ == "__main__":
    try:
        asyncio.run(main())
    except KeyboardInterrupt:
        print("\nBot stopped.")
