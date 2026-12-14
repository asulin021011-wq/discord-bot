"""
Welcome and goodbye messages.

Posts a nice embed in the configured welcome channel when a member joins
or leaves. Set the channel with  /config welcome-channel  (or
WELCOME_CHANNEL_ID in .env).

Admins can preview the welcome message with  /welcome-test .
"""
from __future__ import annotations

import logging

import discord
from discord import app_commands
from discord.ext import commands

import helpers

log = logging.getLogger("bot.welcome")


def _welcome_embed(member: discord.Member) -> discord.Embed:
    embed = helpers.make_embed(
        f"\N{WAVING HAND SIGN} Welcome to {member.guild.name}!",
        f"Hey {member.mention}, glad to have you here!\n"
        f"You're member **#{member.guild.member_count}**.\n\n"
        "Take a moment to read the rules and introduce yourself.",
        color=helpers.COLOR_GREEN,
    )
    embed.set_thumbnail(url=member.display_avatar.url)
    helpers.brand(embed, member.guild, big=True)  # logo as the large image
    return embed


def _goodbye_embed(member: discord.Member) -> discord.Embed:
    embed = helpers.make_embed(
        "\N{WAVING HAND SIGN} Goodbye",
        f"**{member}** has left the server.\n"
        f"We're now **{member.guild.member_count}** members.",
        color=helpers.COLOR_RED,
    )
    embed.set_thumbnail(url=member.display_avatar.url)
    if (url := helpers.logo_url(member.guild)):
        embed.set_footer(text=member.guild.name, icon_url=url)
    return embed


class Welcome(commands.Cog):
    def __init__(self, bot: commands.Bot) -> None:
        self.bot = bot

    def _channel(self, guild: discord.Guild) -> discord.TextChannel | None:
        cid = helpers.welcome_channel_id()
        if cid is None:
            return None
        ch = guild.get_channel(cid)
        return ch if isinstance(ch, discord.TextChannel) else None

    @commands.Cog.listener()
    async def on_member_join(self, member: discord.Member) -> None:
        channel = self._channel(member.guild)
        if channel is not None:
            try:
                await channel.send(embed=_welcome_embed(member))
            except discord.Forbidden:
                pass

    @commands.Cog.listener()
    async def on_member_remove(self, member: discord.Member) -> None:
        channel = self._channel(member.guild)
        if channel is not None:
            try:
                await channel.send(embed=_goodbye_embed(member))
            except discord.Forbidden:
                pass

    @app_commands.command(name="welcome-test", description="Preview the welcome message (admin only).")
    @app_commands.checks.has_permissions(administrator=True)
    async def welcome_test(self, interaction: discord.Interaction) -> None:
        member = interaction.user
        if not isinstance(member, discord.Member):
            await interaction.response.send_message("This only works in a server.", ephemeral=True)
            return
        await interaction.response.send_message(embed=_welcome_embed(member), ephemeral=True)


async def setup(bot: commands.Bot) -> None:
    await bot.add_cog(Welcome(bot))
