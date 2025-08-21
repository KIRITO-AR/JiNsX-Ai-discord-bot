# main.py - REVISED FOR SYSTEM INSTRUCTION PERSONALITY
import sys
import os

# Add the current directory to Python path to ensure imports work
sys.path.append(os.path.dirname(os.path.abspath(__file__)))

import discord
from discord import app_commands
import json
import asyncio
import google.generativeai as genai
import logging
from dotenv import load_dotenv
from aiohttp import web
import threading

# Import setup functions from your other modules
from music import setup_music_commands
from fun import setup_fun_commands
from gemini import setup_gemini_commands # Note: this module might need review if it also sets model or safety
from admin import setup_admin_commands
from eventhandler import setup_event_handler
from aitools import setup_ai_tools_commands
from personnality import setup_personality_commands
from utility import setup_utility_commands
from verification import setup_verification_system
from leveling import setup_leveling_system
from supabase_leveling import setup_supabase_leveling_system
from texthandler import cleanup_memory_periodic, debug_memory_status
from supabase_client import initialize_supabase
# from analytics import setup_analytics_commands  # Disabled - using supabase_memory.py instead
from games import setup_games_commands
from video import setup_video_commands
from mention_commands import setup_mention_commands
from bot_statistics import initialize_stats_manager, get_stats_manager


# Set up logging
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

# --- Configuration Loading ---
# Load environment variables from .env file (for local development)
load_dotenv()

try:
    # Try to load from environment variables first (for Railway/Render deployment)
    TOKEN = os.getenv('DISCORD_TOKEN')
    GEMINI_API_KEY = os.getenv('GEMINI_API_KEY')
    SUPABASE_URL = os.getenv('SUPABASE_URL')
    SUPABASE_KEY = os.getenv('SUPABASE_KEY')
    
    # If not found in environment, try config.json (for local development)
    if not TOKEN:
        logger.info("Environment variables not found, trying config.json...")
        config_path = os.path.join(os.path.dirname(__file__), 'config.json')
        with open(config_path, 'r') as f:
            config = json.load(f)
        TOKEN = config['token']
        GEMINI_API_KEY = config['gemini_api_key']
        SUPABASE_URL = config.get('supabase_url')
        SUPABASE_KEY = config.get('supabase_key')
        logger.info("Configuration loaded from config.json")
    else:
        # Create a config dict for compatibility with existing code
        config = {
            'token': TOKEN,
            'gemini_api_key': GEMINI_API_KEY,
            'supabase_url': SUPABASE_URL,
            'supabase_key': SUPABASE_KEY,
            'gemini_api_key_2': os.getenv('GEMINI_API_KEY_2'),
            'HF_TOKEN': os.getenv('HF_TOKEN'),
            'giphy_api_key': os.getenv('GIPHY_API_KEY'),
            'spotify_client_id': os.getenv('SPOTIFY_CLIENT_ID'),
            'spotify_client_secret': os.getenv('SPOTIFY_CLIENT_SECRET')
        }
        logger.info("Configuration loaded from environment variables")
    
    logger.info("Configuration loaded successfully")
except FileNotFoundError:
    logger.error("Error: config.json not found and environment variables not set.")
    exit()
except KeyError as e:
    logger.error(f"Error: The key '{e.args[0]}' was not found in config.json.")
    exit()

# --- Configure the Gemini API ONCE ---
try:
    genai.configure(api_key=GEMINI_API_KEY)
    logger.info("Gemini API configured successfully")
except Exception as e:
    logger.critical(f"FATAL: Failed to configure Gemini API: {e}")
    exit()

# --- Initialize Supabase ---
supabase_manager = None
if SUPABASE_URL and SUPABASE_KEY:
    try:
        supabase_manager = initialize_supabase(SUPABASE_URL, SUPABASE_KEY)
        logger.info("Supabase initialized successfully")
    except Exception as e:
        logger.error(f"Failed to initialize Supabase: {e}")
        logger.info("Bot will continue with JSON file storage as fallback")
        supabase_manager = None
else:
    logger.warning("Supabase credentials not found in config. Using JSON file storage.")

