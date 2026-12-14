"""
In-server configuration via slash commands (admin only).

These let an admin set the bot up entirely from inside Discord — no need to
edit files or restart. Values are saved to data/settings.json and override
anything in the .env file.

  /config show                         -> show current settings
  /config staff-role    <role>         -> who counts as staff
  /config log-channel   <channel>      -> where logs are posted
  /config ticket-category <category>   -> where tickets are created
  /config welcome-channel <channel>    -> where welcome/leave go
  /config reset         <setting>      -> clear one setting
"""
from __future__ import annotations

import logging
from typing import Literal

import discord
from discord import app_commands
from discord.ext import commands

import helpers
import storage

log = logging.getLogger("bot.config")


class ConfigCog(commands.Cog):
    def __init__(self, bot: commands.Bot) -> None:
        self.bot = bot

    config = app_commands.Group(
        name="config",
        description="Configure the bot (admin only).",
        default_permissions=discord.Permissions(administrator=True),
    )

    @config.command(name="show", description="Show the current bot settings.")
    async def show(self, interaction: discord.Interaction) -> None:
        guild = interaction.guild

        def fmt(cid: int | None, kind: str) -> str:
            if cid is None:
                return "*(not set)*"
            if kind == "role":
                role = guild.get_role(cid)
                return role.mention if role else f"`{cid}` *(not found)*"
            ch = guild.get_channel(cid)
            return ch.mention if ch else f"`{cid}` *(not found)*"

        embed = helpers.make_embed("Bot Configuration", color=helpers.COLOR_BLURPLE)
        embed.add_field(name="Staff role", value=fmt(helpers.staff_role_id(), "role"), inline=False)
        embed.add_field(name="Log channel", value=fmt(helpers.log_channel_id(), "channel"), inline=False)
        embed.add_field(name="Ticket category", value=fmt(helpers.ticket_category_id(), "channel"), inline=False)
        embed.add_field(name="Ticket-log channel", value=fmt(storage.get_setting("ticket_log_channel_id"), "channel"), inline=False)
        embed.add_field(name="Welcome channel", value=fmt(helpers.welcome_channel_id(), "channel"), inline=False)
        embed.add_field(name="Verified role", value=fmt(helpers.verified_role_id(), "role"), inline=False)
        logo = storage.get_setting_str("logo_url")
        embed.add_field(name="Logo", value=(logo or "*(server icon)*"), inline=False)
        embed.set_footer(text="Set values with the other /config commands.")
        await interaction.response.send_message(embed=embed, ephemeral=True)

    @config.command(name="staff-role", description="Set the staff role.")
    @app_commands.describe(role="The role that counts as staff")
    async def staff_role(self, interaction: discord.Interaction, role: discord.Role) -> None:
        storage.set_setting("staff_role_id", role.id)
        await interaction.response.send_message(f"\N{WHITE HEAVY CHECK MARK} Staff role set to {role.mention}.", ephemeral=True)

    @config.command(name="log-channel", description="Set the log channel.")
    @app_commands.describe(channel="The channel where logs will be posted")
    async def log_channel(self, interaction: discord.Interaction, channel: discord.TextChannel) -> None:
        storage.set_setting("log_channel_id", channel.id)
        await interaction.response.send_message(f"\N{WHITE HEAVY CHECK MARK} Log channel set to {channel.mention}.", ephemeral=True)
        await channel.send(embed=helpers.make_embed(
            "Log channel configured", "This channel will now receive server logs.", color=helpers.COLOR_GREEN
        ))

    @config.command(name="ticket-log-channel", description="Set a separate channel for ticket logs & transcripts.")
    @app_commands.describe(channel="The channel for ticket open/claim/close logs and transcripts")
    async def ticket_log_channel(self, interaction: discord.Interaction, channel: discord.TextChannel) -> None:
        storage.set_setting("ticket_log_channel_id", channel.id)
        await interaction.response.send_message(f"\N{WHITE HEAVY CHECK MARK} Ticket-log channel set to {channel.mention}.", ephemeral=True)
        await channel.send(embed=helpers.make_embed(
            "Ticket-log channel configured", "This channel will now receive ticket logs and transcripts.",
            color=helpers.COLOR_GREEN,
        ))

    @config.command(name="ticket-category", description="Set the category new tickets are created under.")
    @app_commands.describe(category="The category for ticket channels")
    async def ticket_category(self, interaction: discord.Interaction, category: discord.CategoryChannel) -> None:
        storage.set_setting("ticket_category_id", category.id)
        await interaction.response.send_message(f"\N{WHITE HEAVY CHECK MARK} Ticket category set to **{category.name}**.", ephemeral=True)

    @config.command(name="welcome-channel", description="Set the welcome / goodbye channel.")
    @app_commands.describe(channel="The channel for welcome and leave messages")
    async def welcome_channel(self, interaction: discord.Interaction, channel: discord.TextChannel) -> None:
        storage.set_setting("welcome_channel_id", channel.id)
        await interaction.response.send_message(f"\N{WHITE HEAVY CHECK MARK} Welcome channel set to {channel.mention}.", ephemeral=True)

    @config.command(name="verified-role", description="Set the role given when a member verifies.")
    @app_commands.describe(role="The role members receive after clicking Verify")
    async def verified_role(self, interaction: discord.Interaction, role: discord.Role) -> None:
        storage.set_setting("verified_role_id", role.id)
        await interaction.response.send_message(f"\N{WHITE HEAVY CHECK MARK} Verified role set to {role.mention}.", ephemeral=True)

    @config.command(name="logo", description="Set a logo image URL used in embeds (blank = server icon).")
    @app_commands.describe(url="Direct image URL (https://...png/jpg). Leave empty to use the server icon.")
    async def logo(self, interaction: discord.Interaction, url: str = "") -> None:
        url = url.strip()
        if url and not url.lower().startswith("https://"):
            await interaction.response.send_message(
                "\N{NO ENTRY} Please give a direct image URL starting with `https://`.", ephemeral=True
            )
            return
        storage.set_setting_str("logo_url", url or None)
        if url:
            embed = helpers.make_embed("Logo updated", "This image will now appear in embeds.", color=helpers.COLOR_GREEN)
            embed.set_thumbnail(url=url)
            await interaction.response.send_message(embed=embed, ephemeral=True)
        else:
            await interaction.response.send_message(
                "\N{WHITE HEAVY CHECK MARK} Logo cleared — embeds will use the server icon.", ephemeral=True
            )

    @config.command(name="reset", description="Clear one setting.")
    @app_commands.describe(setting="Which setting to clear")
    async def reset(
        self, interaction: discord.Interaction,
        setting: Literal["staff-role", "log-channel", "ticket-category", "ticket-log-channel", "welcome-channel", "verified-role", "logo"],
    ) -> None:
        key_map = {
            "staff-role": "staff_role_id",
            "log-channel": "log_channel_id",
            "ticket-category": "ticket_category_id",
            "ticket-log-channel": "ticket_log_channel_id",
            "welcome-channel": "welcome_channel_id",
            "verified-role": "verified_role_id",
            "logo": "logo_url",
        }
        if setting == "logo":
            storage.set_setting_str("logo_url", None)
        else:
            storage.set_setting(key_map[setting], None)
        await interaction.response.send_message(f"\N{WHITE HEAVY CHECK MARK} Cleared **{setting}**.", ephemeral=True)


async def setup(bot: commands.Bot) -> None:
    await bot.add_cog(ConfigCog(bot))
