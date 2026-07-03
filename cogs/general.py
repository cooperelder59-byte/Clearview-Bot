import time
import discord
from discord import app_commands
from discord.ext import commands

class General(commands.Cog):
    def __init__(self, bot: commands.Bot):
        self.bot = bot
        self.start_time = time.time()

    @app_commands.command(name="ping", description="Check bot latency")
    async def ping(self, interaction: discord.Interaction):
        await interaction.response.send_message(f"🏓 Pong! `{round(self.bot.latency * 1000)}ms`")

    @app_commands.command(name="uptime", description="Show bot uptime")
    async def uptime(self, interaction: discord.Interaction):
        seconds = int(time.time() - self.start_time)
        h, r = divmod(seconds, 3600)
        m, s = divmod(r, 60)
        await interaction.response.send_message(f"⏳ Uptime: {h}h {m}m {s}s")

    @app_commands.command(name="help", description="List available commands")
    async def help(self, interaction: discord.Interaction):
        embed = discord.Embed(title="Clearview RP Bot — Commands", color=discord.Color.blurple())
        embed.add_field(name="/ping", value="Check bot latency", inline=False)
        embed.add_field(name="/uptime", value="Show bot uptime", inline=False)
        embed.add_field(name="/session start", value="Start an RP session", inline=False)
        embed.add_field(name="/session end", value="End the current session", inline=False)
        embed.add_field(name="/session status", value="Check session status", inline=False)
        await interaction.response.send_message(embed=embed)

async def setup(bot: commands.Bot):
    await bot.add_cog(General(bot))