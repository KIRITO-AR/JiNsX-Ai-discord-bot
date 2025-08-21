import discord
from discord import app_commands
import json
import asyncio
import datetime
from typing import Optional, Dict, List
import logging

logger = logging.getLogger(__name__)

class AnalyticsManager:
    def __init__(self, bot):
        self.bot = bot
        self.analytics_data = {}
        self.supabase_manager = None
        
        # Check if Supabase is available
        if hasattr(bot, 'supabase_manager') and bot.supabase_manager and bot.supabase_manager.is_connected():
            self.supabase_manager = bot.supabase_manager
            logger.info("✅ Analytics will use Supabase for data storage")
        else:
            logger.info("⚠️ Supabase not available, using JSON file storage for analytics")
        
        self.load_analytics_data()
    
    def load_analytics_data(self):
        """Load analytics data from Supabase or JSON file"""
        if self.supabase_manager:
            # When using Supabase, we don't need to pre-load data
            # Analytics data is queried on-demand from the database
            self.analytics_data = {}
            # Remove JSON file if it exists when using Supabase
            try:
                import os
                if os.path.exists('analytics.json'):
                    os.remove('analytics.json')
                    logger.info("🗑️ Removed analytics.json file (using Supabase)")
            except Exception as e:
                logger.warning(f"Could not remove analytics.json: {e}")
        else:
            # Use JSON file storage
            try:
                with open('analytics.json', 'r') as f:
                    self.analytics_data = json.load(f)
            except FileNotFoundError:
                self.analytics_data = {}
                self.save_analytics_data()
    
    def save_analytics_data(self):
        """Save analytics data to Supabase or JSON file"""
        if self.supabase_manager:
            # When using Supabase, data is saved directly via record_event
            # This method is mainly for JSON fallback
            # Don't create JSON file when using Supabase
            pass
        else:
            # Use JSON file storage
            try:
                with open('analytics.json', 'w') as f:
                    json.dump(self.analytics_data, f, indent=2, default=str)
            except Exception as e:
                logger.error(f"Error saving analytics data: {e}")
    
    async def record_event(self, guild_id: int, event_type: str, user_id: int = None, channel_id: int = None):
        """Record an analytics event"""
        if self.supabase_manager:
            # Use Supabase for analytics
            await self.supabase_manager.record_analytics_event(
                str(guild_id), 
                event_type, 
                str(user_id) if user_id else None, 
                str(channel_id) if channel_id else None
            )
        else:
            # Use JSON file storage
            guild_id = str(guild_id)
            if guild_id not in self.analytics_data:
                self.analytics_data[guild_id] = {
                    'events': [],
                    'users': {},
                    'channels': {},
                    'messages': 0,
                    'commands': 0,
                    'voice_joins': 0,
                    'voice_leaves': 0,
                    'reactions': 0
                }
            
            timestamp = datetime.datetime.now().isoformat()
            event = {
                'type': event_type,
                'timestamp': timestamp,
                'user_id': user_id,
                'channel_id': channel_id
            }
            
            self.analytics_data[guild_id]['events'].append(event)
            
            # Update counters
            if event_type == 'message':
                self.analytics_data[guild_id]['messages'] += 1
            elif event_type == 'command':
                self.analytics_data[guild_id]['commands'] += 1
            elif event_type == 'voice_join':
                self.analytics_data[guild_id]['voice_joins'] += 1
            elif event_type == 'voice_leave':
                self.analytics_data[guild_id]['voice_leaves'] += 1
            elif event_type == 'reaction':
                self.analytics_data[guild_id]['reactions'] += 1
            
            # Update user stats
            if user_id:
                user_id = str(user_id)
                if user_id not in self.analytics_data[guild_id]['users']:
                    self.analytics_data[guild_id]['users'][user_id] = {
                        'messages': 0,
                        'commands': 0,
                        'reactions': 0,
                        'voice_time': 0
                    }
                
                if event_type == 'message':
                    self.analytics_data[guild_id]['users'][user_id]['messages'] += 1
                elif event_type == 'command':
                    self.analytics_data[guild_id]['users'][user_id]['commands'] += 1
                elif event_type == 'reaction':
                    self.analytics_data[guild_id]['users'][user_id]['reactions'] += 1
            
            # Update channel stats
            if channel_id:
                channel_id = str(channel_id)
                if channel_id not in self.analytics_data[guild_id]['channels']:
                    self.analytics_data[guild_id]['channels'][channel_id] = {
                        'messages': 0,
                        'commands': 0
                    }
                
                if event_type == 'message':
                    self.analytics_data[guild_id]['channels'][channel_id]['messages'] += 1
                elif event_type == 'command':
                    self.analytics_data[guild_id]['channels'][channel_id]['commands'] += 1
            
            self.save_analytics_data()
    
    async def get_timeframe_data(self, guild_id: int, timeframe: str) -> Dict:
        """Get analytics data for a specific timeframe"""
        if self.supabase_manager:
            # Use Supabase for analytics
            return await self.supabase_manager.get_analytics_data(str(guild_id), timeframe)
        else:
            # Use JSON file storage
            guild_id = str(guild_id)
            if guild_id not in self.analytics_data:
                return {}
            
            now = datetime.datetime.now()
            
            if timeframe == "1d":
                cutoff = now - datetime.timedelta(days=1)
            elif timeframe == "7d":
                cutoff = now - datetime.timedelta(days=7)
            elif timeframe == "30d":
                cutoff = now - datetime.timedelta(days=30)
            elif timeframe == "90d":
                cutoff = now - datetime.timedelta(days=90)
            else:
                cutoff = now - datetime.timedelta(days=30)  # Default to 30 days
            
            # Filter events within timeframe
            filtered_events = []
            for event in self.analytics_data[guild_id]['events']:
                try:
                    event_time = datetime.datetime.fromisoformat(event['timestamp'])
                    if event_time >= cutoff:
                        filtered_events.append(event)
                except:
                    continue
            
            # Calculate stats for timeframe
            stats = {
                'messages': 0,
                'commands': 0,
                'voice_joins': 0,
                'voice_leaves': 0,
                'reactions': 0,
                'active_users': set(),
                'active_channels': set()
            }
            
            for event in filtered_events:
                if event['type'] == 'message':
                    stats['messages'] += 1
                elif event['type'] == 'command':
                    stats['commands'] += 1
                elif event['type'] == 'voice_join':
                    stats['voice_joins'] += 1
                elif event['type'] == 'voice_leave':
                    stats['voice_leaves'] += 1
                elif event['type'] == 'reaction':
                    stats['reactions'] += 1
                
                if event.get('user_id'):
                    stats['active_users'].add(event['user_id'])
                if event.get('channel_id'):
                    stats['active_channels'].add(event['channel_id'])
            
            stats['active_users'] = len(stats['active_users'])
            stats['active_channels'] = len(stats['active_channels'])
            
            return stats

