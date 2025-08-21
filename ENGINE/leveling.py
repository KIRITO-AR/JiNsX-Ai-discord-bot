# leveling.py - Comprehensive Leveling System
import discord
from discord import app_commands
import json
import os
import asyncio
import logging
import math
import random
from datetime import datetime, timedelta
from typing import Dict, List, Tuple, Optional

logger = logging.getLogger(__name__)

# Configuration
LEVELS_FILE = 'levels.json'
XP_PER_MESSAGE = (15, 25)  # Random XP gain per message (min, max)
LEVEL_UP_CHANNEL_NAMES = ['general', 'chat', 'level-up', 'announcements']  # Channels to send level-up messages
COOLDOWN_SECONDS = 60  # Cooldown between XP gains (prevents spam)

class LevelingSystem:
    def __init__(self):
        self.data = self.load_data()
        self.user_cooldowns = {}  # Track message cooldowns
        
    def load_data(self) -> Dict:
        """Load leveling data from JSON file"""
        if os.path.exists(LEVELS_FILE):
            try:
                with open(LEVELS_FILE, 'r', encoding='utf-8') as f:
                    return json.load(f)
            except (json.JSONDecodeError, FileNotFoundError) as e:
                logger.warning(f"Could not load levels file: {e}, creating new data.")
        
        return {
            "users": {},  # user_id -> {guild_id -> {xp, level, messages, last_message}}
            "settings": {
                "xp_per_message": list(XP_PER_MESSAGE),
                "cooldown": COOLDOWN_SECONDS,
                "level_up_notifications": True
            }
        }
    
    def save_data(self):
        """Save leveling data to JSON file"""
        try:
            with open(LEVELS_FILE, 'w', encoding='utf-8') as f:
                json.dump(self.data, f, indent=2, ensure_ascii=False)
        except Exception as e:
            logger.error(f"Failed to save levels data: {e}")
    
    def calculate_xp_for_level(self, level: int) -> int:
        """Calculate total XP needed to reach a specific level"""
        if level <= 1:
            return 0
        # Formula: XP = 100 * level^1.5 (gets progressively harder)
        return int(100 * (level ** 1.5))
    
    def calculate_level_from_xp(self, xp: int) -> int:
        """Calculate level from total XP"""
        if xp < 100:
            return 1
        # Reverse of the XP formula
        level = int((xp / 100) ** (2/3))
        return max(1, level)
    
    def get_user_data(self, user_id: str, guild_id: str) -> Dict:
        """Get user's leveling data for a specific guild"""
        if user_id not in self.data["users"]:
            self.data["users"][user_id] = {}
        
        if guild_id not in self.data["users"][user_id]:
            self.data["users"][user_id][guild_id] = {
                "xp": 0,
                "level": 1,
                "messages": 0,
                "last_message": None,
                "total_xp_gained": 0
            }
        
        return self.data["users"][user_id][guild_id]
    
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
        """
        Add XP to a user and return new level if they leveled up, None otherwise
        """
        user_id = str(user.id)
        guild_id = str(message.guild.id)
        
        # Check cooldown
        if self.is_on_cooldown(user_id, guild_id):
            return None
        
        # Get user data
        user_data = self.get_user_data(user_id, guild_id)
        old_level = user_data["level"]
        
        # Calculate XP gain
        xp_gain = random.randint(*XP_PER_MESSAGE)
        
        # Bonus XP for longer messages (up to 50% bonus)
        message_length = len(message.content)
        if message_length > 50:
            length_bonus = min(0.5, (message_length - 50) / 200)
            xp_gain = int(xp_gain * (1 + length_bonus))
        
        # Update user data
        user_data["xp"] += xp_gain
        user_data["messages"] += 1
        user_data["total_xp_gained"] += xp_gain
        user_data["last_message"] = datetime.now().isoformat()
        
        # Calculate new level
        new_level = self.calculate_level_from_xp(user_data["xp"])
        user_data["level"] = new_level
        
        # Set cooldown
        self.set_cooldown(user_id, guild_id)
        
        # Save data
        self.save_data()
        
        # Return new level if leveled up
        if new_level > old_level:
            logger.info(f"{user.name} leveled up from {old_level} to {new_level} in {message.guild.name}")
            return new_level
        
        return None
    
    def get_leaderboard(self, guild_id: str, limit: int = 10) -> List[Tuple[str, Dict]]:
        """Get top users by level/XP for a guild"""
        guild_users = []
        
        for user_id, user_guilds in self.data["users"].items():
            if guild_id in user_guilds:
                guild_users.append((user_id, user_guilds[guild_id]))
        
        # Sort by level first, then by XP
        guild_users.sort(key=lambda x: (x[1]["level"], x[1]["xp"]), reverse=True)
        
        return guild_users[:limit]
    
    def get_user_rank(self, user_id: str, guild_id: str) -> Optional[int]:
        """Get user's rank in the guild (1-based)"""
        leaderboard = self.get_leaderboard(guild_id, limit=None)  # Get all users
        
        for rank, (uid, _) in enumerate(leaderboard, 1):
            if uid == user_id:
                return rank
        
        return None
    
    def get_next_level_xp(self, current_xp: int, current_level: int) -> Tuple[int, int]:
        """Get XP needed for next level and total XP for next level"""
        next_level_total_xp = self.calculate_xp_for_level(current_level + 1)
        xp_needed = next_level_total_xp - current_xp
        return xp_needed, next_level_total_xp