# --- Bot Class Setup - REVISED FOR SYSTEM INSTRUCTION PERSONALITY ---
class MyBot(discord.Client):
    def __init__(self, *, intents: discord.Intents):
        super().__init__(intents=intents)
        self.tree = app_commands.CommandTree(self)
        self.config = config
        self.song_queues = {} # This stores your music queues for each guild
        
        # Add Supabase manager to bot instance
        self.supabase_manager = supabase_manager
        
        # Initialize statistics manager
        self.stats_manager = None
        
        self.conversation_history = {}
        # Initialize a BASE Gemini model WITHOUT fixed system_instruction or safety_settings here.
        # System instructions and dynamic safety will be handled in text_handler.py.
        from gemini_config import get_model
        self.gemini_model = get_model('flash15normal')  # Fast processing for base model
        # Note: If 'gemini-1.5-flash-latest-8b' is a specific valid model, keep it.
        # Otherwise, 'gemini-1.5-flash-latest' is the common alias.

    async def start_health_server(self):
        """Start a simple health check server for Railway/Render"""
        async def health_check(request):
            return web.Response(text="Bot is running!", status=200)
        
        app = web.Application()
        app.router.add_get('/health', health_check)
        app.router.add_get('/', health_check)  # Root endpoint
        
        runner = web.AppRunner(app)
        await runner.setup()
        
        port = int(os.getenv('PORT', 8000))
        site = web.TCPSite(runner, '0.0.0.0', port)
        await site.start()
        logger.info(f"Health check server started on port {port}")

    async def setup_hook(self):
        """This is called once when the bot logs in."""
        logger.info("Running setup_hook...")
        
        # Start health check server for Railway/Render
        await self.start_health_server()
        
        # Initialize and start statistics manager
        api_url = os.getenv('BOT_STATS_API_URL')
        api_key = os.getenv('BOT_STATS_API_KEY')
        if api_url and api_key:
            self.stats_manager = initialize_stats_manager(api_url, api_key)
            await self.stats_manager.initialize()
            logger.info("✓ Bot statistics manager initialized")
        else:
            logger.info("Bot statistics disabled - API URL or key not configured")
        
        try:
            setup_music_commands(self)
            logger.info("✓ Music commands loaded")
            
            setup_fun_commands(self)
            logger.info("✓ Fun commands loaded")
            
            setup_gemini_commands(self)
            logger.info("✓ Gemini commands loaded")

            setup_admin_commands(self)
            logger.info("✓ Admin commands loaded")
            
            setup_event_handler(self)
            logger.info("✓ Event handler loaded")
            
            setup_ai_tools_commands(self)
            logger.info("✓ AI tools commands loaded")
            setup_personality_commands(self)
            logger.info("✓ Personality commands loaded")
            setup_utility_commands(self)
            logger.info("✓ Utility commands loaded")
            
            setup_verification_system(self)
            logger.info("✓ Verification system loaded")
            
            # Setup leveling system (Supabase or fallback to JSON)
            if SUPABASE_URL and SUPABASE_KEY:
                setup_supabase_leveling_system(self)
                logger.info("✓ Supabase leveling system loaded")
            else:
                setup_leveling_system(self)
                logger.info("✓ JSON leveling system loaded")
            
            # Analytics system disabled - using supabase_memory.py for conversation history instead
            # setup_analytics_commands(self)
            # logger.info("✓ Analytics system loaded")
            
            # Setup games system
            setup_games_commands(self)
            logger.info("✓ Games system loaded")
            
            # Setup video system
            setup_video_commands(self)
            logger.info("✓ Video system loaded")
            
            # Setup mention command system
            setup_mention_commands(self)
            logger.info("✓ Mention command system loaded")
            

            
            # Start memory cleanup task
            asyncio.create_task(cleanup_memory_periodic())
            logger.info("✓ Memory cleanup task started")
            
            # Debug memory system status
            debug_memory_status()
            
            # Start periodic statistics sync
            if self.stats_manager:
                await self.stats_manager.start_periodic_sync(self, interval=60)
                logger.info("✓ Statistics periodic sync started")
            
            logger.info("Syncing slash commands...")
            synced = await self.tree.sync()
            logger.info(f"✓ Synced {len(synced)} slash commands successfully")
            
        except Exception as e:
            logger.error(f"Error in setup_hook: {e}", exc_info=True)

    async def on_ready(self):
        logger.info(f'✓ Logged in as {self.user} (ID: {self.user.id})')
        logger.info(f'✓ Connected to {len(self.guilds)} servers')
        
        # Test the event system
        logger.info(f'🧪 Testing event system - Bot has access to {len(self.guilds)} guilds')
        for guild in self.guilds:
            logger.info(f'   - Guild: {guild.name} (ID: {guild.id}) - Members: {guild.member_count}')
        
        # Update initial bot statistics
        if self.stats_manager:
            await self.stats_manager.update_stats(
                active_users=len(self.users),
                total_servers=len(self.guilds),
                uptime=99.9
            )
            logger.info("✓ Initial bot statistics updated")
        
        activity = discord.Activity(
            type=discord.ActivityType.listening, 
            name="/music play • /ask • /meme"
        )
        await self.change_presence(activity=activity, status=discord.Status.online)
        logger.info('------')
        logger.info('Bot is ready and online!')

    async def on_guild_join(self, guild):
        """Called when bot joins a new server"""
        logger.info(f"Joined new server: {guild.name} (ID: {guild.id})")
        self.song_queues[guild.id] = []
        
        # Update statistics for server join
        if self.stats_manager:
            await self.stats_manager.increment_counter('servers', 1)
            logger.info("✓ Server join tracked in statistics")
        
        # Attempt to post a welcome/guide message
        try:
            # Prefer the system channel if it exists and is usable
            target_channel = guild.system_channel
            if not target_channel or not target_channel.permissions_for(guild.me).send_messages:
                # Fallback: find first text channel the bot can send to
                target_channel = None
                for channel in guild.text_channels:
                    if channel.permissions_for(guild.me).send_messages:
                        target_channel = channel
                        break

            if not target_channel:
                return

            embed = discord.Embed(
                title=f"👋 Hello {guild.name}! I'm JiNsX AI Bot",
                description=(
                    "Thanks for inviting me! Here's a quick guide to get started.\n\n"
                    "Use the slash command menu (/) to discover everything I can do."
                ),
                color=discord.Color.blurple()
            )

            # Getting started
            embed.add_field(
                name="Getting Started",
                value=(
                    "- Use `/music play <url|search>` to start music in your voice channel.\n"
                    "- Use `/ai image_generator <prompt>` to create images.\n"
                    "- Use `/ai edit_image` to edit an uploaded image by instruction.\n"
                    "- Music messages include controls (Previous • Pause/Resume • Next • Volume)."
                ),
                inline=False
            )

            # Music commands
            embed.add_field(
                name="Music Commands",
                value=(
                    "`/music play`, `/music pause`, `/music resume`, `/music skip`, `/music next`,\n"
                    "`/music nowplaying`, `/music queue`, `/music stop`, `/music leave`"
                ),
                inline=False
            )

            # AI tools (non-admin)
            embed.add_field(
                name="AI Tools (Everyone)",
                value=(
                    "`/ai summarize`, `/ai translate`, `/ai say`, `/ai image_generator`,\n"
                    "`/ai edit_image`, `/ai create_meme`, `/ai design_logo`"
                ),
                inline=False
            )

            # Admin only commands
            embed.add_field(
                name="Admin Only",
                value=(
                    "`/ai add_faq` — add a Q/A to the FAQ knowledge base\n"
                    "`/ai server_report` — weekly server activity analysis\n"
                    "`/ai emoji_stats` — top used custom emojis leaderboard\n"
                    "`/ai setup_verification` — checks verification roles/channel/permissions"
                ),
                inline=False
            )

            embed.set_footer(text="Tip: manage command permissions to restrict admin-only features.")

            await target_channel.send(embed=embed)
        except Exception as e:
            logger.error(f"Failed to send welcome message in guild {guild.id}: {e}", exc_info=True)

    async def on_guild_remove(self, guild):
        """Called when bot leaves a server"""
        logger.info(f"Left server: {guild.name} (ID: {guild.id})")
        
        # Clean up song queue
        if guild.id in self.song_queues:
            del self.song_queues[guild.id]
        
        # Update statistics for server leave
        if self.stats_manager:
            await self.stats_manager.increment_counter('servers', -1)
            logger.info("✓ Server leave tracked in statistics")

    async def on_member_join(self, member):
        """Called when a new member joins - handle both verification and welcome"""
        try:
            # Call verification system if it exists and is enabled
            if hasattr(self, 'verification_on_member_join'):
                await self.verification_on_member_join(member)
            
            # Always send universal welcome message, but only to welcome channels
            await self.send_universal_welcome(member)
        except Exception as e:
            logger.error(f"Error in on_member_join: {e}", exc_info=True)
    
    async def send_universal_welcome(self, member):
        """Send a welcome message to new members regardless of verification settings"""
        try:
            guild = member.guild
            
            # Check if welcome system is disabled for this guild
            if hasattr(self, 'welcome_settings') and guild.id in self.welcome_settings:
                if not self.welcome_settings[guild.id]['enabled']:
                    logger.info(f"Welcome system disabled for guild: {guild.name}")
                    return
            
            # Find the appropriate welcome channel - ONLY welcome-specific channels
            welcome_channel = None
            
            # Priority order for welcome channels:
            # 1. Configured welcome channel (if set up via admin command)
            # 2. Channel named "welcome" only
            # 3. Skip if no dedicated welcome channel exists
            
            # Check configured welcome channel first
            if hasattr(self, 'welcome_settings') and guild.id in self.welcome_settings:
                configured_channel_id = self.welcome_settings[guild.id]['channel_id']
                configured_channel = guild.get_channel(configured_channel_id)
                if configured_channel and configured_channel.permissions_for(guild.me).send_messages:
                    welcome_channel = configured_channel
            
            # Look for ONLY welcome channel (no general, chat, etc.)
            if not welcome_channel:
                welcome_channel_names = ["welcome"]  # Only dedicated welcome channels
                for channel_name in welcome_channel_names:
                    channel = discord.utils.get(guild.text_channels, name=channel_name)
                    if channel and channel.permissions_for(guild.me).send_messages:
                        welcome_channel = channel
                        break
            
            if not welcome_channel:
                logger.info(f"No dedicated #welcome channel found in {guild.name} - skipping universal welcome to prevent spam")
                return
            
            # Create welcome embed
            embed = discord.Embed(
                title=f"🎉 Welcome to {guild.name}!",
                description=(
                    f"Hello {member.mention}! Welcome to our amazing community!\n\n"
                    "**We're excited to have you here!** 🎊\n\n"
                    "**Quick Start Guide:**\n"
                    "• Check out the rules and guidelines\n"
                    "• Introduce yourself in the community\n"
                    "• Use `/help` to see all available commands\n"
                    "• Join voice channels to chat with others\n\n"
                    "**Popular Commands:**\n"
                    "• `/music play <song>` - Play music in voice channels\n"
                    "• `/ai image_generator <prompt>` - Create AI images\n"
                    "• `/fun joke` - Get a random joke\n"
                    "• `/games trivia` - Play trivia games\n\n"
                    "**Member Count:** You are member #{guild.member_count}!"
                ),
                color=discord.Color.green()
            )
            
            # Add member info
            embed.add_field(
                name="👤 Member Info",
                value=(
                    f"**Name:** {member.display_name}\n"
                    f"**Joined:** <t:{int(member.joined_at.timestamp())}:R>\n"
                    f"**Account Created:** <t:{int(member.created_at.timestamp())}:R>"
                ),
                inline=True
            )
            
            # Add server info
            embed.add_field(
                name="🏠 Server Info",
                value=(
                    f"**Server:** {guild.name}\n"
                    f"**Owner:** {guild.owner.mention}\n"
                    f"**Channels:** {len(guild.channels)}"
                ),
                inline=True
            )
            
            # Add avatar
            if member.avatar:
                embed.set_thumbnail(url=member.avatar.url)
            
            embed.set_footer(text=f"Welcome to {guild.name} • Enjoy your stay!")
            embed.timestamp = member.joined_at
            
            # Send the welcome message
            await welcome_channel.send(content=member.mention, embed=embed)
            logger.info(f"Sent universal welcome message for {member.name} in {guild.name} to {welcome_channel.name}")
            
        except discord.Forbidden:
            logger.error(f"Bot lacks permission to send welcome message in guild: {member.guild.name}")
        except Exception as e:
            logger.error(f"Error sending universal welcome for {member.name}: {e}", exc_info=True)

    async def on_voice_state_update(self, member, before, after):
        """Handle voice state updates - disconnect if alone"""
        if member == self.user:
            return
            
        for guild_id in list(self.song_queues.keys()):
            guild = self.get_guild(guild_id)
            if not guild:
                if guild_id in self.song_queues:
                    del self.song_queues[guild_id]
                continue

            voice_client = guild.voice_client
            if voice_client and voice_client.channel:
                members = [m for m in voice_client.channel.members if not m.bot]
                if len(members) == 0:
                    logger.info(f"Bot is alone in voice channel, disconnecting from guild {guild_id}")
                    try:
                        voice_client.stop()
                        await voice_client.disconnect()
                        if guild_id in self.song_queues:
                            del self.song_queues[guild_id]
                    except Exception as e:
                        logger.error(f"Error disconnecting from empty voice channel for guild {guild_id}: {e}", exc_info=True)

async def main():
    intents = discord.Intents.default()
    intents.message_content = True  # This is crucial for reading messages
    intents.guilds = True
    intents.voice_states = True
    intents.members = True
    intents.guild_messages = True

    logger.info("Starting bot...")
    bot = MyBot(intents=intents)
    
    try:
        await bot.start(TOKEN)
    except discord.LoginFailure:
        logger.critical("ERROR: Invalid bot token!")
    except Exception as e:
        logger.critical(f"ERROR: Failed to start bot: {e}", exc_info=True)

if __name__ == "__main__":
    try:
        asyncio.run(main())
    except KeyboardInterrupt:
        logger.info("\nBot stopped by user")
    except Exception as e:
        logger.critical(f"Fatal error: {e}", exc_info=True)