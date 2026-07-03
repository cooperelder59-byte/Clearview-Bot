import logging

import discord
from discord import app_commands
from discord.ext import commands

import config

log = logging.getLogger("clearview.promotions")

CLEARVIEW_EMOJI = "<:clearview:1522172979633455124>"

# Dedicated promotions announcement channel.
PROMOTION_CHANNEL_ID = 1502577807270608939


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

        children = []
        if config.HEADER_IMAGE_URL:
            children.append(discord.ui.MediaGallery(discord.MediaGalleryItem(media=config.HEADER_IMAGE_URL)))

        children.append(discord.ui.TextDisplay(
            f"# Clearview Promotion {member.mention}\n"
            f"Congrats {member.mention}! You have been promoted to {promoted_role.mention}.\n\n"
            f"-# Promoted by {promoted_by.mention}"
        ))

        children.append(discord.ui.Separator(spacing=discord.SeparatorSpacing.large))

        if config.FOOTER_IMAGE_URL:
            children.append(discord.ui.MediaGallery(discord.MediaGalleryItem(media=config.FOOTER_IMAGE_URL)))

        self.add_item(discord.ui.Container(*children))


class Promotions(commands.Cog):
    def __init__(self, bot: commands.Bot):
        self.bot = bot

    async def _announce(self, interaction: discord.Interaction, member: discord.Member, new_rank: discord.Role,
                         old_rank: discord.Role | None, reason: str | None, action: str, color: discord.Color):
        target_channel_id = getattr(config, "PROMOTION_CHANNEL_ID", None)
        channel = interaction.guild.get_channel(target_channel_id) if target_channel_id else interaction.channel

        title = "Promotion" if action == "promoted" else "Demotion"
        embed = discord.Embed(
            title=f"{CLEARVIEW_EMOJI} | {title}",
            color=color,
            description=f"{member.mention} has been {action} to **{new_rank.name}**.",
        )
        if old_rank:
            embed.add_field(name="Previous Rank", value=old_rank.name, inline=True)
        embed.add_field(name="New Rank", value=new_rank.name, inline=True)
        if reason:
            embed.add_field(name="Reason", value=reason, inline=False)
        embed.set_footer(text=f"Issued by {interaction.user}")
        embed.set_thumbnail(url=member.display_avatar.url)

        await channel.send(content=member.mention, embed=embed)

        try:
            dm_embed = discord.Embed(
                title=f"You've been {action}!",
                color=color,
                description=f"**Server:** {interaction.guild.name}\n**New Rank:** {new_rank.name}",
            )
            if reason:
                dm_embed.add_field(name="Reason", value=reason, inline=False)
            await member.send(embed=dm_embed)
        except discord.HTTPException as e:
            log.warning(f"Could not DM {action} notice to {member.id}: {e}")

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
        await interaction.response.send_message(f"✅ Promoted {member.mention} to **{new_rank.name}**.", ephemeral=True)

    # ---------- /demote ----------

    @app_commands.command(name="demote", description="Demote a member to a lower rank")
    @app_commands.describe(
        member="The member being demoted",
        new_rank="The rank role they're being demoted to",
        old_rank="Their current rank role to remove (optional)",
        reason="Reason for the demotion (optional)",
    )
    async def demote(self, interaction: discord.Interaction, member: discord.Member, new_rank: discord.Role,
                      old_rank: discord.Role | None = None, reason: str | None = None):
        if not _has_manager_role(interaction.user):
            await interaction.response.send_message("You don't have permission to use this.", ephemeral=True)
            return

        if not await self._swap_roles(interaction, member, new_rank, old_rank):
            return

        await self._announce(interaction, member, new_rank, old_rank, reason, "demoted", discord.Color.red())
        await interaction.response.send_message(f"✅ Demoted {member.mention} to **{new_rank.name}**.", ephemeral=True)


async def setup(bot: commands.Bot):
    await bot.add_cog(Promotions(bot))