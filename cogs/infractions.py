import asyncio
import json
import logging
import time
import uuid
from pathlib import Path

import discord
from discord import app_commands
from discord.ext import commands

import config

log = logging.getLogger("clearview.infractions")

CLEARVIEW_EMOJI = "<:clearview:1522172979633455124>"

# This announcement type has its own banner, distinct from the shared
# config.HEADER_IMAGE_URL used elsewhere.
INFRACTION_HEADER_URL = "https://media.discordapp.net/attachments/1522163932167671918/1522703789004423251/Clearview_11.png?ex=6a496fe9&is=6a481e69&hm=19b832b3619114f039858fd08b68807e808bb5525f881d0f934f87698242d02f&=&format=webp&quality=lossless&width=1260&height=378"

# Stored outside the git worktree (cogs/ lives under /git/repo, which gets
# replaced with each new commit's worktree) so infraction history survives
# both bot restarts and git-sync pulling new code.
DATA_DIR = Path(__file__).resolve().parents[2] / "data"
DATA_FILE = DATA_DIR / "infractions.json"

_lock = asyncio.Lock()


def _has_manager_role(member: discord.Member) -> bool:
    if member.guild_permissions.administrator:
        return True
    if not config.SESSION_MANAGER_ROLE_IDS:
        return False
    user_role_ids = {r.id for r in member.roles}
    return bool(user_role_ids & set(config.SESSION_MANAGER_ROLE_IDS))


def _load() -> dict:
    if not DATA_FILE.exists():
        return {}
    try:
        with DATA_FILE.open("r") as f:
            return json.load(f)
    except (json.JSONDecodeError, OSError) as e:
        log.error(f"Failed to read {DATA_FILE}, starting fresh: {e}")
        return {}


def _save(data: dict) -> None:
    DATA_DIR.mkdir(parents=True, exist_ok=True)
    tmp = DATA_FILE.with_suffix(".tmp")
    with tmp.open("w") as f:
        json.dump(data, f, indent=2)
    tmp.replace(DATA_FILE)


class InfractionView(discord.ui.LayoutView):
    """Matches the provided Comp V2 payload: header image, text, separator, footer image."""

    def __init__(self, member: discord.Member, reason: str, infracted_by: discord.Member):
        super().__init__()

        children = [discord.ui.MediaGallery(discord.MediaGalleryItem(media=INFRACTION_HEADER_URL))]

        children.append(discord.ui.TextDisplay(
            f"# Clearview Infraction {member.mention}\n"
            f"Sadly, {member.mention}! You have been infracted because {reason}\n\n"
            f"-# Infracted by {infracted_by.mention}"
        ))

        children.append(discord.ui.Separator(spacing=discord.SeparatorSpacing.large))

        if config.FOOTER_IMAGE_URL:
            children.append(discord.ui.MediaGallery(discord.MediaGalleryItem(media=config.FOOTER_IMAGE_URL)))

        self.add_item(discord.ui.Container(*children))


class Infractions(commands.Cog):
    infraction = app_commands.Group(name="infraction", description="Manage member infractions")

    def __init__(self, bot: commands.Bot):
        self.bot = bot

    # ---------- /infraction add ----------

    @infraction.command(name="add", description="Log an infraction against a member")
    @app_commands.describe(member="The member to infract", reason="Why they're being infracted", points="Severity points (default 1)")
    async def add(self, interaction: discord.Interaction, member: discord.Member, reason: str, points: app_commands.Range[int, 1, 10] = 1):
        if not _has_manager_role(interaction.user):
            await interaction.response.send_message("You don't have permission to use this.", ephemeral=True)
            return

        record = {
            "id": uuid.uuid4().hex[:8],
            "user_id": member.id,
            "moderator_id": interaction.user.id,
            "reason": reason,
            "points": points,
            "timestamp": int(time.time()),
        }

        async with _lock:
            data = _load()
            data.setdefault(str(member.id), []).append(record)
            _save(data)

        view = InfractionView(member, reason, interaction.user)
        await interaction.response.send_message(view=view)

        try:
            dm_embed = discord.Embed(
                title="You've received an infraction",
                color=discord.Color.red(),
                description=f"**Server:** {interaction.guild.name}\n**Reason:** {reason}\n**Points:** {points}",
            )
            dm_embed.set_footer(text=f"ID: {record['id']}")
            await member.send(embed=dm_embed)
        except discord.HTTPException as e:
            log.warning(f"Could not DM infraction to {member.id}: {e}")

        await interaction.followup.send(
            f"Logged as `{record['id']}` — {points} point(s). Use this ID with `/infraction remove` if needed.",
            ephemeral=True,
        )

    # ---------- /infraction list ----------

    @infraction.command(name="list", description="View a member's infraction history")
    async def list_infractions(self, interaction: discord.Interaction, member: discord.Member):
        if not _has_manager_role(interaction.user):
            await interaction.response.send_message("You don't have permission to use this.", ephemeral=True)
            return

        async with _lock:
            data = _load()
        records = data.get(str(member.id), [])

        if not records:
            await interaction.response.send_message(f"{member.mention} has no infractions on record.", ephemeral=True)
            return

        embed = discord.Embed(
            title=f"Infractions — {member.display_name}",
            color=discord.Color.orange(),
            description=f"Total points: **{sum(r['points'] for r in records)}**",
        )
        for r in records[-10:]:
            mod = interaction.guild.get_member(r["moderator_id"])
            mod_name = mod.display_name if mod else f"<@{r['moderator_id']}>"
            embed.add_field(
                name=f"`{r['id']}` — {r['points']} pt(s) — <t:{r['timestamp']}:d>",
                value=f"{r['reason']}\n— issued by {mod_name}",
                inline=False,
            )
        if len(records) > 10:
            embed.set_footer(text=f"Showing 10 most recent of {len(records)} total")

        await interaction.response.send_message(embed=embed, ephemeral=True)

    # ---------- /infraction remove ----------

    @infraction.command(name="remove", description="Remove a specific infraction by its ID")
    async def remove(self, interaction: discord.Interaction, member: discord.Member, infraction_id: str):
        if not _has_manager_role(interaction.user):
            await interaction.response.send_message("You don't have permission to use this.", ephemeral=True)
            return

        async with _lock:
            data = _load()
            records = data.get(str(member.id), [])
            before = len(records)
            records = [r for r in records if r["id"] != infraction_id]
            if len(records) == before:
                await interaction.response.send_message(f"No infraction with ID `{infraction_id}` found for {member.mention}.", ephemeral=True)
                return
            data[str(member.id)] = records
            _save(data)

        await interaction.response.send_message(f"Removed infraction `{infraction_id}` from {member.mention}.", ephemeral=True)

    # ---------- /infraction clear ----------

    @infraction.command(name="clear", description="Clear all infractions for a member")
    async def clear(self, interaction: discord.Interaction, member: discord.Member):
        if not _has_manager_role(interaction.user):
            await interaction.response.send_message("You don't have permission to use this.", ephemeral=True)
            return

        async with _lock:
            data = _load()
            had_records = bool(data.pop(str(member.id), None))
            _save(data)

        if had_records:
            await interaction.response.send_message(f"Cleared all infractions for {member.mention}.", ephemeral=True)
        else:
            await interaction.response.send_message(f"{member.mention} had no infractions to clear.", ephemeral=True)


async def setup(bot: commands.Bot):
    await bot.add_cog(Infractions(bot))