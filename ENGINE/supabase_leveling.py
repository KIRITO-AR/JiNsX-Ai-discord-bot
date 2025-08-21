# supabase_leveling.py - Enhanced Leveling System with Supabase Integration
import discord
from discord import app_commands
import logging
import math
import random
from datetime import datetime, timedelta
from typing import Dict, List, Tuple, Optional
from supabase_client import get_supabase

logger = logging.getLogger(__name__)

# Configuration
XP_PER_MESSAGE = (15, 25)  # Random XP gain per message (min, max)
LEVEL_UP_CHANNEL_NAMES = ['general', 'chat', 'level-up', 'announcements']
COOLDOWN_SECONDS = 60  # Cooldown between XP gains

class SupabaseLevelingSystem:
    def __init__(self):
        self.user_cooldowns = {}  # Track message cooldowns
        self.supabase = get_supabase()
        
    def calculate_xp_for_level(self, level: int) -> int:
        """Calculate total XP needed to reach a specific level"""
        if level <= 1:
            return 0
        return int(100 * (level ** 1.5))
    
    def calculate_level_from_xp(self, xp: int) -> int:
        """Calculate level from total XP"""
        if xp < 100:
            return 1
        level = int((xp / 100) ** (2/3))
        return max(1, level)
    
    def is_on_cooldown(self, user_id: str, guild_id: str) -> bool:
        """Check if user is on XP gain cooldown"""
        key = f"{user_id}_{guild_id}"
        if key not in self.user_cooldowns:
            return False
        return datetime.now() < self.user_cooldowns[key]
    
    def set_cooldown(self, user_id: str, guild_id: str):
        """Set XP gain cooldown for user"""
        key = f"{user_id}_{guild_id}"
        self.user_cooldowns[key] = datetime.now() + timedelta(seconds=COOLDOWN_SECONDS)
    
    async def add_xp(self, user: discord.Member, message: discord.Message) -> Optional[int]:
        """Add XP to a user and return new level if they leveled up, None otherwise"""
        # Get fresh Supabase instance
        self.supabase = get_supabase()
        if not self.supabase or not self.supabase.is_connected():
            logger.warning("Supabase not available, skipping XP gain")
            return None
            
        user_id = str(user.id)
        guild_id = str(message.guild.id)
        
        # Check cooldown
        if self.is_on_cooldown(user_id, guild_id):
            return None
        
        # Calculate XP gain
        xp_gain = random.randint(*XP_PER_MESSAGE)
        
        # Bonus XP for longer messages (up to 50% bonus)
        message_length = len(message.content)
        if message_length > 50:
            length_bonus = min(0.5, (message_length - 50) / 200)
            xp_gain = int(xp_gain * (1 + length_bonus))
        
        # Update user in database
        result = await self.supabase.add_user_xp(
            user_id, 
            guild_id, 
            xp_gain, 
            f"{user.name}#{user.discriminator}" if user.discriminator != "0" else user.name
        )
        
        if result:
            old_level, new_level = result
            
            # Set cooldown
            self.set_cooldown(user_id, guild_id)
            
            # Return new level if leveled up
            if new_level > old_level:
                logger.info(f"{user.name} leveled up from {old_level} to {new_level} in {message.guild.name}")
                return new_level
        
        return None
    
    async def get_user_data(self, user_id: str, guild_id: str) -> Optional[Dict]:
        """Get user's leveling data for a specific guild"""
        if not self.supabase or not self.supabase.is_connected():
            return None
        
        return await self.supabase.get_user_level(user_id, guild_id)
    
    async def get_leaderboard(self, guild_id: str, limit: int = 10, page: int = 1) -> List[Dict]:
        """Get top users by level/XP for a guild"""
        if not self.supabase or not self.supabase.is_connected():
            return []
        
        offset = (page - 1) * limit
        return await self.supabase.get_guild_leaderboard(guild_id, limit, offset)
    
    async def get_user_rank(self, user_id: str, guild_id: str) -> Optional[int]:
        """Get user's rank in the guild (1-based)"""
        if not self.supabase or not self.supabase.is_connected():
            return None
        
        return await self.supabase.get_user_rank(user_id, guild_id)
    
    def get_next_level_xp(self, current_xp: int, current_level: int) -> Tuple[int, int]:
        """Get XP needed for next level and total XP for next level"""
        next_level_total_xp = self.calculate_xp_for_level(current_level + 1)
        xp_needed = next_level_total_xp - current_xp
        return xp_needed, next_level_total_xp

# Global leveling system instance
supabase_leveling_system = SupabaseLevelingSystem()