# Global leveling system instance
leveling_system = LevelingSystem()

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
        
        # Add some level milestones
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
        
        # Get user's current stats
        user_data = leveling_system.get_user_data(str(user.id), str(guild.id))
        rank = leveling_system.get_user_rank(str(user.id), str(guild.id))
        
        embed.add_field(name="📊 Stats", value=f"**XP:** {user_data['xp']:,}\n**Messages:** {user_data['messages']:,}\n**Rank:** #{rank}", inline=True)
        
        # Next level info
        xp_needed, next_level_total = leveling_system.get_next_level_xp(user_data['xp'], new_level)
        embed.add_field(name="🎯 Next Level", value=f"**{xp_needed:,}** XP needed\nfor Level {new_level + 1}", inline=True)
        
        embed.set_thumbnail(url=user.display_avatar.url)
        embed.set_footer(text=f"Keep chatting to gain more XP!")
        
        await target_channel.send(embed=embed)
        logger.info(f"Sent level up message for {user.name} (Level {new_level}) in {guild.name}")
        
    except Exception as e:
        logger.error(f"Failed to send level up message: {e}", exc_info=True)

def setup_leveling_commands(bot):
    """Setup leveling slash commands"""
    
    # Create leveling command group
    level_group = app_commands.Group(name="level", description="Leveling system commands")
    
    @level_group.command(name="profile", description="View your or someone else's level profile")
    @app_commands.describe(user="The user whose profile to view (optional)")
    async def profile(interaction: discord.Interaction, user: discord.Member = None):
        if user is None:
            user = interaction.user
        
        # Don't show profiles for bots
        if user.bot:
            await interaction.response.send_message("❌ Bots don't have level profiles!", ephemeral=True)
            return
        
        user_data = leveling_system.get_user_data(str(user.id), str(interaction.guild.id))
        rank = leveling_system.get_user_rank(str(user.id), str(interaction.guild.id))
        
        # Calculate progress to next level
        xp_needed, next_level_total = leveling_system.get_next_level_xp(user_data['xp'], user_data['level'])
        current_level_xp = leveling_system.calculate_xp_for_level(user_data['level'])
        progress_xp = user_data['xp'] - current_level_xp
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
            value=f"**Level:** {user_data['level']}\n**Rank:** #{rank}\n**XP:** {user_data['xp']:,}",
            inline=True
        )
        
        embed.add_field(
            name="📈 Progress",
            value=f"**Next Level:** {xp_needed:,} XP needed\n**Progress:** {progress_percentage:.1f}%\n`{progress_bar}`",
            inline=True
        )
        
        embed.add_field(
            name="💬 Activity",
            value=f"**Messages:** {user_data['messages']:,}\n**Total XP Gained:** {user_data.get('total_xp_gained', user_data['xp']):,}",
            inline=True
        )
        
        embed.set_thumbnail(url=user.display_avatar.url)
        embed.set_footer(text=f"Keep chatting to gain XP! • {COOLDOWN_SECONDS}s cooldown between XP gains")
        
        await interaction.response.send_message(embed=embed)
    
    @level_group.command(name="leaderboard", description="View the server's level leaderboard")
    @app_commands.describe(page="Page number to view (default: 1)")
    async def leaderboard(interaction: discord.Interaction, page: int = 1):
        if page < 1:
            page = 1
        
        per_page = 10
        start_index = (page - 1) * per_page
        
        leaderboard_data = leveling_system.get_leaderboard(str(interaction.guild.id), limit=None)
        
        if not leaderboard_data:
            await interaction.response.send_message("❌ No leveling data found for this server!", ephemeral=True)
            return
        
        total_pages = math.ceil(len(leaderboard_data) / per_page)
        
        if page > total_pages:
            await interaction.response.send_message(f"❌ Page {page} doesn't exist! There are only {total_pages} pages.", ephemeral=True)
            return
        
        page_data = leaderboard_data[start_index:start_index + per_page]
        
        embed = discord.Embed(
            title=f"🏆 {interaction.guild.name} Leaderboard",
            description=f"Top users by level and XP • Page {page}/{total_pages}",
            color=discord.Color.gold()
        )
        
        leaderboard_text = ""
        for i, (user_id, data) in enumerate(page_data, start_index + 1):
            try:
                user = interaction.guild.get_member(int(user_id))
                if user:
                    # Medal emojis for top 3
                    if i == 1:
                        medal = "🥇"
                    elif i == 2:
                        medal = "🥈"
                    elif i == 3:
                        medal = "🥉"
                    else:
                        medal = f"**{i}.**"
                    
                    leaderboard_text += f"{medal} **{user.display_name}**\n"
                    leaderboard_text += f"   Level {data['level']} • {data['xp']:,} XP • {data['messages']:,} messages\n\n"
                else:
                    # User left the server
                    leaderboard_text += f"**{i}.** *User Left Server*\n"
                    leaderboard_text += f"   Level {data['level']} • {data['xp']:,} XP\n\n"
            except Exception as e:
                logger.error(f"Error processing leaderboard entry: {e}")
                continue
        
        embed.description = f"Top users by level and XP • Page {page}/{total_pages}\n\n{leaderboard_text}"
        
        # Find user's rank if they're not on this page
        user_rank = leveling_system.get_user_rank(str(interaction.user.id), str(interaction.guild.id))
        if user_rank and (user_rank < start_index + 1 or user_rank > start_index + per_page):
            user_data = leveling_system.get_user_data(str(interaction.user.id), str(interaction.guild.id))
            embed.set_footer(text=f"Your rank: #{user_rank} • Level {user_data['level']} • {user_data['xp']:,} XP")
        
        await interaction.response.send_message(embed=embed)
    
    @level_group.command(name="settings", description="View leveling system settings")
    async def settings(interaction: discord.Interaction):
        settings = leveling_system.data.get("settings", {})
        
        embed = discord.Embed(
            title="⚙️ Leveling System Settings",
            color=discord.Color.blurple()
        )
        
        embed.add_field(
            name="💰 XP Rewards",
            value=f"**Per Message:** {settings.get('xp_per_message', XP_PER_MESSAGE)[0]}-{settings.get('xp_per_message', XP_PER_MESSAGE)[1]} XP\n**Length Bonus:** Up to 50% for longer messages\n**Cooldown:** {settings.get('cooldown', COOLDOWN_SECONDS)} seconds",
            inline=False
        )
        
        embed.add_field(
            name="🔔 Notifications",
            value=f"**Level Up Messages:** {'✅ Enabled' if settings.get('level_up_notifications', True) else '❌ Disabled'}",
            inline=False
        )
        
        embed.add_field(
            name="📊 Level Formula",
            value="XP needed for level = 100 × level^1.5\nExample: Level 10 needs 3,162 XP",
            inline=False
        )
        
        await interaction.response.send_message(embed=embed)
    
    # Admin command to reset user's level (requires manage guild permission)
    @level_group.command(name="reset", description="Reset a user's level data (Admin only)")
    @app_commands.describe(user="The user whose level data to reset")
    @app_commands.checks.has_permissions(manage_guild=True)
    async def reset_user(interaction: discord.Interaction, user: discord.Member):
        user_id = str(user.id)
        guild_id = str(interaction.guild.id)
        
        if user_id in leveling_system.data["users"] and guild_id in leveling_system.data["users"][user_id]:
            del leveling_system.data["users"][user_id][guild_id]
            leveling_system.save_data()
            
            embed = discord.Embed(
                title="✅ User Level Reset",
                description=f"Successfully reset {user.mention}'s level data.",
                color=discord.Color.green()
            )
            await interaction.response.send_message(embed=embed)
        else:
            await interaction.response.send_message(f"❌ {user.mention} has no level data to reset.", ephemeral=True)
    
    # Add the group to the bot
    bot.tree.add_command(level_group)
    
    logger.info("✅ Leveling commands setup complete")

def setup_leveling_system(bot):
    """Setup the complete leveling system"""
    setup_leveling_commands(bot)
    logger.info("✅ Leveling system setup complete")
