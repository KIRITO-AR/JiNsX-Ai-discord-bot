# admin_commands.py
import discord
from discord import app_commands
import logging

# Initialize logger
logger = logging.getLogger(__name__)

def setup_admin_commands(bot):
    admin_group = app_commands.Group(name="admin", description="Server administration commands.")

    @admin_group.command(name="kick", description="Kicks a user from the server.")
    @app_commands.describe(member="The user to kick.", reason="The reason for kicking.")
    @app_commands.checks.has_permissions(kick_members=True)
    async def kick(interaction: discord.Interaction, member: discord.Member, reason: str = "No reason provided."):
        if member == interaction.user:
            await interaction.response.send_message("You cannot kick yourself.", ephemeral=True)
            return
        try:
            await member.kick(reason=reason)
            await interaction.response.send_message(f"Kicked {member.mention} for: {reason}")
        except discord.Forbidden:
            await interaction.response.send_message("I don't have permission to kick that user.", ephemeral=True)

    @admin_group.command(name="ban", description="Bans a user from the server.")
    @app_commands.describe(member="The user to ban.", reason="The reason for banning.")
    @app_commands.checks.has_permissions(ban_members=True)
    async def ban(interaction: discord.Interaction, member: discord.Member, reason: str = "No reason provided."):
        if member == interaction.user:
            await interaction.response.send_message("You cannot ban yourself.", ephemeral=True)
            return
        try:
            await member.ban(reason=reason)
            await interaction.response.send_message(f"Banned {member.mention} for: {reason}")
        except discord.Forbidden:
            await interaction.response.send_message("I don't have permission to ban that user.", ephemeral=True)

    @admin_group.command(name="timeout", description="Times out (mutes) a user for a specified duration.")
    @app_commands.describe(
        member="The user to timeout.",
        duration="Duration of the timeout (e.g., 60s, 5m, 1h, 1d).",
        reason="The reason for the timeout."
    )
    @app_commands.checks.has_permissions(moderate_members=True)
    async def timeout(interaction: discord.Interaction, member: discord.Member, duration: str, reason: str = "No reason provided."):
        if member == interaction.user:
            await interaction.response.send_message("You cannot timeout yourself.", ephemeral=True)
            return
        
        if member.guild_permissions.administrator:
            await interaction.response.send_message("You cannot timeout an administrator.", ephemeral=True)
            return
        
        try:
            # Parse duration string to timedelta
            import re
            from datetime import timedelta
            
            # Convert duration string to seconds
            duration_seconds = 0
            duration_lower = duration.lower()
            
            # Match patterns like "60s", "5m", "1h", "1d", etc.
            time_pattern = re.compile(r'(\d+)([smhd])')
            matches = time_pattern.findall(duration_lower)
            
            if not matches:
                await interaction.response.send_message("Invalid duration format. Use format like: 60s, 5m, 1h, 1d", ephemeral=True)
                return
            
            for value, unit in matches:
                value = int(value)
                if unit == 's':
                    duration_seconds += value
                elif unit == 'm':
                    duration_seconds += value * 60
                elif unit == 'h':
                    duration_seconds += value * 3600
                elif unit == 'd':
                    duration_seconds += value * 86400
            
            # Check if duration is within Discord's limits (28 days max)
            if duration_seconds > 2419200:  # 28 days in seconds
                await interaction.response.send_message("Timeout duration cannot exceed 28 days.", ephemeral=True)
                return
            
            if duration_seconds < 1:
                await interaction.response.send_message("Timeout duration must be at least 1 second.", ephemeral=True)
                return
            
            # Create timedelta object
            timeout_duration = timedelta(seconds=duration_seconds)
            
            # Apply timeout
            await member.timeout(timeout_duration, reason=reason)
            
            # Format duration for display
            if duration_seconds < 60:
                display_duration = f"{duration_seconds} seconds"
            elif duration_seconds < 3600:
                display_duration = f"{duration_seconds // 60} minutes"
            elif duration_seconds < 86400:
                display_duration = f"{duration_seconds // 3600} hours"
            else:
                display_duration = f"{duration_seconds // 86400} days"
            
            embed = discord.Embed(
                title="⏰ User Timed Out",
                description=f"{member.mention} has been timed out for **{display_duration}**",
                color=discord.Color.orange()
            )
            embed.add_field(name="Reason", value=reason, inline=False)
            embed.add_field(name="Duration", value=display_duration, inline=True)
            embed.add_field(name="Moderator", value=interaction.user.mention, inline=True)
            embed.set_thumbnail(url=member.display_avatar.url)
            embed.timestamp = interaction.created_at
            
            await interaction.response.send_message(embed=embed)
            
        except discord.Forbidden:
            await interaction.response.send_message("I don't have permission to timeout that user.", ephemeral=True)
        except ValueError:
            await interaction.response.send_message("Invalid duration format. Use format like: 60s, 5m, 1h, 1d", ephemeral=True)
        except Exception as e:
            await interaction.response.send_message(f"An error occurred while timing out the user: {e}", ephemeral=True)

    @admin_group.command(name="untimeout", description="Removes timeout from a user.")
    @app_commands.describe(member="The user to remove timeout from.", reason="The reason for removing the timeout.")
    @app_commands.checks.has_permissions(moderate_members=True)
    async def untimeout(interaction: discord.Interaction, member: discord.Member, reason: str = "No reason provided."):
        try:
            # Remove timeout by setting it to None
            await member.timeout(None, reason=reason)
            
            embed = discord.Embed(
                title="✅ Timeout Removed",
                description=f"{member.mention} timeout has been removed",
                color=discord.Color.green()
            )
            embed.add_field(name="Reason", value=reason, inline=False)
            embed.add_field(name="Moderator", value=interaction.user.mention, inline=True)
            embed.set_thumbnail(url=member.display_avatar.url)
            embed.timestamp = interaction.created_at
            
            await interaction.response.send_message(embed=embed)
            
        except discord.Forbidden:
            await interaction.response.send_message("I don't have permission to remove timeout from that user.", ephemeral=True)
        except Exception as e:
            await interaction.response.send_message(f"An error occurred while removing the timeout: {e}", ephemeral=True)

    @admin_group.command(name="welcome", description="Configure welcome system settings.")
    @app_commands.describe(
        action="What action to perform",
        channel="Channel for welcome messages (optional)"
    )
    @app_commands.choices(action=[
        app_commands.Choice(name="setup", value="setup"),
        app_commands.Choice(name="test", value="test"),
        app_commands.Choice(name="status", value="status"),
        app_commands.Choice(name="disable", value="disable"),
        app_commands.Choice(name="enable", value="enable")
    ])
    @app_commands.checks.has_permissions(administrator=True)
    async def welcome_config(interaction: discord.Interaction, action: str, channel: discord.TextChannel = None):
        """Configure welcome system settings"""
        try:
            # Initialize welcome settings if not exists
            if not hasattr(bot, 'welcome_settings'):
                bot.welcome_settings = {}
            
            guild_id = interaction.guild.id
            
            if action == "setup":
                if not channel:
                    await interaction.response.send_message("❌ Please specify a channel for welcome messages.", ephemeral=True)
                    return
                
                # Store the welcome channel
                bot.welcome_settings[guild_id] = {
                    'enabled': True,
                    'channel_id': channel.id,
                    'channel_name': channel.name
                }
                
                embed = discord.Embed(
                    title="✅ Welcome System Setup",
                    description=f"Welcome messages will now be sent to {channel.mention}",
                    color=discord.Color.green()
                )
                embed.add_field(name="Channel", value=channel.mention, inline=True)
                embed.add_field(name="Status", value="🟢 Enabled", inline=True)
                embed.add_field(name="Guild", value=interaction.guild.name, inline=True)
                
                await interaction.response.send_message(embed=embed)
                
            elif action == "test":
                # Test the welcome system
                if guild_id not in bot.welcome_settings or not bot.welcome_settings[guild_id]['enabled']:
                    await interaction.response.send_message("❌ Welcome system is not configured or disabled.", ephemeral=True)
                    return
                
                # Create a test welcome message
                test_embed = discord.Embed(
                    title="🧪 Welcome System Test",
                    description="This is a test welcome message to verify the system is working correctly.",
                    color=discord.Color.blue()
                )
                test_embed.add_field(name="Test User", value=interaction.user.mention, inline=True)
                test_embed.add_field(name="Channel", value=channel.mention if channel else "Default", inline=True)
                test_embed.set_footer(text="Test message • Welcome system is working!")
                
                target_channel = channel or interaction.guild.get_channel(bot.welcome_settings[guild_id]['channel_id'])
                if target_channel:
                    await target_channel.send(content=interaction.user.mention, embed=test_embed)
                    await interaction.response.send_message("✅ Test welcome message sent!", ephemeral=True)
                else:
                    await interaction.response.send_message("❌ Could not find the welcome channel.", ephemeral=True)
                    
            elif action == "status":
                # Show current status
                if guild_id in bot.welcome_settings and bot.welcome_settings[guild_id]['enabled']:
                    settings = bot.welcome_settings[guild_id]
                    channel = interaction.guild.get_channel(settings['channel_id'])
                    
                    embed = discord.Embed(
                        title="📊 Welcome System Status",
                        color=discord.Color.green()
                    )
                    embed.add_field(name="Status", value="🟢 Enabled", inline=True)
                    embed.add_field(name="Channel", value=channel.mention if channel else "Unknown", inline=True)
                    embed.add_field(name="Guild", value=interaction.guild.name, inline=True)
                else:
                    embed = discord.Embed(
                        title="📊 Welcome System Status",
                        description="Welcome system is not configured for this guild.",
                        color=discord.Color.red()
                    )
                    embed.add_field(name="Status", value="🔴 Disabled", inline=True)
                    embed.add_field(name="Note", value="Use `/admin welcome setup` to configure", inline=True)
                
                await interaction.response.send_message(embed=embed)
                
            elif action == "disable":
                if guild_id in bot.welcome_settings:
                    bot.welcome_settings[guild_id]['enabled'] = False
                    embed = discord.Embed(
                        title="🔴 Welcome System Disabled",
                        description="Welcome messages are now disabled for this guild.",
                        color=discord.Color.red()
                    )
                    await interaction.response.send_message(embed=embed)
                else:
                    await interaction.response.send_message("❌ Welcome system was not configured for this guild.", ephemeral=True)
                    
            elif action == "enable":
                if guild_id in bot.welcome_settings:
                    bot.welcome_settings[guild_id]['enabled'] = True
                    embed = discord.Embed(
                        title="🟢 Welcome System Enabled",
                        description="Welcome messages are now enabled for this guild.",
                        color=discord.Color.green()
                    )
                    await interaction.response.send_message(embed=embed)
                else:
                    await interaction.response.send_message("❌ Welcome system is not configured. Use `/admin welcome setup` first.", ephemeral=True)
                    
        except Exception as e:
            await interaction.response.send_message(f"❌ An error occurred: {str(e)}", ephemeral=True)

    # Clean up any old serveradmin commands before adding admin group
    try:
        # Remove any conflicting commands that might be cached
        if hasattr(bot.tree, '_commands'):
            commands_to_remove = []
            for cmd_name, cmd in bot.tree._commands.items():
                if 'serveradmin' in cmd_name.lower():
                    commands_to_remove.append(cmd_name)
            
            for cmd_name in commands_to_remove:
                logger.info(f"Removing old serveradmin command: {cmd_name}")
                bot.tree._commands.pop(cmd_name, None)
    except Exception as e:
        logger.warning(f"Could not clean old serveradmin commands: {e}")

    bot.tree.add_command(admin_group)