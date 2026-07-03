import logging
import time

import discord
from discord import app_commands
from discord.ext import commands

log = logging.getLogger("clearview.general")


class General(commands.Cog):
    def __init__(self, bot: commands.Bot):
        self.bot = bot
        self.start_time = time.time()

    # ---------- /ping ----------

    @app_commands.command(name="ping", description="Check bot latency")
    async def ping(self, interaction: discord.Interaction):
        await interaction.response.send_message(f"🏓 Pong! `{round(self.bot.latency * 1000)}ms`")

    # ---------- /uptime ----------

    @app_commands.command(name="uptime", description="Show bot uptime")
    async def uptime(self, interaction: discord.Interaction):
        seconds = int(time.time() - self.start_time)
        d, r = divmod(seconds, 86400)
        h, r = divmod(r, 3600)
        m, s = divmod(r, 60)
        parts = []
        if d:
            parts.append(f"{d}d")
        parts += [f"{h}h", f"{m}m", f"{s}s"]
        await interaction.response.send_message(f"⏳ Uptime: {' '.join(parts)}")

    # ---------- /help ----------

    @app_commands.command(name="help", description="List available commands")
    async def help(self, interaction: discord.Interaction):
        embed = discord.Embed(
            title="Clearview RP Bot — Commands",
            description="Session-manager commands require the manager role to use.",
            color=discord.Color.blurple(),
        )
        embed.add_field(name="/ping", value="Check bot latency", inline=False)
        embed.add_field(name="/uptime", value="Show bot uptime", inline=False)
        embed.add_field(
            name="/session-startup",
            value="Announce a session has started, with live player count",
            inline=False,
        )
        embed.add_field(name="/session-shutdown", value="Announce the session has ended", inline=False)
        embed.add_field(name="/session-vote", value="Start a vote to launch the next session", inline=False)
        embed.add_field(name="/session-full", value="Mark the current session as full", inline=False)
        embed.add_field(name="/session-low", value="Ping for a low player-count boost", inline=False)
        embed.set_footer(text=f"Requested by {interaction.user}")
        await interaction.response.send_message(embed=embed)

    # ---------- owner-only cog management ----------

    async def cog_check_owner(self, ctx: commands.Context) -> bool:
        if not await self.bot.is_owner(ctx.author):
            await ctx.reply("Only the bot owner can manage cogs.", mention_author=False)
            return False
        return True

    @commands.command(name="load")
    async def load_cog(self, ctx: commands.Context, name: str):
        if not await self.cog_check_owner(ctx):
            return
        try:
            await self.bot.load_extension(f"cogs.{name}")
        except commands.ExtensionAlreadyLoaded:
            await ctx.reply(f"`{name}` is already loaded.", mention_author=False)
            return
        except (commands.ExtensionNotFound, commands.ExtensionFailed) as e:
            log.error(f"Failed to load cogs.{name}: {e}")
            await ctx.reply(f"Failed to load `{name}`: {e}", mention_author=False)
            return
        await ctx.reply(f"Loaded `{name}`.", mention_author=False)

    @commands.command(name="unload")
    async def unload_cog(self, ctx: commands.Context, name: str):
        if not await self.cog_check_owner(ctx):
            return
        if name == "general":
            await ctx.reply("Can't unload `general` — it manages the cog loader itself.", mention_author=False)
            return
        try:
            await self.bot.unload_extension(f"cogs.{name}")
        except commands.ExtensionNotLoaded:
            await ctx.reply(f"`{name}` isn't loaded.", mention_author=False)
            return
        await ctx.reply(f"Unloaded `{name}`.", mention_author=False)

    @commands.command(name="reload")
    async def reload_cog(self, ctx: commands.Context, name: str):
        if not await self.cog_check_owner(ctx):
            return
        try:
            await self.bot.reload_extension(f"cogs.{name}")
        except commands.ExtensionNotLoaded:
            try:
                await self.bot.load_extension(f"cogs.{name}")
            except (commands.ExtensionNotFound, commands.ExtensionFailed) as e:
                log.error(f"Failed to load cogs.{name}: {e}")
                await ctx.reply(f"Failed to load `{name}`: {e}", mention_author=False)
                return
        except (commands.ExtensionNotFound, commands.ExtensionFailed) as e:
            log.error(f"Failed to reload cogs.{name}: {e}")
            await ctx.reply(f"Failed to reload `{name}`: {e}", mention_author=False)
            return
        await ctx.reply(f"Reloaded `{name}`.", mention_author=False)

    @commands.command(name="cogs")
    async def list_cogs(self, ctx: commands.Context):
        if not await self.cog_check_owner(ctx):
            return
        loaded = sorted(self.bot.extensions.keys())
        text = "\n".join(f"- {ext.removeprefix('cogs.')}" for ext in loaded) or "None loaded."
        await ctx.reply(f"**Loaded cogs:**\n{text}", mention_author=False)


async def setup(bot: commands.Bot):
    await bot.add_cog(General(bot))