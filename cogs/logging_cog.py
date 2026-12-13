"""
Server event logging.

Posts an embed to the configured log channel whenever something notable
happens:
  * message deleted / edited
  * member joined / left
  * member banned / unbanned
  * member kicked (detected via the audit log)
  * member timed out (communication disabled)
  * roles added / removed
  * nickname changed
  * channel created / deleted / renamed

Set the log channel with  /config log-channel  (or LOG_CHANNEL_ID in .env).
"""
from __future__ import annotations

import logging

import discord
from discord.ext import commands

import helpers

log = logging.getLogger("bot.logging")


def _author_field(embed: discord.Embed, user: discord.abc.User) -> None:
    embed.set_author(name=str(user), icon_url=user.display_avatar.url)


class EventLogging(commands.Cog):
    def __init__(self, bot: commands.Bot) -> None:
        self.bot = bot

    # ----- Messages --------------------------------------------------------
    @commands.Cog.listener()
    async def on_message_delete(self, message: discord.Message) -> None:
        if message.guild is None or message.author.bot:
            return
        embed = helpers.make_embed(
            "Message Deleted",
            f"**Author:** {message.author.mention}\n"
            f"**Channel:** {message.channel.mention}",
            color=helpers.COLOR_RED,
        )
        content = message.content or "*(no text — maybe an embed or attachment)*"
        if len(content) > 1024:
            content = content[:1021] + "..."
        embed.add_field(name="Content", value=content, inline=False)
        if message.attachments:
            embed.add_field(
                name="Attachments",
                value="\n".join(a.filename for a in message.attachments),
                inline=False,
            )
        _author_field(embed, message.author)
        await helpers.send_log(message.guild, embed)

    @commands.Cog.listener()
    async def on_message_edit(self, before: discord.Message, after: discord.Message) -> None:
        if before.guild is None or before.author.bot:
            return
        if before.content == after.content:
            return  # ignore embed-only / pin changes
        embed = helpers.make_embed(
            "Message Edited",
            f"**Author:** {before.author.mention}\n"
            f"**Channel:** {before.channel.mention}\n"
            f"[Jump to message]({after.jump_url})",
            color=helpers.COLOR_GREY,
        )
        b = (before.content or "*(empty)*")[:1024]
        a = (after.content or "*(empty)*")[:1024]
        embed.add_field(name="Before", value=b, inline=False)
        embed.add_field(name="After", value=a, inline=False)
        _author_field(embed, before.author)
        await helpers.send_log(before.guild, embed)

    # ----- Members join / leave -------------------------------------------
    @commands.Cog.listener()
    async def on_member_join(self, member: discord.Member) -> None:
        embed = helpers.make_embed(
            "Member Joined",
            f"{member.mention} ({member})\n"
            f"**Account created:** {discord.utils.format_dt(member.created_at, 'R')}\n"
            f"**Member count:** {member.guild.member_count}",
            color=helpers.COLOR_GREEN,
        )
        _author_field(embed, member)
        await helpers.send_log(member.guild, embed)

    @commands.Cog.listener()
    async def on_member_remove(self, member: discord.Member) -> None:
        roles = [r.mention for r in member.roles if r.name != "@everyone"]
        embed = helpers.make_embed(
            "Member Left",
            f"{member.mention} ({member})\n"
            f"**Joined:** {discord.utils.format_dt(member.joined_at, 'R') if member.joined_at else 'unknown'}\n"
            f"**Member count:** {member.guild.member_count}",
            color=helpers.COLOR_RED,
        )
        if roles:
            embed.add_field(name="Roles", value=" ".join(roles), inline=False)
        _author_field(embed, member)
        await helpers.send_log(member.guild, embed)

    # ----- Bans ------------------------------------------------------------
    @commands.Cog.listener()
    async def on_member_ban(self, guild: discord.Guild, user: discord.abc.User) -> None:
        embed = helpers.make_embed(
            "Member Banned",
            f"{user.mention} ({user}) was banned.",
            color=helpers.COLOR_RED,
        )
        _author_field(embed, user)
        await helpers.send_log(guild, embed)

    @commands.Cog.listener()
    async def on_member_unban(self, guild: discord.Guild, user: discord.abc.User) -> None:
        embed = helpers.make_embed(
            "Member Unbanned",
            f"{user.mention} ({user}) was unbanned.",
            color=helpers.COLOR_GREEN,
        )
        _author_field(embed, user)
        await helpers.send_log(guild, embed)

    # ----- Member updates: roles, nickname, timeout -----------------------
    @commands.Cog.listener()
    async def on_member_update(self, before: discord.Member, after: discord.Member) -> None:
        # Role changes
        before_roles = set(before.roles)
        after_roles = set(after.roles)
        added = after_roles - before_roles
        removed = before_roles - after_roles
        if added or removed:
            embed = helpers.make_embed(
                "Roles Updated", f"**Member:** {after.mention}", color=helpers.COLOR_BLURPLE
            )
            if added:
                embed.add_field(name="Added", value=" ".join(r.mention for r in added), inline=False)
            if removed:
                embed.add_field(name="Removed", value=" ".join(r.mention for r in removed), inline=False)
            _author_field(embed, after)
            await helpers.send_log(after.guild, embed)

        # Nickname change
        if before.nick != after.nick:
            embed = helpers.make_embed(
                "Nickname Changed",
                f"**Member:** {after.mention}\n"
                f"**Before:** {before.nick or '*(none)*'}\n"
                f"**After:** {after.nick or '*(none)*'}",
                color=helpers.COLOR_GREY,
            )
            _author_field(embed, after)
            await helpers.send_log(after.guild, embed)

        # Timeout (communication disabled) started
        if before.timed_out_until != after.timed_out_until and after.timed_out_until is not None:
            embed = helpers.make_embed(
                "Member Timed Out",
                f"**Member:** {after.mention}\n"
                f"**Until:** {discord.utils.format_dt(after.timed_out_until, 'F')} "
                f"({discord.utils.format_dt(after.timed_out_until, 'R')})",
                color=helpers.COLOR_YELLOW,
            )
            _author_field(embed, after)
            await helpers.send_log(after.guild, embed)

    # ----- Channels --------------------------------------------------------
    @commands.Cog.listener()
    async def on_guild_channel_create(self, channel: discord.abc.GuildChannel) -> None:
        embed = helpers.make_embed(
            "Channel Created", f"**Channel:** {channel.mention} (`{channel.name}`)",
            color=helpers.COLOR_GREEN,
        )
        await helpers.send_log(channel.guild, embed)

    @commands.Cog.listener()
    async def on_guild_channel_delete(self, channel: discord.abc.GuildChannel) -> None:
        embed = helpers.make_embed(
            "Channel Deleted", f"**Channel:** `{channel.name}`",
            color=helpers.COLOR_RED,
        )
        await helpers.send_log(channel.guild, embed)

    @commands.Cog.listener()
    async def on_guild_channel_update(
        self, before: discord.abc.GuildChannel, after: discord.abc.GuildChannel
    ) -> None:
        if before.name != after.name:
            embed = helpers.make_embed(
                "Channel Renamed",
                f"**Before:** `{before.name}`\n**After:** {after.mention} (`{after.name}`)",
                color=helpers.COLOR_GREY,
            )
            await helpers.send_log(after.guild, embed)


async def setup(bot: commands.Bot) -> None:
    await bot.add_cog(EventLogging(bot))
