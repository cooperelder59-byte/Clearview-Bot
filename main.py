import asyncio
import logging
import os
import sys

import discord
from discord.ext import commands

import config

logging.basicConfig(level=logging.INFO)
log = logging.getLogger("clearview")

intents = discord.Intents.default()
intents.members = True
intents.message_content = True

FORCE_SYNC = "--sync" in sys.argv

class ClearviewBot(commands.Bot):
    def __init__(self):
        super().__init__(command_prefix="!", intents=intents, help_command=None)

    async def setup_hook(self):
        for filename in os.listdir("./cogs"):
            if filename.endswith(".py") and filename != "__init__.py":
                extension = f"cogs.{filename[:-3]}"
                try:
                    await self.load_extension(extension)
                    log.info(f"Loaded {extension}")
                except Exception as e:
                    log.error(f"Failed to load {extension}: {e}")

        log.info(f"Configured GUILD_ID: {config.GUILD_ID}")

        if not FORCE_SYNC:
            log.info("Skipping command sync (run with --sync to push command changes)")
            return

        # Only runs when you pass --sync. Wipes whatever's currently registered
        # on Discord's side for this guild (or globally, if no guild is
        # configured) so old/renamed commands like /sessions or /session-boost
        # don't linger, then rebuilds fresh from what's loaded in ./cogs.
        if config.GUILD_ID:
            guild = discord.Object(id=config.GUILD_ID)
            self.tree.clear_commands(guild=guild)
            await self.tree.sync(guild=guild)

            self.tree.copy_global_to(guild=guild)
            try:
                synced = await self.tree.sync(guild=guild)
                log.info(f"Synced {len(synced)} commands to guild {config.GUILD_ID}")
            except discord.Forbidden as e:
                log.error(f"Forbidden syncing to guild {config.GUILD_ID}: {e}")
                log.error("Bot is likely not in that guild, or was invited without the applications.commands scope.")
        else:
            self.tree.clear_commands(guild=None)
            await self.tree.sync()
            synced = await self.tree.sync()
            log.info(f"Synced {len(synced)} global commands")

    async def on_ready(self):
        log.info(f"Logged in as {self.user} ({self.user.id})")
        log.info("Guilds this bot is currently in:")
        for g in self.guilds:
            log.info(f"  - {g.name} ({g.id})")
        await self.change_presence(
            activity=discord.Activity(type=discord.ActivityType.watching, name="Clearview RP")
        )

async def main():
    bot = ClearviewBot()
    async with bot:
        await bot.start(config.DISCORD_TOKEN)

if __name__ == "__main__":
    asyncio.run(main())