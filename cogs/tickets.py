"""
Ticket system (with reason + description, claim + close).

  /ticket-panel  (admin) posts a Hebrew panel with a dropdown of reasons.
  A member picks a reason (שאלה / קנייה / ...) -> a popup form asks for a
  short description -> a private ticket channel opens that only the member
  and staff can see. Inside each ticket:
     ✋ תפוס טיקט  -> a staff member claims it; shows who claimed it
     🔒 סגור טיקט  -> saves a transcript, logs it, and deletes the channel

The dropdown and buttons are "persistent" — they keep working after the
bot restarts.

-------------------------------------------------------------------------
To change the list of reasons, edit REASONS below.
-------------------------------------------------------------------------
"""
from __future__ import annotations

import asyncio
import io
import logging

import discord
from discord import app_commands
from discord.ext import commands

import helpers
import storage

log = logging.getLogger("bot.tickets")

TICKET_TOPIC_PREFIX = "ticket-owner:"  # we store the opener's id in the topic
CLAIM_FIELD = "נתפס על ידי"            # embed field name used to mark a claim

# When someone clicks "סגור טיקט", the bot waits this many seconds before
# actually closing. If any (human) message is sent during the countdown, the
# close is cancelled and the ticket stays open. Set to 0 to close instantly.
CLOSE_COUNTDOWN_SECONDS = 10

# --- The reasons shown in the dropdown. Edit freely. ----------------------
REASONS = [
    {"label": "שאלה",  "emoji": "\N{BLACK QUESTION MARK ORNAMENT}", "description": "שאלה כללית"},
    {"label": "קנייה", "emoji": "\N{SHOPPING TROLLEY}",             "description": "רכישה או הזמנה"},
    {"label": "תמיכה", "emoji": "\N{HAMMER AND WRENCH}",            "description": "בעיה או תקלה"},
    {"label": "אחר",   "emoji": "\N{PUSHPIN}",                      "description": "נושא אחר"},
]


# ---------------------------------------------------------------------------
#  Popup form (modal) that asks for the ticket description
# ---------------------------------------------------------------------------
class TicketDescriptionModal(discord.ui.Modal):
    def __init__(self, reason_label: str) -> None:
        super().__init__(title="פתיחת פנייה חדשה", timeout=300)
        self.reason_label = reason_label
        self.description = discord.ui.TextInput(
            label="תיאור הפנייה",
            style=discord.TextStyle.paragraph,
            placeholder="כתוב כאן על מה הפנייה...",
            required=True,
            max_length=1000,
        )
        self.add_item(self.description)

    async def on_submit(self, interaction: discord.Interaction) -> None:
        await _open_ticket(interaction, self.reason_label, str(self.description.value))


# ---------------------------------------------------------------------------
#  The reason dropdown shown on the panel
# ---------------------------------------------------------------------------
class TicketReasonSelect(discord.ui.Select):
    def __init__(self) -> None:
        options = [
            discord.SelectOption(label=r["label"], value=r["label"],
                                 emoji=r["emoji"], description=r["description"])
            for r in REASONS
        ]
        super().__init__(
            placeholder="בחר סיבה לפתיחת פנייה...",
            min_values=1, max_values=1,
            options=options,
            custom_id="ticket:reason",
        )

    async def callback(self, interaction: discord.Interaction) -> None:
        guild = interaction.guild
        user = interaction.user
        if guild is None or not isinstance(user, discord.Member):
            await interaction.response.send_message("אפשר להשתמש בזה רק בתוך שרת.", ephemeral=True)
            return

        existing = discord.utils.find(
            lambda c: isinstance(c, discord.TextChannel)
            and c.topic == f"{TICKET_TOPIC_PREFIX}{user.id}",
            guild.channels,
        )
        if existing is not None:
            await interaction.response.send_message(
                f"כבר יש לך פנייה פתוחה: {existing.mention}", ephemeral=True
            )
            return

        await interaction.response.send_modal(TicketDescriptionModal(self.values[0]))


class TicketPanelView(discord.ui.View):
    """The panel with the reason dropdown (lives forever)."""

    def __init__(self) -> None:
        super().__init__(timeout=None)
        self.add_item(TicketReasonSelect())


# ---------------------------------------------------------------------------
#  Claim + Close buttons shown inside each ticket
# ---------------------------------------------------------------------------
class ClaimButton(discord.ui.Button):
    def __init__(self, claimed: bool = False) -> None:
        super().__init__(
            style=discord.ButtonStyle.success,
            label=("נתפס" if claimed else "תפוס טיקט"),
            emoji="\N{RAISED HAND}",
            custom_id="ticket:claim",
            disabled=claimed,
        )

    async def callback(self, interaction: discord.Interaction) -> None:
        await _claim_ticket(interaction)


