# personality_commands.py - FIXED VERSION
# This file handles setting a custom personality for the bot.

import discord
from discord import app_commands
import logging
from supabase_client import get_supabase

logger = logging.getLogger(__name__)

async def load_personality(guild_id):
    """Load personality for a specific guild from Supabase"""
    supabase = get_supabase()
    if not supabase or not supabase.is_connected():
        logger.warning("Supabase not available for personality loading")
        return None
    
    try:
        result = await supabase.get_personality(str(guild_id))
        return result.get("personality") if result else None
    except Exception as e:
        logger.error(f"Error loading personality for guild {guild_id}: {e}")
        return None

async def save_personality(guild_id, personality):
    """Save personality for a specific guild to Supabase"""
    supabase = get_supabase()
    if not supabase or not supabase.is_connected():
        logger.warning("Supabase not available for personality saving")
        return False
    
    try:
        success = await supabase.set_personality(str(guild_id), personality)
        return success
    except Exception as e:
        logger.error(f"Error saving personality for guild {guild_id}: {e}")
        return False

def setup_personality_commands(bot):
    
    @bot.tree.command(name="set_personality", description="Sets a custom personality for the bot's conversations.")
    @app_commands.describe(prompt="The system prompt defining the bot's personality (e.g., 'You are a sarcastic pirate').")
    @app_commands.checks.has_permissions(manage_guild=True)
    async def set_personality(interaction: discord.Interaction, prompt: str):
        # Always defer first if there's any chance of multiple responses or async work
        await interaction.response.defer(ephemeral=True) # Defer the response

        try:
            guild_id = str(interaction.guild.id)
            success = await save_personality(guild_id, prompt)
            
            if success:
                await interaction.followup.send(f"✅ Personality updated! The bot will now act as: '{prompt}'", ephemeral=True)
            else:
                await interaction.followup.send("❌ Failed to save personality. Database may be unavailable.", ephemeral=True)
        except Exception as e:
            logger.error(f"Error in set_personality: {e}", exc_info=True) # Use logger, add exc_info
            if not interaction.response.is_done(): # Check if not already responded (though defer handles this)
                await interaction.followup.send(f"❌ An error occurred: {e}", ephemeral=True)

    @set_personality.error
    async def on_set_personality_error(interaction: discord.Interaction, error: app_commands.AppCommandError):
        try:
            # Ensure error response is handled without double-sending
            if not interaction.response.is_done(): # Check if not already acknowledged
                await interaction.response.defer(ephemeral=True) # Defer if not already acknowledged

            if isinstance(error, app_commands.MissingPermissions):
                await interaction.followup.send("❌ You need the 'Manage Server' permission to use this command.", ephemeral=True)
            else:
                logger.error(f"set_personality error: {error}", exc_info=True) # Use logger
                await interaction.followup.send(f"❌ An error occurred: {error}", ephemeral=True)
        except discord.errors.NotFound:
            # Interaction has already expired
            return
        except Exception as e:
            logger.error(f"Error in error handler for set_personality: {e}", exc_info=True) # Use logger

    @bot.tree.command(name="get_personality", description="Gets the current personality of the bot.")
    async def get_personality(interaction: discord.Interaction):
        # Defer first to avoid "Unknown interaction" if response takes time or has conditional paths
        await interaction.response.defer(ephemeral=True)

        try:
            guild_id = str(interaction.guild.id)
            personality = await load_personality(guild_id)
            
            if personality:
                await interaction.followup.send(f"🤖 The current personality is: **'{personality}'**", ephemeral=True)
            else:
                await interaction.followup.send("🤖 No custom personality is set. Using default: **'a helpful AI assistant'**", ephemeral=True)
                
        except Exception as e:
            logger.error(f"Error in get_personality: {e}", exc_info=True) # Use logger, add exc_info
            if not interaction.response.is_done():
                await interaction.followup.send(f"❌ An error occurred: {e}", ephemeral=True)