async def send_level_up_message(user: discord.Member, new_level: int, guild: discord.Guild):
    """Send a level up notification message"""
    try:
        # Find a suitable channel
        target_channel = None
        for channel_name in LEVEL_UP_CHANNEL_NAMES:
            channel = discord.utils.get(guild.text_channels, name=channel_name)
            if channel and channel.permissions_for(guild.me).send_messages:
                target_channel = channel
                break
        
        if not target_channel:
            # Fallback to first available text channel
            for channel in guild.text_channels:
                if channel.permissions_for(guild.me).send_messages:
                    target_channel = channel
                    break
        
        if not target_channel:
            logger.warning(f"No suitable channel found for level up message in {guild.name}")
            return
        
        # Create level up embed
        embed = discord.Embed(
            title="🎉 Level Up!",
            description=f"Congratulations {user.mention}! You've reached **Level {new_level}**!",
            color=discord.Color.gold()
        )
        
        # Add milestone messages
        milestone_message = ""
        if new_level == 5:
            milestone_message = "🌟 You're getting the hang of this!"
        elif new_level == 10:
            milestone_message = "🔥 You're on fire!"
        elif new_level == 25:
            milestone_message = "💎 Quarter-century milestone!"
        elif new_level == 50:
            milestone_message = "👑 Half-century legend!"
        elif new_level == 100:
            milestone_message = "🏆 CENTURY CLUB! Amazing dedication!"
        elif new_level % 10 == 0:
            milestone_message = f"🎯 Level {new_level} milestone achieved!"
        
        if milestone_message:
            embed.add_field(name="Special Milestone", value=milestone_message, inline=False)
        
        # Get user's current stats from database
        user_data = await supabase_leveling_system.get_user_data(str(user.id), str(guild.id))
        rank = await supabase_leveling_system.get_user_rank(str(user.id), str(guild.id))
        
        if user_data:
            embed.add_field(
                name="📊 Stats", 
                value=f"**XP:** {user_data['xp']:,}\n**Messages:** {user_data['messages']:,}\n**Rank:** #{rank}", 
                inline=True
            )
            
            # Next level info
            xp_needed, next_level_total = supabase_leveling_system.get_next_level_xp(user_data['xp'], new_level)
            embed.add_field(
                name="🎯 Next Level", 
                value=f"**{xp_needed:,}** XP needed\nfor Level {new_level + 1}", 
                inline=True
            )
        
        embed.set_thumbnail(url=user.display_avatar.url)
        embed.set_footer(text=f"Keep chatting to gain more XP!")
        
        await target_channel.send(embed=embed)
        logger.info(f"Sent level up message for {user.name} (Level {new_level}) in {guild.name}")
        
    except Exception as e:
        logger.error(f"Failed to send level up message: {e}", exc_info=True)