class CloseButton(discord.ui.Button):
    def __init__(self) -> None:
        super().__init__(
            style=discord.ButtonStyle.danger,
            label="סגור טיקט",
            emoji="\N{LOCK}",
            custom_id="ticket:close",
        )

    async def callback(self, interaction: discord.Interaction) -> None:
        await _close_ticket(interaction)


class TicketActionsView(discord.ui.View):
    """The 'תפוס טיקט' + 'סגור טיקט' buttons inside a ticket."""

    def __init__(self, claimed: bool = False) -> None:
        super().__init__(timeout=None)
        self.add_item(ClaimButton(claimed=claimed))
        self.add_item(CloseButton())


# ---------------------------------------------------------------------------
#  Core logic
# ---------------------------------------------------------------------------
async def _open_ticket(interaction: discord.Interaction, reason: str, description: str) -> None:
    guild = interaction.guild
    user = interaction.user
    if guild is None or not isinstance(user, discord.Member):
        await interaction.response.send_message("אפשר להשתמש בזה רק בתוך שרת.", ephemeral=True)
        return

    await interaction.response.defer(ephemeral=True)

    overwrites = {
        guild.default_role: discord.PermissionOverwrite(view_channel=False),
        user: discord.PermissionOverwrite(view_channel=True, send_messages=True, attach_files=True),
        guild.me: discord.PermissionOverwrite(view_channel=True, send_messages=True, manage_channels=True),
    }
    staff_id = helpers.staff_role_id()
    staff_role = guild.get_role(staff_id) if staff_id else None
    if staff_role is not None:
        overwrites[staff_role] = discord.PermissionOverwrite(view_channel=True, send_messages=True)

    category = None
    cat_id = helpers.ticket_category_id()
    if cat_id is not None:
        maybe = guild.get_channel(cat_id)
        if isinstance(maybe, discord.CategoryChannel):
            category = maybe

    number = storage.next_ticket_number(guild.id)
    try:
        channel = await guild.create_text_channel(
            name=f"ticket-{number:04d}",
            overwrites=overwrites,
            category=category,
            topic=f"{TICKET_TOPIC_PREFIX}{user.id}",
            reason=f"Ticket opened by {user} ({user.id}) — {reason}",
        )
    except discord.Forbidden:
        await interaction.followup.send(
            "לא הצלחתי ליצור את ערוץ הפנייה. ודאו שיש לי הרשאת **Manage Channels** "
            "ושאני יכול לראות את הקטגוריה של הפניות.",
            ephemeral=True,
        )
        return

    embed = helpers.make_embed(
        f"פנייה #{number:04d}",
        f"שלום {user.mention}, תודה שפנית אלינו!\n\n"
        f"**סיבת הפנייה:** {reason}\n"
        f"**תיאור:**\n{description}\n\n"
        "צוות התמיכה יענה בהקדם.\n"
        "חבר צוות יכול ללחוץ **תפוס טיקט**, ולסגירה לחצו **סגור טיקט**.",
        color=helpers.COLOR_BLURPLE,
    )
    helpers.brand(embed, guild)
    mention_text = user.mention
    if staff_role is not None:
        mention_text += f" {staff_role.mention}"

    await channel.send(content=mention_text, embed=embed, view=TicketActionsView())
    await interaction.followup.send(f"הפנייה שלך נפתחה: {channel.mention}", ephemeral=True)

    log_embed = helpers.make_embed(
        "Ticket Opened",
        f"**Ticket:** {channel.mention} (`ticket-{number:04d}`)\n"
        f"**By:** {user.mention} (`{user.id}`)\n"
        f"**Reason:** {reason}\n"
        f"**Description:** {description[:900]}",
        color=helpers.COLOR_GREEN,
    )
    await helpers.send_ticket_log(guild, log_embed)


