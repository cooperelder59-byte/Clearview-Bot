import logging
import time
import uuid

import aiohttp
import discord
from discord import app_commands
from discord.ext import commands

import config

log = logging.getLogger("clearview.sessions")

CLEARVIEW_EMOJI = "<:clearview:1522172979633455124>"

_ERLC_TIMEOUT = aiohttp.ClientTimeout(total=6)


async def _fetch_erlc_status() -> dict | None:
    """Hits the ER:LC private-server API for live player count.

    Returns a dict with CurrentPlayers/MaxPlayers, or None if the key isn't
    configured or the request fails (rate limit, server offline, bad key, etc).
    """
    if not config.ERLC_SERVER_KEY:
        return None

    url = f"{config.ERLC_API_BASE.rstrip('/')}/server"
    headers = {"Server-Key": config.ERLC_SERVER_KEY}

    try:
        async with aiohttp.ClientSession(timeout=_ERLC_TIMEOUT) as session:
            async with session.get(url, headers=headers) as resp:
                if resp.status != 200:
                    log.warning(f"ERLC API returned {resp.status} for {url}")
                    return None
                return await resp.json()
    except (aiohttp.ClientError, TimeoutError) as e:
        log.warning(f"ERLC API request failed: {e}")
        return None


def _players_label(status: dict | None) -> str:
    if status is None:
        return "? Players"
    current = status.get("CurrentPlayers")
    maximum = status.get("MaxPlayers")
    if current is None:
        return "? Players"
    if maximum is not None:
        return f"{current}/{maximum} Players"
    return f"{current} Players"


def _has_manager_role(member: discord.Member) -> bool:
    if member.guild_permissions.administrator:
        return True
    if not config.SESSION_MANAGER_ROLE_IDS:
        return False
    user_role_ids = {r.id for r in member.roles}
    return bool(user_role_ids & set(config.SESSION_MANAGER_ROLE_IDS))


def _check_cooldown(store: dict, user_id: int, seconds: int = 5):
    now = time.time()
    expires = store.get(user_id)
    if expires and now < expires:
        return expires
    store[user_id] = now + seconds
    return None


def _join_button() -> discord.ui.Button | None:
    if not config.JOIN_URL:
        return None
    return discord.ui.Button(label="Quick Join", url=config.JOIN_URL, style=discord.ButtonStyle.link, emoji="🔗")


def _announce_layout(text: str, buttons: list[discord.ui.Button] | None = None) -> discord.ui.LayoutView:
    """Builds a Components V2 layout: header banner, text block, footer banner.

    TODO: replace this generic container with your actual Comp V2 JSON per
    message type (startup / shutdown / vote / full / low). Easiest path:
    keep this helper's signature, but swap what `children` contains for
    each specific message inside the command handlers below, or paste the
    raw payload in and adapt with discord.ui equivalents.
    """
    view = discord.ui.LayoutView()

    children = []
    if config.HEADER_IMAGE_URL:
        children.append(discord.ui.MediaGallery(discord.MediaGalleryItem(media=config.HEADER_IMAGE_URL)))
    children.append(discord.ui.TextDisplay(text))
    if config.FOOTER_IMAGE_URL:
        children.append(discord.ui.MediaGallery(discord.MediaGalleryItem(media=config.FOOTER_IMAGE_URL)))

    container = discord.ui.Container(*children)
    view.add_item(container)

    buttons = [b for b in (buttons or []) if b is not None]
    if buttons:
        row = discord.ui.ActionRow()
        for b in buttons:
            row.add_item(b)
        view.add_item(row)

    return view


class StartupView(discord.ui.LayoutView):
    """Matches the provided Comp V2 payload: header image, text, separator,
    a row of two info buttons (player count + server code), footer image.

    The player-count button fetches live data from the ER:LC server API on
    click and updates its own label in place. The server-code button is
    still a no-op display (just defers) since there's nothing to fetch there.
    """

    def __init__(self, player_count: str, server_code: str, ping: str | None = None):
        super().__init__()

        children = []
        if config.HEADER_IMAGE_URL:
            children.append(discord.ui.MediaGallery(discord.MediaGalleryItem(media=config.HEADER_IMAGE_URL)))

        header = f"# {CLEARVIEW_EMOJI} | Session Startup! {ping}\n" if ping else f"# {CLEARVIEW_EMOJI} | Session Startup!\n"
        children.append(discord.ui.TextDisplay(
            header +
            "> The Clearview Roleplay Staff Team has officially started a session. Please head in-game "
            "and get situated. All members are expected to join if they have voted; failure to attend "
            "may result in moderation."
        ))

        children.append(discord.ui.Separator(spacing=discord.SeparatorSpacing.large))

        row = discord.ui.ActionRow()

        self.players_btn = discord.ui.Button(
            style=discord.ButtonStyle.secondary,
            label=player_count,
            emoji=discord.PartialEmoji(name="Person", id=1522550743062548562),
            custom_id="p_320147722084552707",
        )
        self.players_btn.callback = self._refresh_players
        row.add_item(self.players_btn)

        code_btn = discord.ui.Button(
            style=discord.ButtonStyle.secondary,
            label=server_code,
            emoji=discord.PartialEmoji(name="pin", id=1522548422328975470),
            custom_id="p_320147729072263172",
        )
        code_btn.callback = self._noop
        row.add_item(code_btn)

        children.append(row)

        if config.FOOTER_IMAGE_URL:
            children.append(discord.ui.MediaGallery(discord.MediaGalleryItem(media=config.FOOTER_IMAGE_URL)))

        self.add_item(discord.ui.Container(*children))

    async def _refresh_players(self, interaction: discord.Interaction):
        status = await _fetch_erlc_status()
        self.players_btn.label = _players_label(status)
        await interaction.response.edit_message(view=self)
        if status is None:
            await interaction.followup.send(
                "Couldn't reach the ER:LC server API right now — showing last known count.",
                ephemeral=True,
            )

    async def _noop(self, interaction: discord.Interaction):
        await interaction.response.defer()