def setup_supabase_leveling_commands(bot):
    """Setup Supabase-enhanced leveling slash commands"""
    
    # Create leveling command group
    level_group = app_commands.Group(name="level", description="Leveling system commands")
    
    @level_group.command(name="profile", description="View your or someone else's level profile")
    @app_commands.describe(user="The user whose profile to view (optional)")
    async def profile(interaction: discord.Interaction, user: discord.Member = None):
        if user is None:
            user = interaction.user
        
        if user.bot:
            await interaction.response.send_message("❌ Bots don't have level profiles!", ephemeral=True)
            return
        
        await interaction.response.defer()
        
        user_data = await supabase_leveling_system.get_user_data(str(user.id), str(interaction.guild.id))
        
        if not user_data:
            await interaction.followup.send(f"❌ No leveling data found for {user.display_name}.", ephemeral=True)
            return
        
        rank = await supabase_leveling_system.get_user_rank(str(user.id), str(interaction.guild.id))
        
        # Calculate progress to next level
        current_level = user_data['level']
        current_xp = user_data['xp']
        xp_needed, next_level_total = supabase_leveling_system.get_next_level_xp(current_xp, current_level)
        current_level_xp = supabase_leveling_system.calculate_xp_for_level(current_level)
        progress_xp = current_xp - current_level_xp
        level_xp_range = next_level_total - current_level_xp
        progress_percentage = (progress_xp / level_xp_range) * 100 if level_xp_range > 0 else 0
        
        # Create progress bar
        progress_bar_length = 20
        filled_length = int(progress_bar_length * progress_percentage // 100)
        progress_bar = "█" * filled_length + "░" * (progress_bar_length - filled_length)
        
        embed = discord.Embed(
            title=f"📊 {user.display_name}'s Profile",
            color=discord.Color.blue()
        )
        
        embed.add_field(
            name="🏆 Level & Rank",
            value=f"**Level:** {current_level}\n**Rank:** #{rank}\n**XP:** {current_xp:,}",
            inline=True
        )
        
        embed.add_field(
            name="📈 Progress",
            value=f"**Next Level:** {xp_needed:,} XP needed\n**Progress:** {progress_percentage:.1f}%\n`{progress_bar}`",
            inline=True
        )
        
        embed.add_field(
            name="💬 Activity",
            value=f"**Messages:** {user_data['messages']:,}\n**Total XP Gained:** {user_data.get('total_xp_gained', current_xp):,}",
            inline=True
        )
        
        embed.set_thumbnail(url=user.display_avatar.url)
        embed.set_footer(text=f"Keep chatting to gain XP! • {COOLDOWN_SECONDS}s cooldown between XP gains")
        
        await interaction.followup.send(embed=embed)
    
    @level_group.command(name="leaderboard", description="View the server's level leaderboard")
    @app_commands.describe(page="Page number to view (default: 1)")
    async def leaderboard(interaction: discord.Interaction, page: int = 1):
        if page < 1:
            page = 1
        
        await interaction.response.defer()
        
        per_page = 10
        leaderboard_data = await supabase_leveling_system.get_leaderboard(str(interaction.guild.id), per_page, page)
        
        if not leaderboard_data:
            await interaction.followup.send("❌ No leveling data found for this server!", ephemeral=True)
            return
        
        embed = discord.Embed(
            title=f"🏆 {interaction.guild.name} Leaderboard",
            description=f"Top users by level and XP • Page {page}",
            color=discord.Color.gold()
        )
        
        leaderboard_text = ""
        for entry in leaderboard_data:
            rank = entry["rank"]
            user_id = entry["user_id"]
            username = entry.get("username", "Unknown User")
            level = entry["level"]
            xp = entry["xp"]
            messages = entry["messages"]
            
            # Medal emojis for top 3
            if rank == 1:
                medal = "🥇"
            elif rank == 2:
                medal = "🥈"
            elif rank == 3:
                medal = "🥉"
            else:
                medal = f"**{rank}.**"
            
            leaderboard_text += f"{medal} **{username}**\n"
            leaderboard_text += f"   Level {level} • {xp:,} XP • {messages:,} messages\n\n"
        
        embed.description = f"Top users by level and XP • Page {page}\n\n{leaderboard_text}"
        
        # Find user's rank if they're not on this page
        user_rank = await supabase_leveling_system.get_user_rank(str(interaction.user.id), str(interaction.guild.id))
        if user_rank:
            user_data = await supabase_leveling_system.get_user_data(str(interaction.user.id), str(interaction.guild.id))
            if user_data:
                embed.set_footer(text=f"Your rank: #{user_rank} • Level {user_data['level']} • {user_data['xp']:,} XP")
        
        await interaction.followup.send(embed=embed)
    
    @level_group.command(name="reset", description="Reset a user's level data (Admin only)")
    @app_commands.describe(user="The user whose level data to reset")
    @app_commands.checks.has_permissions(manage_guild=True)
    async def reset_user(interaction: discord.Interaction, user: discord.Member):
        await interaction.response.defer()
        
        # Get fresh Supabase instance
        supabase = get_supabase()
        if not supabase or not supabase.is_connected():
            await interaction.followup.send("❌ Database not available!", ephemeral=True)
            return
            
        success = await supabase.reset_user_level(str(user.id), str(interaction.guild.id))
        
        if success:
            embed = discord.Embed(
                title="✅ User Level Reset",
                description=f"Successfully reset {user.mention}'s level data.",
                color=discord.Color.green()
            )
            await interaction.followup.send(embed=embed)
        else:
            await interaction.followup.send(f"❌ Failed to reset {user.mention}'s level data.", ephemeral=True)
    
    @level_group.command(name="settings", description="Configure leveling system settings (Admin only)")
    @app_commands.describe(
        xp_per_message_min="Minimum XP gained per message (default: 15)",
        xp_per_message_max="Maximum XP gained per message (default: 25)",
        cooldown_seconds="Cooldown between XP gains in seconds (default: 60)",
        level_up_notifications="Enable/disable level-up notifications (default: True)"
    )
    @app_commands.checks.has_permissions(manage_guild=True)
    async def settings(
        interaction: discord.Interaction, 
        xp_per_message_min: int = None,
        xp_per_message_max: int = None, 
        cooldown_seconds: int = None,
        level_up_notifications: bool = None
    ):
        await interaction.response.defer()
        global XP_PER_MESSAGE, COOLDOWN_SECONDS
        
        # Get fresh Supabase instance
        supabase = get_supabase()
        if not supabase or not supabase.is_connected():
            await interaction.followup.send("❌ Database not available!", ephemeral=True)
            return
        
        # If no parameters provided, show current settings
        if all(param is None for param in [xp_per_message_min, xp_per_message_max, cooldown_seconds, level_up_notifications]):
            embed = discord.Embed(
                title="⚙️ Current Leveling Settings",
                description=f"Settings for **{interaction.guild.name}**",
                color=discord.Color.blue()
            )
            
            embed.add_field(
                name="💎 XP Per Message", 
                value=f"{XP_PER_MESSAGE[0]} - {XP_PER_MESSAGE[1]} XP", 
                inline=True
            )
            embed.add_field(
                name="⏱️ Cooldown", 
                value=f"{COOLDOWN_SECONDS} seconds", 
                inline=True
            )
            embed.add_field(
                name="🔔 Notifications", 
                value="Enabled", 
                inline=True
            )
            
            embed.add_field(
                name="📝 How to Update", 
                value="Use the command parameters to change settings:\n"
                      "`/level settings xp_per_message_min:10 xp_per_message_max:30`", 
                inline=False
            )
            
            await interaction.followup.send(embed=embed)
            return
        
        # Validate inputs
        if xp_per_message_min is not None and (xp_per_message_min < 1 or xp_per_message_min > 100):
            await interaction.followup.send("❌ Minimum XP must be between 1 and 100!", ephemeral=True)
            return
            
        if xp_per_message_max is not None and (xp_per_message_max < 1 or xp_per_message_max > 100):
            await interaction.followup.send("❌ Maximum XP must be between 1 and 100!", ephemeral=True)
            return
            
        if xp_per_message_min is not None and xp_per_message_max is not None and xp_per_message_min > xp_per_message_max:
            await interaction.followup.send("❌ Minimum XP cannot be greater than maximum XP!", ephemeral=True)
            return
            
        if cooldown_seconds is not None and (cooldown_seconds < 0 or cooldown_seconds > 3600):
            await interaction.followup.send("❌ Cooldown must be between 0 and 3600 seconds (1 hour)!", ephemeral=True)
            return
        
        # Update global settings (in a real implementation, these would be per-guild)
        changes = []
        current_min, current_max = XP_PER_MESSAGE
        
        if xp_per_message_min is not None:
            XP_PER_MESSAGE = (xp_per_message_min, current_max)
            changes.append(f"• Min XP per message: **{xp_per_message_min}**")
            current_min = xp_per_message_min
            
        if xp_per_message_max is not None:
            XP_PER_MESSAGE = (current_min, xp_per_message_max)
            changes.append(f"• Max XP per message: **{xp_per_message_max}**")
            
        if cooldown_seconds is not None:
            COOLDOWN_SECONDS = cooldown_seconds
            changes.append(f"• XP cooldown: **{cooldown_seconds} seconds**")
            
        if level_up_notifications is not None:
            notification_status = "enabled" if level_up_notifications else "disabled"
            changes.append(f"• Level-up notifications: **{notification_status}**")
        
        # Note: Settings are currently stored in-memory only
        # Database persistence requires additional table columns
        logger.info(f"Settings updated in-memory for guild {interaction.guild.id}: {changes}")
        
        embed = discord.Embed(
            title="✅ Settings Updated",
            description=f"Leveling settings updated for **{interaction.guild.name}**",
            color=discord.Color.green()
        )
        
        embed.add_field(
            name="🔄 Changes Made",
            value="\n".join(changes) if changes else "No changes made",
            inline=False
        )
        
        embed.add_field(
            name="ℹ️ Note",
            value="Settings are active for this session. Database persistence will be added in a future update.",
            inline=False
        )
        
        await interaction.followup.send(embed=embed)

    @level_group.command(name="stats", description="View database statistics")
    @app_commands.checks.has_permissions(manage_guild=True)
    async def stats(interaction: discord.Interaction):
        await interaction.response.defer()
        
        # Get fresh Supabase instance
        supabase = get_supabase()
        if not supabase or not supabase.is_connected():
            await interaction.followup.send("❌ Database not available!", ephemeral=True)
            return
        
        stats = await supabase.get_stats()
        
        embed = discord.Embed(
            title="📊 Database Statistics",
            color=discord.Color.blurple()
        )
        
        embed.add_field(name="👥 Total Users", value=f"{stats.get('total_users', 0):,}", inline=True)
        embed.add_field(name="🏰 Total Guilds", value=f"{stats.get('total_guilds', 0):,}", inline=True)
        embed.add_field(name="💬 Conversations", value=f"{stats.get('total_conversations', 0):,}", inline=True)
        embed.add_field(name="⚠️ Warnings", value=f"{stats.get('total_warnings', 0):,}", inline=True)
        
        await interaction.followup.send(embed=embed)
    
    # Add the group to the bot
    bot.tree.add_command(level_group)
    
    logger.info("✅ Supabase leveling commands setup complete")

def setup_supabase_leveling_system(bot):
    """Setup the complete Supabase leveling system"""
    setup_supabase_leveling_commands(bot)
    logger.info("✅ Supabase leveling system setup complete")