async def _claim_ticket(interaction: discord.Interaction) -> None:
    channel = interaction.channel
    guild = interaction.guild
    member = interaction.user

    if not isinstance(channel, discord.TextChannel) or guild is None \
            or channel.topic is None or not channel.topic.startswith(TICKET_TOPIC_PREFIX):
        await interaction.response.send_message("זה לא ערוץ של פנייה.", ephemeral=True)
        return

    if not isinstance(member, discord.Member) or not helpers.is_staff(member):
        await interaction.response.send_message("רק חברי צוות יכולים לתפוס פנייה.", ephemeral=True)
        return

    # Grab the ticket embed (the message the button is on).
    embed = interaction.message.embeds[0] if interaction.message and interaction.message.embeds \
        else helpers.make_embed("פנייה", color=helpers.COLOR_BLURPLE)

    # Already claimed?
    if any(f.name == CLAIM_FIELD for f in embed.fields):
        existing = next((f.value for f in embed.fields if f.name == CLAIM_FIELD), "מישהו")
        await interaction.response.send_message(f"הפנייה כבר נתפסה על ידי {existing}.", ephemeral=True)
        return

    embed.add_field(name=CLAIM_FIELD, value=member.mention, inline=False)
    await interaction.response.edit_message(embed=embed, view=TicketActionsView(claimed=True))
    await channel.send(f"\N{RAISED HAND} הפנייה נתפסה על ידי {member.mention}.")

    log_embed = helpers.make_embed(
        "Ticket Claimed",
        f"**Ticket:** {channel.mention} (`{channel.name}`)\n"
        f"**Claimed by:** {member.mention} (`{member.id}`)",
        color=helpers.COLOR_YELLOW,
    )
    await helpers.send_ticket_log(guild, log_embed)


def _is_ticket_channel(channel: discord.abc.GuildChannel | None) -> bool:
    return (isinstance(channel, discord.TextChannel)
            and channel.topic is not None
            and channel.topic.startswith(TICKET_TOPIC_PREFIX))


async def _finalize_close(channel: discord.TextChannel, closed_by: str) -> bool:
    """Save a transcript, log it, and delete the channel. Returns True if
    the channel was deleted."""
    guild = channel.guild
    opener_id = int((channel.topic or "")[len(TICKET_TOPIC_PREFIX):] or 0)

    lines: list[str] = []
    async for msg in channel.history(limit=None, oldest_first=True):
        stamp = msg.created_at.strftime("%Y-%m-%d %H:%M:%S")
        content = msg.content or ""
        if msg.attachments:
            content += " " + " ".join(a.url for a in msg.attachments)
        lines.append(f"[{stamp}] {msg.author}: {content}")
    transcript = "\n".join(lines) if lines else "(no messages)"
    transcript_file = discord.File(
        io.BytesIO(transcript.encode("utf-8")), filename=f"{channel.name}-transcript.txt"
    )

    opener = guild.get_member(opener_id)
    log_embed = helpers.make_embed(
        "Ticket Closed",
        f"**Ticket:** `{channel.name}`\n"
        f"**Opened by:** {opener.mention if opener else f'`{opener_id}`'}\n"
        f"**Closed by:** {closed_by}\n"
        f"**Messages:** {len(lines)}",
        color=helpers.COLOR_RED,
    )
    await helpers.send_ticket_log_with_file(guild, log_embed, transcript_file)

    try:
        await channel.delete(reason=f"Ticket closed by {closed_by}")
        return True
    except (discord.Forbidden, discord.NotFound):
        return False


async def _close_ticket(interaction: discord.Interaction) -> None:
    channel = interaction.channel
    if not _is_ticket_channel(channel):
        await interaction.response.send_message("זה לא ערוץ של פנייה.", ephemeral=True)
        return
    assert isinstance(channel, discord.TextChannel)

    member = interaction.user
    opener_id = int((channel.topic or "")[len(TICKET_TOPIC_PREFIX):] or 0)
    if isinstance(member, discord.Member):
        if member.id != opener_id and not helpers.is_staff(member):
            await interaction.response.send_message(
                "רק צוות או מי שפתח את הפנייה יכול לסגור אותה.", ephemeral=True
            )
            return

    # Instant close if the countdown is turned off.
    if CLOSE_COUNTDOWN_SECONDS <= 0:
        await interaction.response.send_message("סוגר את הפנייה ושומר תמלול...")
        deleted = await _finalize_close(channel, interaction.user.mention)
        if not deleted:
            await interaction.followup.send(
                "לא הצלחתי למחוק את הערוץ (חסרה הרשאת **Manage Channels**).",
                ephemeral=True,
            )
        return

    # Otherwise: start a countdown. A new message cancels the close.
    await interaction.response.send_message(embed=helpers.make_embed(
        "\N{HOURGLASS WITH FLOWING SAND} הפנייה תיסגר",
        f"הפנייה תיסגר בעוד **{CLOSE_COUNTDOWN_SECONDS}** שניות.\n"
        "כדי לבטל את הסגירה — שלחו הודעה כלשהי בטיקט.",
        color=helpers.COLOR_YELLOW,
    ))
    timer = await interaction.original_response()
    closer = interaction.user.mention

    def check(m: discord.Message) -> bool:
        return m.channel.id == channel.id and not m.author.bot

    bot = interaction.client
    for i in range(CLOSE_COUNTDOWN_SECONDS):
        try:
            await bot.wait_for("message", check=check, timeout=1)
            # A message arrived -> cancel the close, keep the ticket open.
            try:
                await timer.edit(embed=helpers.make_embed(
                    "\N{WHITE HEAVY CHECK MARK} הסגירה בוטלה",
                    "התקבלה הודעה חדשה — הפנייה נשארת פתוחה.",
                    color=helpers.COLOR_GREEN,
                ))
            except (discord.Forbidden, discord.NotFound):
                pass
            return
        except asyncio.TimeoutError:
            remaining = CLOSE_COUNTDOWN_SECONDS - i - 1
            if remaining > 0:
                try:
                    await timer.edit(embed=helpers.make_embed(
                        "\N{HOURGLASS WITH FLOWING SAND} הפנייה תיסגר",
                        f"הפנייה תיסגר בעוד **{remaining}** שניות.\n"
                        "כדי לבטל — שלחו הודעה בטיקט.",
                        color=helpers.COLOR_YELLOW,
                    ))
                except discord.NotFound:
                    return  # channel/message gone
                except discord.Forbidden:
                    pass

    # No message in time — actually close now.
    await _finalize_close(channel, closer)