class VoteView(discord.ui.LayoutView):
    def __init__(self, cog: "Sessions", session_id: str, text: str, count: int = 0):
        super().__init__()
        self.session_id = session_id
        self.cog = cog

        children = []
        if config.HEADER_IMAGE_URL:
            children.append(discord.ui.MediaGallery(discord.MediaGalleryItem(media=config.HEADER_IMAGE_URL)))

        children.append(discord.ui.TextDisplay(text))

        children.append(discord.ui.Separator(spacing=discord.SeparatorSpacing.large))

        vote_btn = discord.ui.Button(
            style=discord.ButtonStyle.secondary,
            label="Vote",
            emoji=discord.PartialEmoji(name="Check", id=1522556740585918516),
            custom_id=f"vote:button_{session_id}",
        )
        vote_btn.callback = self._vote_clicked

        view_btn = discord.ui.Button(
            style=discord.ButtonStyle.secondary,
            label=f"Voters ({count})",
            emoji=discord.PartialEmoji(name="Person", id=1522550743062548562),
            custom_id=f"viewvote:button_{session_id}",
        )
        view_btn.callback = self._view_clicked

        row = discord.ui.ActionRow()
        row.add_item(vote_btn)
        row.add_item(view_btn)
        children.append(row)

        if config.FOOTER_IMAGE_URL:
            children.append(discord.ui.MediaGallery(discord.MediaGalleryItem(media=config.FOOTER_IMAGE_URL)))

        self.add_item(discord.ui.Container(*children))

    async def _vote_clicked(self, interaction: discord.Interaction):
        await self.cog.handle_vote(interaction, self.session_id)

    async def _view_clicked(self, interaction: discord.Interaction):
        await self.cog.handle_view_voters(interaction, self.session_id)


