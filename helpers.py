"""
Shared helper functions used by several cogs:
  * resolving configured channels / roles (settings.json first, then .env)
  * a standard coloured embed builder
  * posting to the log channel
"""
from __future__ import annotations

import os

import discord

import storage

# Colours used across the bot for consistent-looking embeds.
COLOR_GREEN = 0x57F287   # success / join
COLOR_RED = 0xED4245     # danger / ban / leave
COLOR_YELLOW = 0xFEE75C  # warning
COLOR_BLURPLE = 0x5865F2 # neutral / info
COLOR_GREY = 0x95A5A6    # edits / minor


def _env_id(name: str) -> int | None:
    raw = os.getenv(name, "").strip()
    return int(raw) if raw.isdigit() else None


def _resolve(setting_key: str, env_name: str) -> int | None:
    """Prefer a value set in-server via /config; fall back to the .env file."""
    val = storage.get_setting(setting_key)
    if val is not None:
        return val
    return _env_id(env_name)


def staff_role_id() -> int | None:
    return _resolve("staff_role_id", "STAFF_ROLE_ID")


def log_channel_id() -> int | None:
    return _resolve("log_channel_id", "LOG_CHANNEL_ID")


def ticket_category_id() -> int | None:
    return _resolve("ticket_category_id", "TICKET_CATEGORY_ID")


def ticket_log_channel_id() -> int | None:
    """Dedicated ticket-log channel; falls back to the general log channel."""
    val = _resolve("ticket_log_channel_id", "TICKET_LOG_CHANNEL_ID")
    return val if val is not None else log_channel_id()


def welcome_channel_id() -> int | None:
    return _resolve("welcome_channel_id", "WELCOME_CHANNEL_ID")


def verified_role_id() -> int | None:
    return _resolve("verified_role_id", "VERIFIED_ROLE_ID")


def logo_url(guild: discord.Guild | None) -> str | None:
    """The logo image to brand embeds with.

    Priority: a URL set in-server via /config logo, then the LOGO_URL env
    variable, then the server's own icon. Returns None if none exist.
    """
    val = storage.get_setting_str("logo_url")
    if val:
        return val
    env = os.getenv("LOGO_URL", "").strip()
    if env:
        return env
    if guild is not None and guild.icon is not None:
        return guild.icon.url
    return None


def brand(embed: discord.Embed, guild: discord.Guild | None, big: bool = False) -> discord.Embed:
    """Add the logo image to an embed (thumbnail by default, or a big image)."""
    url = logo_url(guild)
    if url:
        if big:
            embed.set_image(url=url)
        else:
            embed.set_thumbnail(url=url)
    return embed


def is_staff(member: discord.Member) -> bool:
    """True if the member is an admin or has the configured staff role."""
    if member.guild_permissions.administrator:
        return True
    role_id = staff_role_id()
    if role_id is None:
        return False
    return any(r.id == role_id for r in member.roles)


def make_embed(
    title: str,
    description: str = "",
    color: int = COLOR_BLURPLE,
) -> discord.Embed:
    embed = discord.Embed(title=title, description=description, color=color)
    embed.timestamp = discord.utils.utcnow()
    return embed


async def _post(
    guild: discord.Guild, channel_id: int | None,
    embed: discord.Embed, file: discord.File | None = None,
) -> None:
    """Post an embed (and optional file) to a channel if set & reachable."""
    if channel_id is None:
        return
    channel = guild.get_channel(channel_id)
    if isinstance(channel, discord.TextChannel):
        try:
            if file is not None:
                await channel.send(embed=embed, file=file)
            else:
                await channel.send(embed=embed)
        except discord.Forbidden:
            pass  # bot lacks permission in that channel — nothing we can do


async def send_log(guild: discord.Guild, embed: discord.Embed) -> None:
    """Post an embed to the general log channel."""
    await _post(guild, log_channel_id(), embed)


async def send_log_with_file(
    guild: discord.Guild, embed: discord.Embed, file: discord.File
) -> None:
    """Like send_log but also attaches a file."""
    await _post(guild, log_channel_id(), embed, file)


async def send_ticket_log(guild: discord.Guild, embed: discord.Embed) -> None:
    """Post to the dedicated ticket-log channel (or the general log if unset)."""
    await _post(guild, ticket_log_channel_id(), embed)


async def send_ticket_log_with_file(
    guild: discord.Guild, embed: discord.Embed, file: discord.File
) -> None:
    """Post to the ticket-log channel with a transcript file attached."""
    await _post(guild, ticket_log_channel_id(), embed, file)
