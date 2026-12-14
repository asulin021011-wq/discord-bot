"""
General utility commands and a friendly global error handler for all
slash commands (so "you're missing a permission" shows a clear message
instead of failing silently).

  /ping   -> check the bot is alive and see its latency
  /help   -> list what the bot can do
"""
from __future__ import annotations

import logging

import discord
from discord import app_commands
from discord.ext import commands

import helpers

log = logging.getLogger("bot.general")


class General(commands.Cog):
    def __init__(self, bot: commands.Bot) -> None:
        self.bot = bot
        # Install one error handler for every slash command.
        self._old_error = bot.tree.on_error
        bot.tree.on_error = self._on_app_command_error

    async def cog_unload(self) -> None:
        self.bot.tree.on_error = self._old_error

    async def _on_app_command_error(
        self, interaction: discord.Interaction, error: app_commands.AppCommandError
    ) -> None:
        if isinstance(error, app_commands.MissingPermissions):
            msg = "\N{NO ENTRY} You don't have permission to use that command."
        elif isinstance(error, app_commands.BotMissingPermissions):
            perms = ", ".join(error.missing_permissions)
            msg = f"\N{NO ENTRY} I'm missing the permission(s): **{perms}**."
        elif isinstance(error, app_commands.CommandOnCooldown):
            msg = f"\N{STOPWATCH} Slow down — try again in {error.retry_after:.0f}s."
        else:
            msg = "\N{CROSS MARK} Something went wrong running that command."
            log.exception("Unhandled app command error", exc_info=error)

        try:
            if interaction.response.is_done():
                await interaction.followup.send(msg, ephemeral=True)
            else:
                await interaction.response.send_message(msg, ephemeral=True)
        except discord.HTTPException:
            pass

    @app_commands.command(name="ping", description="Check that the bot is online.")
    async def ping(self, interaction: discord.Interaction) -> None:
        latency = round(self.bot.latency * 1000)
        await interaction.response.send_message(f"\N{TABLE TENNIS PADDLE AND BALL} Pong! `{latency}ms`", ephemeral=True)

    @app_commands.command(name="help", description="Show what this bot can do.")
    async def help(self, interaction: discord.Interaction) -> None:
        embed = helpers.make_embed(
            "\N{ROBOT FACE} Bot Commands",
            "Here's everything I can do. Most moderation commands require the "
            "matching Discord permission.",
            color=helpers.COLOR_BLURPLE,
        )
        embed.add_field(
            name="\N{ADMISSION TICKETS} Tickets",
            value="`/ticket-panel` — post the ticket panel (admin)\n"
                  "`/forceclose` — close the current ticket instantly",
            inline=False,
        )
        embed.add_field(
            name="\N{WHITE HEAVY CHECK MARK} Verification",
            value="`/verify-panel` — post the verify panel (admin)",
            inline=False,
        )
        embed.add_field(
            name="\N{SHIELD} Moderation",
            value=(
                "`/ban` `/kick` `/timeout` `/untimeout`\n"
                "`/warn` `/warnings` `/clearwarnings`\n"
                "`/purge` `/slowmode`"
            ),
            inline=False,
        )
        embed.add_field(
            name="\N{GEAR} Setup (admin)",
            value=(
                "`/config show` — view settings\n"
                "`/config staff-role` `/config log-channel`\n"
                "`/config ticket-category` `/config welcome-channel`\n"
                "`/config verified-role` `/config logo`\n"
                "`/config reset` — clear a setting\n"
                "`/welcome-test` — preview the welcome message"
            ),
            inline=False,
        )
        embed.add_field(
            name="\N{WRENCH} Utility",
            value="`/ping` — check I'm online\n`/help` — this message",
            inline=False,
        )
        await interaction.response.send_message(embed=embed, ephemeral=True)


async def setup(bot: commands.Bot) -> None:
    await bot.add_cog(General(bot))