class Sessions(commands.Cog):
    def __init__(self, bot: commands.Bot):
        self.bot = bot
        self.vote_map: dict[str, dict[int, float]] = {}
        self.active_poll_id: str | None = None
        self._vote_cooldowns: dict[int, float] = {}

    # ---------- /session-low ----------

    @app_commands.command(name="session-low", description="Send a low player-count boost ping")
    async def session_low(self, interaction: discord.Interaction):
        if not _has_manager_role(interaction.user):
            await interaction.response.send_message("You don't have permission to use this.", ephemeral=True)
            return

        channel = interaction.guild.get_channel(config.BOOST_CHANNEL_ID) if config.BOOST_CHANNEL_ID else interaction.channel
        ping = f"<@&{config.BOOST_ROLE_ID}>" if config.BOOST_ROLE_ID else "@here"

        text = (
            f"# {CLEARVIEW_EMOJI} | Session Boost {ping}\n"
            "> The in-game server count is currently **low**. Join up to skip the queue and "
            "participate in some amazing roleplays!"
        )
        view = _announce_layout(text, buttons=[_join_button()])
        await channel.send(view=view)

        await interaction.response.send_message("Boost sent!", ephemeral=True)

    # ---------- /session-full ----------

    @app_commands.command(name="session-full", description="Mark the session as full")
    async def session_full(self, interaction: discord.Interaction):
        if not _has_manager_role(interaction.user):
            await interaction.response.send_message("You don't have permission to use this.", ephemeral=True)
            return

        channel = interaction.guild.get_channel(config.FULL_CHANNEL_ID) if config.FULL_CHANNEL_ID else interaction.channel

        text = (
            f"# {CLEARVIEW_EMOJI} | Session Full\n"
            "> Thank you all for joining our session! Clearview Roleplay is currently full. "
            "Kindly wait until a spot opens before joining. We appreciate your patience and support."
        )
        view = _announce_layout(text, buttons=[_join_button()])
        await channel.send(view=view)

        await interaction.response.send_message("Marked session full.", ephemeral=True)

    # ---------- /session-shutdown ----------

    @app_commands.command(name="session-shutdown", description="Announce a session shutdown")
    async def session_shutdown(self, interaction: discord.Interaction):
        if not _has_manager_role(interaction.user):
            await interaction.response.send_message("You don't have permission to use this.", ephemeral=True)
            return

        channel = interaction.guild.get_channel(config.SHUTDOWN_CHANNEL_ID) if config.SHUTDOWN_CHANNEL_ID else interaction.channel

        text = (
            f"# {CLEARVIEW_EMOJI} | Session Shutdown\n"
            "> Clearview Roleplay has shut down its session. You may join back when we host the next one."
        )
        view = _announce_layout(text)
        await channel.send(view=view)

        await interaction.response.send_message("Shutdown announced.", ephemeral=True)

    # ---------- /session-startup ----------

    @app_commands.command(name="session-startup", description="Announce a session startup")
    async def session_startup(self, interaction: discord.Interaction):
        if not _has_manager_role(interaction.user):
            await interaction.response.send_message("You don't have permission to use this.", ephemeral=True)
            return

        channel = interaction.guild.get_channel(config.STARTUP_CHANNEL_ID) if config.STARTUP_CHANNEL_ID else interaction.channel
        await self._send_startup(channel, ping=True)
        await interaction.response.send_message("Startup announced.", ephemeral=True)

    async def _send_startup(self, channel: discord.TextChannel, ping: bool):
        ping_text = f"<@&{config.STARTUP_ROLE_ID}>" if (ping and config.STARTUP_ROLE_ID) else None
        status = await _fetch_erlc_status()
        view = StartupView(player_count=_players_label(status), server_code=config.JOIN_CODE, ping=ping_text)
        await channel.send(view=view)

    # ---------- /session-vote ----------

    @app_commands.command(name="session-vote", description="Start a session vote")
    async def session_vote(self, interaction: discord.Interaction):
        if not _has_manager_role(interaction.user):
            await interaction.response.send_message("You don't have permission to use this.", ephemeral=True)
            return

        session_id = uuid.uuid4().hex[:12]
        self.vote_map[session_id] = {}
        self.active_poll_id = session_id

        channel = interaction.guild.get_channel(config.VOTE_CHANNEL_ID) if config.VOTE_CHANNEL_ID else interaction.channel
        ping = f"<@&{config.VOTE_ROLE_ID}>" if config.VOTE_ROLE_ID else "@here"

        text = (
            f"# {CLEARVIEW_EMOJI} | Session Vote {ping}\n"
            f"> Please cast your vote below for the upcoming session. We require "
            f"**{config.REQUIRED_VOTES} votes** to start a session and if you vote, you are "
            f"committing to join. Failure to participate after voting will result in moderation."
        )
        view = VoteView(self, session_id, text, count=0)
        await channel.send(view=view)

        await interaction.response.send_message("Vote started.", ephemeral=True)

    async def handle_vote(self, interaction: discord.Interaction, session_id: str):
        expires = _check_cooldown(self._vote_cooldowns, interaction.user.id)
        if expires:
            await interaction.response.send_message(f"You're on cooldown, try again <t:{int(expires)}:R>.", ephemeral=True)
            return

        votes = self.vote_map.setdefault(session_id, {})
        user_id = interaction.user.id

        if user_id in votes:
            del votes[user_id]
            removed = True
        else:
            votes[user_id] = time.time()
            removed = False

        count = len(votes)
        text = (
            f"# {CLEARVIEW_EMOJI} | Session Vote\n"
            f"> Please cast your vote below for the upcoming session. We require "
            f"**{config.REQUIRED_VOTES} votes** to start a session and if you vote, you are "
            f"committing to join. Failure to participate after voting will result in moderation."
        )
        new_view = VoteView(self, session_id, text, count=count)
        await interaction.response.edit_message(view=new_view)
        await interaction.followup.send("Vote removed." if removed else "Vote counted!", ephemeral=True)

        if count >= config.REQUIRED_VOTES:
            await self._finalize_vote(interaction, session_id)

    async def handle_view_voters(self, interaction: discord.Interaction, session_id: str):
        votes = self.vote_map.get(session_id, {})
        mentions = [f"<@{uid}>" for uid in votes.keys()]
        content = "\n".join(mentions) if mentions else "No votes yet."
        await interaction.response.send_message(f"**Voters ({len(votes)}/{config.REQUIRED_VOTES})**\n{content}", ephemeral=True)

    async def _finalize_vote(self, interaction: discord.Interaction, session_id: str):
        votes = self.vote_map.get(session_id, {})
        voter_ids = list(votes.keys())

        await self._send_startup(interaction.channel, ping=True)

        try:
            await interaction.message.delete()
        except discord.HTTPException:
            pass

        for uid in voter_ids:
            user = interaction.guild.get_member(uid)
            if user is None:
                try:
                    user = await self.bot.fetch_user(uid)
                except discord.HTTPException:
                    continue
            try:
                dm_text = "Thanks for voting — the session has started! Join now to avoid getting moderated."
                dm_view = _announce_layout(dm_text, buttons=[_join_button()])
                await user.send(view=dm_view)
            except discord.HTTPException as e:
                log.warning(f"Could not DM {uid}: {e}")

        self.vote_map.pop(session_id, None)
        if self.active_poll_id == session_id:
            self.active_poll_id = None


async def setup(bot: commands.Bot):
    await bot.add_cog(Sessions(bot))