# ---------------------------------------------------------------------------
#  Cog
# ---------------------------------------------------------------------------
class Tickets(commands.Cog):
    def __init__(self, bot: commands.Bot) -> None:
        self.bot = bot

    async def cog_load(self) -> None:
        self.bot.add_view(TicketPanelView())
        self.bot.add_view(TicketActionsView())

    @app_commands.command(
        name="ticket-panel",
        description="פרסום פאנל הפניות עם תפריט סיבות (אדמין בלבד).",
    )
    @app_commands.checks.has_permissions(administrator=True)
    async def ticket_panel(self, interaction: discord.Interaction) -> None:
        embed = helpers.make_embed(
            "\N{ADMISSION TICKETS} פתיחת פנייה",
            "בחרו סיבה מהתפריט למטה כדי לפתוח פנייה חדשה.\n"
            "צוות התמיכה שלנו יעזור לכם בהקדם \N{SPARKLES}",
            color=helpers.COLOR_BLURPLE,
        )
        helpers.brand(embed, interaction.guild, big=True)
        try:
            await interaction.channel.send(embed=embed, view=TicketPanelView())
        except discord.Forbidden:
            await interaction.response.send_message(
                "\N{NO ENTRY} אין לי הרשאה לשלוח הודעות בערוץ הזה.\n"
                "תנו לרול שלי **View Channel**, **Send Messages** ו-**Embed Links** "
                "בערוץ הזה, או הריצו את הפקודה בערוץ שאני יכול לכתוב בו — ואז נסו שוב.",
                ephemeral=True,
            )
            return
        await interaction.response.send_message("הפאנל פורסם בהצלחה \N{WHITE HEAVY CHECK MARK}", ephemeral=True)

    @app_commands.command(
        name="forceclose",
        description="סגירת הטיקט הנוכחי מיד, בלי ספירה לאחור (צוות או פותח הפנייה).",
    )
    async def forceclose(self, interaction: discord.Interaction) -> None:
        channel = interaction.channel
        if not _is_ticket_channel(channel):
            await interaction.response.send_message(
                "אפשר להשתמש בפקודה הזו רק בתוך ערוץ של פנייה.", ephemeral=True
            )
            return
        assert isinstance(channel, discord.TextChannel)

        member = interaction.user
        opener_id = int((channel.topic or "")[len(TICKET_TOPIC_PREFIX):] or 0)
        if isinstance(member, discord.Member) \
                and member.id != opener_id and not helpers.is_staff(member):
            await interaction.response.send_message(
                "רק צוות או מי שפתח את הפנייה יכול לסגור אותה.", ephemeral=True
            )
            return

        await interaction.response.send_message("סוגר את הפנייה מיד ושומר תמלול...")
        deleted = await _finalize_close(channel, interaction.user.mention)
        if not deleted:
            await interaction.followup.send(
                "לא הצלחתי למחוק את הערוץ (חסרה הרשאת **Manage Channels**).",
                ephemeral=True,
            )


async def setup(bot: commands.Bot) -> None:
    await bot.add_cog(Tickets(bot))
