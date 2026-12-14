"""
Verification system.

  /verify-panel  (admin) posts an embed (branded with your logo) and a
  "Verify" button. When a member clicks it, they get the configured
  "verified" role — a common way to gate a server behind one click so bots
  and raiders can't reach the real channels.

Set the role first with  /config verified-role @Role  (or VERIFIED_ROLE_ID
in .env). The button is persistent (keeps working after a restart).
"""
from __future__ import annotations

import logging

import discord
from discord import app_commands
from discord.ext import commands

import helpers

log = logging.getLogger("bot.verify")


class VerifyView(discord.ui.View):
    """The panel with the 'Verify' button (lives forever)."""

    def __init__(self) -> None:
        super().__init__(timeout=None)

    @discord.ui.button(
        label="אימות",
        style=discord.ButtonStyle.success,
        emoji="\N{WHITE HEAVY CHECK MARK}",
        custom_id="verify:button",
    )
    async def verify(self, interaction: discord.Interaction, button: discord.ui.Button) -> None:
        guild = interaction.guild
        member = interaction.user
        if guild is None or not isinstance(member, discord.Member):
            await interaction.response.send_message("אפשר להשתמש בזה רק בתוך שרת.", ephemeral=True)
            return

        role_id = helpers.verified_role_id()
        if role_id is None:
            await interaction.response.send_message(
                "\N{WARNING SIGN} רול האימות עדיין לא הוגדר. מנהל צריך להריץ "
                "`/config verified-role`.",
                ephemeral=True,
            )
            return
        role = guild.get_role(role_id)
        if role is None:
            await interaction.response.send_message(
                "\N{WARNING SIGN} רול האימות המוגדר לא נמצא. מנהל צריך לעדכן אותו.",
                ephemeral=True,
            )
            return

        if role in member.roles:
            await interaction.response.send_message("כבר עברת אימות \N{WHITE HEAVY CHECK MARK}", ephemeral=True)
            return

        try:
            await member.add_roles(role, reason="Verified via verify panel")
        except discord.Forbidden:
            await interaction.response.send_message(
                "\N{NO ENTRY} אין לי הרשאה לתת את הרול. ודאו שיש לי **Manage Roles** "
                "ושהרול שלי נמצא מעל רול האימות.",
                ephemeral=True,
            )
            return

        await interaction.response.send_message(
            f"עברת אימות בהצלחה! קיבלת את הרול {role.mention} \N{PARTY POPPER}", ephemeral=True
        )

        embed = helpers.make_embed(
            "Member Verified",
            f"**Member:** {member.mention} (`{member.id}`)\n**Role:** {role.mention}",
            color=helpers.COLOR_GREEN,
        )
        embed.set_author(name=str(member), icon_url=member.display_avatar.url)
        await helpers.send_log(guild, embed)


class Verify(commands.Cog):
    def __init__(self, bot: commands.Bot) -> None:
        self.bot = bot

    async def cog_load(self) -> None:
        self.bot.add_view(VerifyView())

    @app_commands.command(
        name="verify-panel",
        description="פרסום פאנל אימות עם כפתור (אדמין בלבד).",
    )
    @app_commands.checks.has_permissions(administrator=True)
    async def verify_panel(self, interaction: discord.Interaction) -> None:
        embed = helpers.make_embed(
            "\N{WHITE HEAVY CHECK MARK} אימות",
            "ברוכים הבאים! לחצו על הכפתור למטה כדי לעבור אימות ולקבל גישה לשרת.\n\n"
            "Click the button below to verify and unlock the server.",
            color=helpers.COLOR_GREEN,
        )
        helpers.brand(embed, interaction.guild, big=True)
        try:
            await interaction.channel.send(embed=embed, view=VerifyView())
        except discord.Forbidden:
            await interaction.response.send_message(
                "\N{NO ENTRY} אין לי הרשאה לשלוח הודעות בערוץ הזה.", ephemeral=True
            )
            return
        await interaction.response.send_message("פאנל האימות פורסם \N{WHITE HEAVY CHECK MARK}", ephemeral=True)


async def setup(bot: commands.Bot) -> None:
    await bot.add_cog(Verify(bot))
