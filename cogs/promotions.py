import logging

import discord
from discord import app_commands
from discord.ext import commands

import config

log = logging.getLogger("clearview.promotions")

CLEARVIEW_EMOJI = "<:clearview:1522172979633455124>"

# Dedicated promotions announcement channel.
PROMOTION_CHANNEL_ID = 1502577807270608939

# These two announcement types each have their own banner, distinct from the
# generic config.HEADER_IMAGE_URL used elsewhere (e.g. session-startup).
PROMOTION_HEADER_URL = "https://media.discordapp.net/attachments/1522163932167671918/1522703664488382794/Clearview_10.png?ex=6a496fcc&is=6a481e4c&hm=537bed880f0a97b89ecc506c6303b40885beb1921bff6757adabeb851da62954&=&format=webp&quality=lossless&width=1260&height=378"
DEMOTION_HEADER_URL = PROMOTION_HEADER_URL  # no separate banner was given for demotions — reusing this one for now


def _has_manager_role(member: discord.Member) -> bool:
    if member.guild_permissions.administrator:
        return True
    if not config.SESSION_MANAGER_ROLE_IDS:
        return False
    user_role_ids = {r.id for r in member.roles}
    return bool(user_role_ids & set(config.SESSION_MANAGER_ROLE_IDS))


class PromotionView(discord.ui.LayoutView):
    """Matches the provided Comp V2 payload: header image, text, separator, footer image."""

    def __init__(self, member: discord.Member, promoted_role: discord.Role, promoted_by: discord.Member):
        super().__init__()

        children = [discord.ui.MediaGallery(discord.MediaGalleryItem(media=PROMOTION_HEADER_URL))]

        children.append(discord.ui.TextDisplay(
            f"# Clearview Promotion {member.mention}\n"
            f"Congrats {member.mention}! You have been promoted to {promoted_role.mention}.\n\n"
            f"-# Promoted by {promoted_by.mention}"
        ))

        children.append(discord.ui.Separator(spacing=discord.SeparatorSpacing.large))

        if config.FOOTER_IMAGE_URL:
            children.append(discord.ui.MediaGallery(discord.MediaGalleryItem(media=config.FOOTER_IMAGE_URL)))

        self.add_item(discord.ui.Container(*children))


class DemotionView(discord.ui.LayoutView):
    """Same layout as PromotionView, reworded for a demotion."""

    def __init__(self, member: discord.Member, demoted_role: discord.Role, demoted_by: discord.Member):
        super().__init__()

        children = [discord.ui.MediaGallery(discord.MediaGalleryItem(media=DEMOTION_HEADER_URL))]

        children.append(discord.ui.TextDisplay(
            f"# Clearview Demotion {member.mention}\n"
            f"Unfortunately, {member.mention}. You have been demoted to {demoted_role.mention}.\n\n"
            f"-# Demoted by {demoted_by.mention}"
        ))

        children.append(discord.ui.Separator(spacing=discord.SeparatorSpacing.large))

        if config.FOOTER_IMAGE_URL:
            children.append(discord.ui.MediaGallery(discord.MediaGalleryItem(media=config.FOOTER_IMAGE_URL)))

        self.add_item(discord.ui.Container(*children))


class Promotions(commands.Cog):
    def __init__(self, bot: commands.Bot):
        self.bot = bot

    async def _announce_promotion(self, interaction: discord.Interaction, member: discord.Member, new_rank: discord.Role):
        channel = interaction.guild.get_channel(PROMOTION_CHANNEL_ID) or interaction.channel
        view = PromotionView(member, new_rank, interaction.user)
        await channel.send(view=view)

        try:
            dm_embed = discord.Embed(
                title="You've been promoted!",
                color=discord.Color.green(),
                description=f"**Server:** {interaction.guild.name}\n**New Rank:** {new_rank.name}",
            )
            await member.send(embed=dm_embed)
        except discord.HTTPException as e:
            log.warning(f"Could not DM promotion notice to {member.id}: {e}")

    async def _announce_demotion(self, interaction: discord.Interaction, member: discord.Member, new_rank: discord.Role):
        channel = interaction.guild.get_channel(PROMOTION_CHANNEL_ID) or interaction.channel
        view = DemotionView(member, new_rank, interaction.user)
        await channel.send(view=view)

        try:
            dm_embed = discord.Embed(
                title="You've been demoted",
                color=discord.Color.red(),
                description=f"**Server:** {interaction.guild.name}\n**New Rank:** {new_rank.name}",
            )
            await member.send(embed=dm_embed)
        except discord.HTTPException as e:
            log.warning(f"Could not DM demotion notice to {member.id}: {e}")

    async def _swap_roles(self, interaction: discord.Interaction, member: discord.Member,
                           new_rank: discord.Role, old_rank: discord.Role | None) -> bool:
        try:
            if old_rank and old_rank in member.roles:
                await member.remove_roles(old_rank, reason=f"Rank change by {interaction.user}")
            if new_rank not in member.roles:
                await member.add_roles(new_rank, reason=f"Rank change by {interaction.user}")
            return True
        except discord.Forbidden:
            await interaction.response.send_message(
                "I don't have permission to manage one of those roles — check my role is above both in the role list.",
                ephemeral=True,
            )
            return False

    # ---------- /promote ----------

    @app_commands.command(name="promote", description="Promote a member to a new rank")
    @app_commands.describe(
        member="The member being promoted",
        new_rank="The rank role they're being promoted to",
        old_rank="Their current rank role to remove (optional)",
    )
    async def promote(self, interaction: discord.Interaction, member: discord.Member, new_rank: discord.Role,
                       old_rank: discord.Role | None = None):
        if not _has_manager_role(interaction.user):
            await interaction.response.send_message("You don't have permission to use this.", ephemeral=True)
            return

        if not await self._swap_roles(interaction, member, new_rank, old_rank):
            return

        await self._announce_promotion(interaction, member, new_rank)
        await interaction.response.send_message(f"Promoted {member.mention} to **{new_rank.name}**.", ephemeral=True)

    # ---------- /demote ----------

    @app_commands.command(name="demote", description="Demote a member to a lower rank")
    @app_commands.describe(
        member="The member being demoted",
        new_rank="The rank role they're being demoted to",
        old_rank="Their current rank role to remove (optional)",
    )
    async def demote(self, interaction: discord.Interaction, member: discord.Member, new_rank: discord.Role,
                      old_rank: discord.Role | None = None):
        if not _has_manager_role(interaction.user):
            await interaction.response.send_message("You don't have permission to use this.", ephemeral=True)
            return

        if not await self._swap_roles(interaction, member, new_rank, old_rank):
            return

        await self._announce_demotion(interaction, member, new_rank)
        await interaction.response.send_message(f"Demoted {member.mention} to **{new_rank.name}**.", ephemeral=True)


async def setup(bot: commands.Bot):
    await bot.add_cog(Promotions(bot))