def setup_analytics_commands(bot):
    """Setup analytics commands"""
    
    # Create analytics manager instance
    analytics_manager = AnalyticsManager(bot)
    bot.analytics_manager = analytics_manager
    
    @bot.tree.command(name="analytics", description="📊 View server analytics dashboard")
    @app_commands.describe(
        timeframe="Time period for analytics (1d, 7d, 30d, 90d)"
    )
    @app_commands.choices(timeframe=[
        app_commands.Choice(name="Last 24 Hours", value="1d"),
        app_commands.Choice(name="Last 7 Days", value="7d"),
        app_commands.Choice(name="Last 30 Days", value="30d"),
        app_commands.Choice(name="Last 90 Days", value="90d")
    ])
    async def analytics(interaction: discord.Interaction, timeframe: str = "30d"):
        """Display server analytics dashboard"""
        if not interaction.guild:
            await interaction.response.send_message("This command can only be used in a server!", ephemeral=True)
            return
        
        # Check if user has permission to view analytics
        if not interaction.user.guild_permissions.manage_guild:
            await interaction.response.send_message("You need 'Manage Server' permission to view analytics!", ephemeral=True)
            return
        
        await interaction.response.defer()
        
        try:
            stats = await analytics_manager.get_timeframe_data(interaction.guild.id, timeframe)
            
            # Create analytics embed
            embed = discord.Embed(
                title=f"📊 Server Analytics Dashboard",
                description=f"Statistics for the last {timeframe}",
                color=discord.Color.blue(),
                timestamp=datetime.datetime.now()
            )
            
            # Server Overview
            embed.add_field(
                name="📈 Activity Overview",
                value=f"**Messages:** {stats.get('messages', 0):,}\n"
                      f"**Commands Used:** {stats.get('commands', 0):,}\n"
                      f"**Reactions:** {stats.get('reactions', 0):,}\n"
                      f"**Voice Joins:** {stats.get('voice_joins', 0):,}",
                inline=True
            )
            
            # User Activity
            embed.add_field(
                name="👥 User Activity",
                value=f"**Active Users:** {stats.get('active_users', 0):,}\n"
                      f"**Active Channels:** {stats.get('active_channels', 0):,}\n"
                      f"**Voice Leaves:** {stats.get('voice_leaves', 0):,}",
                inline=True
            )
            
            # Engagement Rate
            total_activity = stats.get('messages', 0) + stats.get('commands', 0) + stats.get('reactions', 0)
            if total_activity > 0:
                engagement_rate = (stats.get('active_users', 0) / max(interaction.guild.member_count, 1)) * 100
                embed.add_field(
                    name="📊 Engagement Metrics",
                    value=f"**Total Activity:** {total_activity:,}\n"
                          f"**Engagement Rate:** {engagement_rate:.1f}%\n"
                          f"**Avg Activity/User:** {total_activity / max(stats.get('active_users', 1), 1):.1f}",
                    inline=True
                )
            
            # Timeframe info
            timeframe_names = {
                "1d": "24 Hours",
                "7d": "7 Days", 
                "30d": "30 Days",
                "90d": "90 Days"
            }
            
            embed.set_footer(text=f"Data from {timeframe_names.get(timeframe, timeframe)} • Updated just now")
            
            await interaction.followup.send(embed=embed)
            
        except Exception as e:
            logger.error(f"Error generating analytics: {e}")
            await interaction.followup.send("❌ Error generating analytics dashboard.", ephemeral=True)
    
    # Event listeners for data collection
    @bot.event
    async def on_message(message):
        if message.author.bot:
            return
        
        if hasattr(bot, 'analytics_manager'):
            await bot.analytics_manager.record_event(
                message.guild.id if message.guild else 0,
                'message',
                message.author.id,
                message.channel.id
            )
    
    @bot.event
    async def on_command(ctx):
        if hasattr(bot, 'analytics_manager'):
            await bot.analytics_manager.record_event(
                ctx.guild.id if ctx.guild else 0,
                'command',
                ctx.author.id,
                ctx.channel.id
            )
    
    @bot.event
    async def on_reaction_add(reaction, user):
        if user.bot:
            return
        
        if hasattr(bot, 'analytics_manager'):
            await bot.analytics_manager.record_event(
                reaction.message.guild.id if reaction.message.guild else 0,
                'reaction',
                user.id,
                reaction.message.channel.id
            )
    
    @bot.event
    async def on_voice_state_update(member, before, after):
        if member.bot:
            return
        
        if hasattr(bot, 'analytics_manager'):
            if before.channel is None and after.channel is not None:
                # User joined voice channel
                await bot.analytics_manager.record_event(
                    after.channel.guild.id,
                    'voice_join',
                    member.id
                )
            elif before.channel is not None and after.channel is None:
                # User left voice channel
                await bot.analytics_manager.record_event(
                    before.channel.guild.id,
                    'voice_leave',
                    member.id
                )
