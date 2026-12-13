"""
Moderation slash commands (all permission-gated and logged):

  /ban      <member> [reason] [delete_days]
  /kick     <member> [reason]
  /timeout  <member> <minutes> [reason]
  /untimeout <member>
  /warn     <member> <reason>
  /warnings <member>              -> list a member's warnings
  /clearwarnings <member>         -> remove all of a member's warnings
  /purge    <amount> [member]     -> bulk-delete recent messages
  /slowmode <seconds>             -> set channel slowmode
"""
from __future__ import annotations

import datetime
import logging

import discord
from discord import app_commands
from discord.ext import commands

import helpers
import storage

log = logging.getLogger("bot.moderation")


async def _mod_log(
    guild: discord.Guild, action: str, target: discord.abc.User,
    moderator: discord.abc.User, reason: str, color: int, extra: str = "",
) -> None:
    desc = (
        f"**Member:** {target.mention} (`{target}`)\n"
        f"**Moderator:** {moderator.mention}\n"
        f"**Reason:** {reason}"
    )
    if extra:
        desc += f"\n{extra}"
    embed = helpers.make_embed(action, desc, color=color)
    embed.set_author(name=str(target), icon_url=target.display_avatar.url)
    await helpers.send_log(guild, embed)


class Moderation(commands.Cog):
    def __init__(self, bot: commands.Bot) -> None:
        self.bot = bot

    # ----- /ban ------------------------------------------------------------
    @app_commands.command(name="ban", description="Ban a member from the server.")
    @app_commands.describe(
        member="The member to ban",
        reason="Why they are being banned",
        delete_days="Days of their recent messages to delete (0-7)",
    )
    @app_commands.checks.has_permissions(ban_members=True)
    async def ban(
        self, interaction: discord.Interaction, member: discord.Member,
        reason: str = "No reason provided", delete_days: app_commands.Range[int, 0, 7] = 0,
    ) -> None:
        if not await self._can_act(interaction, member):
            return
        try:
            await member.ban(reason=f"{interaction.user}: {reason}", delete_message_days=delete_days)
        except discord.Forbidden:
            await interaction.response.send_message(
                "I don't have permission to ban that member.", ephemeral=True
            )
            return
        await interaction.response.send_message(
            f"\N{HAMMER} Banned **{member}**. Reason: {reason}"
        )
        await _mod_log(interaction.guild, "Member Banned", member, interaction.user, reason, helpers.COLOR_RED)

    # ----- /kick -----------------------------------------------------------
    @app_commands.command(name="kick", description="Kick a member from the server.")
    @app_commands.describe(member="The member to kick", reason="Why they are being kicked")
    @app_commands.checks.has_permissions(kick_members=True)
    async def kick(
        self, interaction: discord.Interaction, member: discord.Member,
        reason: str = "No reason provided",
    ) -> None:
        if not await self._can_act(interaction, member):
            return
        try:
            await member.kick(reason=f"{interaction.user}: {reason}")
        except discord.Forbidden:
            await interaction.response.send_message(
                "I don't have permission to kick that member.", ephemeral=True
            )
            return
        await interaction.response.send_message(f"\N{WOMANS BOOTS} Kicked **{member}**. Reason: {reason}")
        await _mod_log(interaction.guild, "Member Kicked", member, interaction.user, reason, helpers.COLOR_RED)

    # ----- /timeout --------------------------------------------------------
    @app_commands.command(name="timeout", description="Temporarily mute (time out) a member.")
    @app_commands.describe(
        member="The member to time out",
        minutes="How many minutes (max 40320 = 28 days)",
        reason="Why they are being timed out",
    )
    @app_commands.checks.has_permissions(moderate_members=True)
    async def timeout(
        self, interaction: discord.Interaction, member: discord.Member,
        minutes: app_commands.Range[int, 1, 40320], reason: str = "No reason provided",
    ) -> None:
        if not await self._can_act(interaction, member):
            return
        until = discord.utils.utcnow() + datetime.timedelta(minutes=minutes)
        try:
            await member.timeout(until, reason=f"{interaction.user}: {reason}")
        except discord.Forbidden:
            await interaction.response.send_message(
                "I don't have permission to time out that member.", ephemeral=True
            )
            return
        await interaction.response.send_message(
            f"\N{SPEAKER WITH CANCELLATION STROKE} Timed out **{member}** for {minutes} minute(s). Reason: {reason}"
        )
        await _mod_log(
            interaction.guild, "Member Timed Out", member, interaction.user, reason,
            helpers.COLOR_YELLOW, extra=f"**Duration:** {minutes} minute(s)",
        )

    # ----- /untimeout ------------------------------------------------------
    @app_commands.command(name="untimeout", description="Remove a member's timeout.")
    @app_commands.describe(member="The member to un-timeout")
    @app_commands.checks.has_permissions(moderate_members=True)
    async def untimeout(self, interaction: discord.Interaction, member: discord.Member) -> None:
        try:
            await member.timeout(None, reason=f"Timeout removed by {interaction.user}")
        except discord.Forbidden:
            await interaction.response.send_message(
                "I don't have permission to do that.", ephemeral=True
            )
            return
        await interaction.response.send_message(f"\N{SPEAKER} Removed timeout from **{member}**.")
        await _mod_log(
            interaction.guild, "Timeout Removed", member, interaction.user, "—", helpers.COLOR_GREEN
        )

    # ----- /warn -----------------------------------------------------------
    @app_commands.command(name="warn", description="Warn a member (saved permanently).")
    @app_commands.describe(member="The member to warn", reason="Why they are being warned")
    @app_commands.checks.has_permissions(moderate_members=True)
    async def warn(
        self, interaction: discord.Interaction, member: discord.Member, reason: str,
    ) -> None:
        if not await self._can_act(interaction, member):
            return
        record = {
            "reason": reason,
            "moderator_id": interaction.user.id,
            "moderator": str(interaction.user),
            "timestamp": discord.utils.utcnow().isoformat(),
        }
        total = storage.add_warning(interaction.guild.id, member.id, record)
        await interaction.response.send_message(
            f"\N{WARNING SIGN} Warned **{member}**. They now have **{total}** warning(s). Reason: {reason}"
        )
        # Try to DM the member (ignore if their DMs are closed).
        try:
            await member.send(
                f"You have been warned in **{interaction.guild.name}**.\n"
                f"Reason: {reason}\nYou now have {total} warning(s)."
            )
        except discord.Forbidden:
            pass
        await _mod_log(
            interaction.guild, "Member Warned", member, interaction.user, reason,
            helpers.COLOR_YELLOW, extra=f"**Total warnings:** {total}",
        )

    # ----- /warnings -------------------------------------------------------
    @app_commands.command(name="warnings", description="Show a member's warnings.")
    @app_commands.describe(member="The member to look up")
    @app_commands.checks.has_permissions(moderate_members=True)
    async def warnings(self, interaction: discord.Interaction, member: discord.Member) -> None:
        records = storage.get_warnings(interaction.guild.id, member.id)
        if not records:
            await interaction.response.send_message(
                f"**{member}** has no warnings. \N{WHITE HEAVY CHECK MARK}", ephemeral=True
            )
            return
        embed = helpers.make_embed(
            f"Warnings for {member}", f"Total: **{len(records)}**", color=helpers.COLOR_YELLOW
        )
        for i, rec in enumerate(records[-25:], start=1):  # embeds allow max 25 fields
            ts = rec.get("timestamp", "")[:10]
            embed.add_field(
                name=f"#{i} — {ts}",
                value=f"**Reason:** {rec.get('reason', '?')}\n**By:** {rec.get('moderator', '?')}",
                inline=False,
            )
        await interaction.response.send_message(embed=embed, ephemeral=True)

    # ----- /clearwarnings --------------------------------------------------
    @app_commands.command(name="clearwarnings", description="Remove all of a member's warnings.")
    @app_commands.describe(member="The member whose warnings to clear")
    @app_commands.checks.has_permissions(moderate_members=True)
    async def clearwarnings(self, interaction: discord.Interaction, member: discord.Member) -> None:
        removed = storage.clear_warnings(interaction.guild.id, member.id)
        await interaction.response.send_message(
            f"Cleared **{removed}** warning(s) from **{member}**."
        )
        if removed:
            await _mod_log(
                interaction.guild, "Warnings Cleared", member, interaction.user,
                f"{removed} warning(s) removed", helpers.COLOR_GREEN,
            )

    # ----- /purge ----------------------------------------------------------
    @app_commands.command(name="purge", description="Bulk-delete recent messages in this channel.")
    @app_commands.describe(
        amount="How many messages to delete (1-100)",
        member="Optional: only delete messages from this member",
    )
    @app_commands.checks.has_permissions(manage_messages=True)
    async def purge(
        self, interaction: discord.Interaction,
        amount: app_commands.Range[int, 1, 100], member: discord.Member | None = None,
    ) -> None:
        channel = interaction.channel
        if not isinstance(channel, discord.TextChannel):
            await interaction.response.send_message("This only works in text channels.", ephemeral=True)
            return
        await interaction.response.defer(ephemeral=True)
        check = (lambda m: m.author.id == member.id) if member else None
        try:
            deleted = await channel.purge(limit=amount, check=check)
        except discord.Forbidden:
            await interaction.followup.send(
                "I need the **Manage Messages** permission to do that.", ephemeral=True
            )
            return
        who = f" from {member.mention}" if member else ""
        await interaction.followup.send(f"\N{WASTEBASKET} Deleted **{len(deleted)}** message(s){who}.", ephemeral=True)
        embed = helpers.make_embed(
            "Messages Purged",
            f"**Count:** {len(deleted)}\n**Channel:** {channel.mention}\n"
            f"**Moderator:** {interaction.user.mention}" + (f"\n**Target:** {member.mention}" if member else ""),
            color=helpers.COLOR_GREY,
        )
        await helpers.send_log(interaction.guild, embed)

    # ----- /slowmode -------------------------------------------------------
    @app_commands.command(name="slowmode", description="Set this channel's slowmode delay.")
    @app_commands.describe(seconds="Seconds between messages (0 to turn off, max 21600)")
    @app_commands.checks.has_permissions(manage_channels=True)
    async def slowmode(
        self, interaction: discord.Interaction, seconds: app_commands.Range[int, 0, 21600],
    ) -> None:
        channel = interaction.channel
        if not isinstance(channel, discord.TextChannel):
            await interaction.response.send_message("This only works in text channels.", ephemeral=True)
            return
        try:
            await channel.edit(slowmode_delay=seconds)
        except discord.Forbidden:
            await interaction.response.send_message(
                "I need the **Manage Channels** permission to do that.", ephemeral=True
            )
            return
        if seconds == 0:
            await interaction.response.send_message("\N{STOPWATCH} Slowmode turned **off**.")
        else:
            await interaction.response.send_message(f"\N{STOPWATCH} Slowmode set to **{seconds}s**.")
        embed = helpers.make_embed(
            "Slowmode Changed",
            f"**Channel:** {channel.mention}\n**Delay:** {seconds}s\n"
            f"**Moderator:** {interaction.user.mention}",
            color=helpers.COLOR_GREY,
        )
        await helpers.send_log(interaction.guild, embed)

    # ----- shared safety check --------------------------------------------
    async def _can_act(self, interaction: discord.Interaction, member: discord.Member) -> bool:
        """Block acting on yourself, the bot, the owner, or someone higher/equal."""
        actor = interaction.user
        if member.id == actor.id:
            await interaction.response.send_message("You can't use that on yourself.", ephemeral=True)
            return False
        if member.id == self.bot.user.id:
            await interaction.response.send_message("I'd rather not do that to myself.", ephemeral=True)
            return False
        if member.id == interaction.guild.owner_id:
            await interaction.response.send_message("You can't moderate the server owner.", ephemeral=True)
            return False
        if isinstance(actor, discord.Member) and member.top_role >= actor.top_role and actor.id != interaction.guild.owner_id:
            await interaction.response.send_message(
                "You can't moderate someone with an equal or higher role.", ephemeral=True
            )
            return False
        if member.top_role >= interaction.guild.me.top_role:
            await interaction.response.send_message(
                "I can't moderate that member — their role is higher than mine. "
                "Move my role up in Server Settings.", ephemeral=True
            )
            return False
        return True


async def setup(bot: commands.Bot) -> None:
    await bot.add_cog(Moderation(bot))
