# verification.py - Discord Verification System
import discord
from discord.ui import Button, View
import logging
import asyncio
from datetime import datetime

# Initialize logging
logger = logging.getLogger(__name__)

# This class defines a persistent view with the verification button.
# It will keep working even after the bot restarts.
class VerificationView(View):
    def __init__(self):
        super().__init__(timeout=None) # Persistent view

    async def send_verification_notification(self, user: discord.Member, guild: discord.Guild):
        """Send notification to staff channel when someone verifies"""
        try:
            # First check if a custom notification channel is set
            notification_channel = None
            
            # Check if bot has custom notification channels stored
            if hasattr(guild.me._state.client, 'verification_channels'):
                if guild.id in guild.me._state.client.verification_channels:
                    channel_id = guild.me._state.client.verification_channels[guild.id]
                    notification_channel = guild.get_channel(channel_id)
            
            # If no custom channel, find staff/admin notification channel
            if not notification_channel:
                possible_names = ["staff", "admin", "mod-logs", "verification-logs", "logs", "bot-logs"]
                
                for name in possible_names:
                    notification_channel = discord.utils.get(guild.text_channels, name=name)
                    if notification_channel and notification_channel.permissions_for(guild.me).send_messages:
                        break
            
            if notification_channel:
                embed = discord.Embed(
                    title="✅ New Member Verified",
                    description=f"**{user.name}** ({user.mention}) has successfully verified their account.",
                    color=discord.Color.green(),
                    timestamp=datetime.utcnow()
                )
                embed.add_field(name="User ID", value=user.id, inline=True)
                embed.add_field(name="Account Created", value=user.created_at.strftime("%Y-%m-%d"), inline=True)
                embed.add_field(name="Joined Server", value=user.joined_at.strftime("%Y-%m-%d %H:%M") if user.joined_at else "Unknown", inline=True)
                embed.set_thumbnail(url=user.display_avatar.url)
                embed.set_footer(text=f"Verification completed at {datetime.utcnow().strftime('%Y-%m-%d %H:%M UTC')}")
                
                await notification_channel.send(embed=embed)
                logger.info(f"Sent verification notification for {user.name} in {guild.name} to {notification_channel.name}")
            else:
                logger.warning(f"No suitable notification channel found in guild: {guild.name}")
                
        except Exception as e:
            logger.error(f"Error sending verification notification: {e}", exc_info=True)

    @discord.ui.button(label="✅ Verify Me", style=discord.ButtonStyle.success, custom_id="verify_button")
    async def verify_button_callback(self, interaction: discord.Interaction, button: Button):
        """Handle verification button clicks"""
        try:
            # Check if verification system is disabled for this guild
            bot = interaction.client
            verification_enabled = getattr(bot, 'verification_enabled', {}).get(interaction.guild.id, True)
            
            if not verification_enabled:
                await interaction.response.send_message(
                    "❌ **Verification System Disabled**\n\n"
                    "The verification system has been disabled for this server. "
                    "Please contact a server administrator for assistance.",
                    ephemeral=True
                )
                logger.info(f"Verification attempt blocked for {interaction.user.name} in {interaction.guild.name} - system disabled")
                return
            
            # Find the roles by name
            unverified_role = discord.utils.get(interaction.guild.roles, name="Unverified")
            verified_role = discord.utils.get(interaction.guild.roles, name="Verified")

            if not unverified_role or not verified_role:
                await interaction.response.send_message(
                    "❌ Verification roles not found. Please contact a server admin to set up the verification system.",
                    ephemeral=True
                )
                logger.warning(f"Verification roles not found in guild: {interaction.guild.name}")
                return

            # Check if the user has the unverified role
            if unverified_role in interaction.user.roles:
                # Add the verified role and remove the unverified role
                await interaction.user.add_roles(verified_role)
                await interaction.user.remove_roles(unverified_role)
                
                logger.info(f"User {interaction.user.name} ({interaction.user.id}) verified successfully in {interaction.guild.name}")
                
                # Send notification to staff channel
                await self.send_verification_notification(interaction.user, interaction.guild)
                
                await interaction.response.send_message(
                    "✅ **Verification Successful!**\n\nWelcome to the server! You now have access to all channels.",
                    ephemeral=True
                )
            else:
                await interaction.response.send_message(
                    "ℹ️ You are already verified and have access to the server.",
                    ephemeral=True
                )
                
        except discord.Forbidden:
            await interaction.response.send_message(
                "❌ I don't have permission to manage roles. Please contact a server admin.",
                ephemeral=True
            )
            logger.error(f"Bot lacks permission to manage roles in guild: {interaction.guild.name}")
        except Exception as e:
            logger.error(f"Error in verification button callback: {e}", exc_info=True)
            await interaction.response.send_message(
                "❌ An error occurred during verification. Please try again or contact an admin.",
                ephemeral=True
            )

def setup_verification_system(bot):
    """Setup verification system for the bot"""
    
    # Add the persistent verification view to the bot
    try:
        bot.add_view(VerificationView())
        logger.info("✅ Verification system loaded and persistent view is ready")
    except Exception as e:
        logger.error(f"Error setting up verification view: {e}", exc_info=True)

    # Store the verification function for use in main.py
    async def verification_on_member_join(member: discord.Member):
        """Called when a new member joins - assigns unverified role and sends welcome message"""
        try:
            # Check if verification system is enabled for this guild
            verification_enabled = getattr(bot, 'verification_enabled', {}).get(member.guild.id, True)
            
            if not verification_enabled:
                logger.info(f"Verification system disabled in {member.guild.name}, skipping role assignment for {member.name}")
                return
            
            # Find the unverified role
            unverified_role = discord.utils.get(member.guild.roles, name="Unverified")
            
            # Assign the unverified role if it exists
            if unverified_role:
                await member.add_roles(unverified_role)
                logger.info(f"Assigned Unverified role to {member.name} ({member.id}) in {member.guild.name}")
            else:
                logger.warning(f"Unverified role not found in guild: {member.guild.name}")

            # Find the verification channel - prioritize configured channel
            verify_channel = None
            
            # First, check if admin has set a specific verification channel
            if hasattr(bot, 'verification_welcome_channels') and member.guild.id in bot.verification_welcome_channels:
                channel_id = bot.verification_welcome_channels[member.guild.id]
                configured_channel = member.guild.get_channel(channel_id)
                if configured_channel and configured_channel.permissions_for(member.guild.me).send_messages:
                    verify_channel = configured_channel
            
            # If no configured channel, look for dedicated verification channels
            if not verify_channel:
                verification_names = ["verify", "verification"]  # Only use dedicated verification channels
                for name in verification_names:
                    channel = discord.utils.get(member.guild.text_channels, name=name)
                    if channel and channel.permissions_for(member.guild.me).send_messages:
                        verify_channel = channel
                        break
            
            # If no dedicated verification channel found, skip verification welcome
            # This prevents spam in general channels
            if verify_channel:
                embed = discord.Embed(
                    title=f"🎉 Welcome to {member.guild.name}!",
                    description=(
                        f"Hello {member.mention}! Welcome to our community!\n\n"
                        "**To gain access to the rest of the server, please click the verification button below.**\n\n"
                        "This helps us keep our server safe and organized."
                    ),
                    color=discord.Color.blurple()
                )
                embed.set_footer(text="Click the button below to verify your account")
                
                await verify_channel.send(content=member.mention, embed=embed, view=VerificationView())
                logger.info(f"Sent verification message for {member.name} in {member.guild.name} to {verify_channel.name}")
            else:
                logger.info(f"No dedicated verification channel (#verify or #verification) found in {member.guild.name} - skipping verification welcome to prevent spam")
                
        except discord.Forbidden:
            logger.error(f"Bot lacks permission to manage roles or send messages in guild: {member.guild.name}")
        except Exception as e:
            logger.error(f"Error in on_member_join for {member.name}: {e}", exc_info=True)
    
    # Store the function on the bot object
    bot.verification_on_member_join = verification_on_member_join

    # Add verification commands
    from discord import app_commands

    # Remove any old verification commands that might conflict
    try:
        # Remove old commands if they exist
        if hasattr(bot.tree, '_commands'):
            commands_to_remove = []
            for cmd_name, cmd in bot.tree._commands.items():
                if 'verification' in cmd_name.lower() or 'serveradmin' in cmd_name.lower():
                    commands_to_remove.append(cmd_name)
            
            for cmd_name in commands_to_remove:
                logger.info(f"Removing old command: {cmd_name}")
                bot.tree._commands.pop(cmd_name, None)
    except Exception as e:
        logger.warning(f"Could not clean old commands: {e}")

    @bot.tree.command(name="verification", description="🔐 Complete verification system management")
    @app_commands.describe(
        action="What action to perform",
        channel="Channel for notifications (optional)"
    )
    @app_commands.choices(action=[
        app_commands.Choice(name="setup", value="setup"),
        app_commands.Choice(name="test", value="test"),
        app_commands.Choice(name="status", value="status"),
        app_commands.Choice(name="disable", value="disable"),
        app_commands.Choice(name="enable", value="enable"),
        app_commands.Choice(name="cleanup", value="cleanup"),
        app_commands.Choice(name="set_channel", value="set_channel")
    ])
    async def verification_command(interaction: discord.Interaction, action: str, channel: discord.TextChannel = None):
        """Verification system management command"""
        # Check if user has admin permissions
        if not interaction.user.guild_permissions.administrator:
            await interaction.response.send_message("❌ You need administrator permissions to use this command.", ephemeral=True)
            return

        try:
            if action == "setup":
                await interaction.response.defer()
                
                # Create verification roles if they don't exist
                unverified_role = discord.utils.get(interaction.guild.roles, name="Unverified")
                verified_role = discord.utils.get(interaction.guild.roles, name="Verified")
                
                roles_created = []
                
                # Create Unverified role if it doesn't exist
                if not unverified_role:
                    try:
                        unverified_role = await interaction.guild.create_role(
                            name="Unverified",
                            color=discord.Color.red(),
                            reason="Verification system setup",
                            permissions=discord.Permissions(read_messages=True, send_messages=False)
                        )
                        roles_created.append("Unverified")
                        logger.info(f"Created Unverified role in {interaction.guild.name}")
                    except discord.Forbidden:
                        await interaction.followup.send("❌ I don't have permission to create roles. Please create 'Unverified' and 'Verified' roles manually.", ephemeral=True)
                        return
                
                # Create Verified role if it doesn't exist
                if not verified_role:
                    try:
                        verified_role = await interaction.guild.create_role(
                            name="Verified",
                            color=discord.Color.green(),
                            reason="Verification system setup",
                            permissions=discord.Permissions.all()
                        )
                        roles_created.append("Verified")
                        logger.info(f"Created Verified role in {interaction.guild.name}")
                    except discord.Forbidden:
                        await interaction.followup.send("❌ I don't have permission to create roles. Please create 'Verified' role manually.", ephemeral=True)
                        return
                
                # Store the notification channel ID in bot's data (optional)
                if not hasattr(bot, 'verification_channels'):
                    bot.verification_channels = {}
                
                if channel:
                    bot.verification_channels[interaction.guild.id] = channel.id
                
                # Enable verification system
                if not hasattr(bot, 'verification_enabled'):
                    bot.verification_enabled = {}
                bot.verification_enabled[interaction.guild.id] = True
                
                embed = discord.Embed(
                    title="✅ Verification System Setup Complete",
                    description="The verification system has been configured for this server!",
                    color=discord.Color.green()
                )
                
                if roles_created:
                    embed.add_field(name="Roles Created", value=", ".join(roles_created), inline=False)
                else:
                    embed.add_field(name="Roles", value="✅ Already exist", inline=False)
                
                if channel:
                    embed.add_field(name="Notification Channel", value=channel.mention, inline=True)
                else:
                    embed.add_field(name="Notification Channel", value="Default (will find automatically)", inline=True)
                
                embed.add_field(name="Status", value="🟢 Enabled", inline=True)
                embed.add_field(name="Next Steps", value="New members will automatically get the 'Unverified' role and receive a welcome message with verification button.", inline=False)
                
                await interaction.followup.send(embed=embed)
                logger.info(f"Verification system fully setup in {interaction.guild.name}")

            elif action == "test":
                # Send a test notification
                test_user = interaction.user
                verification_view = VerificationView()
                await verification_view.send_verification_notification(test_user, interaction.guild)
                
                await interaction.response.send_message("✅ Test verification notification sent!", ephemeral=True)

            elif action == "status":
                # Show current verification system status
                unverified_role = discord.utils.get(interaction.guild.roles, name="Unverified")
                verified_role = discord.utils.get(interaction.guild.roles, name="Verified")
                
                embed = discord.Embed(
                    title="📊 Verification System Status",
                    color=discord.Color.blue()
                )
                embed.add_field(name="Unverified Role", value="✅ Found" if unverified_role else "❌ Missing", inline=True)
                embed.add_field(name="Verified Role", value="✅ Found" if verified_role else "❌ Missing", inline=True)
                
                # Check notification channel
                notification_channel = None
                if hasattr(bot, 'verification_channels') and interaction.guild.id in bot.verification_channels:
                    channel_id = bot.verification_channels[interaction.guild.id]
                    notification_channel = interaction.guild.get_channel(channel_id)
                
                # Check verification welcome channel
                verification_welcome_channel = None
                if hasattr(bot, 'verification_welcome_channels') and interaction.guild.id in bot.verification_welcome_channels:
                    channel_id = bot.verification_welcome_channels[interaction.guild.id]
                    verification_welcome_channel = interaction.guild.get_channel(channel_id)
                
                embed.add_field(name="Notification Channel", value=notification_channel.mention if notification_channel else "❌ Not set", inline=True)
                embed.add_field(name="Welcome Channel", value=verification_welcome_channel.mention if verification_welcome_channel else "Auto-detect", inline=True)
                
                # Check if verification is enabled/disabled
                verification_enabled = getattr(bot, 'verification_enabled', {}).get(interaction.guild.id, True)
                embed.add_field(name="System Status", value="✅ Enabled" if verification_enabled else "❌ Disabled", inline=True)
                
                await interaction.response.send_message(embed=embed, ephemeral=True)

            elif action == "disable":
                # Disable verification system for this guild
                if not hasattr(bot, 'verification_enabled'):
                    bot.verification_enabled = {}
                
                bot.verification_enabled[interaction.guild.id] = False
                
                embed = discord.Embed(
                    title="❌ Verification System Disabled",
                    description="The verification system has been disabled for this server.",
                    color=discord.Color.red()
                )
                embed.add_field(name="Guild", value=interaction.guild.name, inline=True)
                embed.add_field(name="Disabled By", value=interaction.user.mention, inline=True)
                embed.add_field(name="Note", value="New members will not be assigned the Unverified role automatically.", inline=False)
                embed.add_field(name="Verification Buttons", value="Existing verification buttons are now disabled and will show an error message.", inline=False)
                
                await interaction.response.send_message(embed=embed)
                logger.info(f"Verification system disabled in {interaction.guild.name} by {interaction.user.name}")

            elif action == "enable":
                # Enable verification system for this guild
                if not hasattr(bot, 'verification_enabled'):
                    bot.verification_enabled = {}
                
                bot.verification_enabled[interaction.guild.id] = True
                
                embed = discord.Embed(
                    title="✅ Verification System Enabled",
                    description="The verification system has been enabled for this server.",
                    color=discord.Color.green()
                )
                embed.add_field(name="Guild", value=interaction.guild.name, inline=True)
                embed.add_field(name="Enabled By", value=interaction.user.mention, inline=True)
                embed.add_field(name="Note", value="New members will be assigned the Unverified role automatically.", inline=False)
                
                await interaction.response.send_message(embed=embed)
                logger.info(f"Verification system enabled in {interaction.guild.name} by {interaction.user.name}")

            elif action == "cleanup":
                # Clean up verification messages (helpful when system is disabled)
                await interaction.response.defer()
                
                # Find verification channels
                verify_channels = []
                possible_names = ["verify", "verification", "welcome", "join"]
                
                for name in possible_names:
                    channel_obj = discord.utils.get(interaction.guild.text_channels, name=name)
                    if channel_obj and channel_obj.permissions_for(interaction.guild.me).read_message_history:
                        verify_channels.append(channel_obj)
                
                messages_deleted = 0
                
                for verify_channel in verify_channels:
                    try:
                        # Look for messages from the bot with verification buttons
                        async for message in verify_channel.history(limit=50):
                            if (message.author == bot.user and 
                                message.embeds and 
                                any("verify" in embed.title.lower() or "welcome" in embed.title.lower() 
                                    for embed in message.embeds if embed.title)):
                                
                                try:
                                    await message.delete()
                                    messages_deleted += 1
                                    await asyncio.sleep(0.5)  # Rate limit protection
                                except discord.NotFound:
                                    pass  # Message already deleted
                                except discord.Forbidden:
                                    logger.warning(f"Cannot delete message in {verify_channel.name} - missing permissions")
                                    
                    except discord.Forbidden:
                        logger.warning(f"Cannot read message history in {verify_channel.name}")
                
                embed = discord.Embed(
                    title="🧹 Verification Messages Cleanup",
                    description=f"Cleaned up {messages_deleted} verification messages from {len(verify_channels)} channels.",
                    color=discord.Color.blue()
                )
                embed.add_field(name="Channels Checked", value=", ".join([ch.mention for ch in verify_channels]) if verify_channels else "None found", inline=False)
                embed.add_field(name="Messages Deleted", value=str(messages_deleted), inline=True)
                
                await interaction.followup.send(embed=embed)
                logger.info(f"Verification cleanup completed in {interaction.guild.name}: {messages_deleted} messages deleted")

            elif action == "set_channel":
                # Set specific channel for verification welcome messages
                if not channel:
                    await interaction.response.send_message("❌ Please specify a channel for verification welcome messages.", ephemeral=True)
                    return
                
                # Store the verification welcome channel
                if not hasattr(bot, 'verification_welcome_channels'):
                    bot.verification_welcome_channels = {}
                
                bot.verification_welcome_channels[interaction.guild.id] = channel.id
                
                embed = discord.Embed(
                    title="✅ Verification Channel Set",
                    description=f"Verification welcome messages will now be sent to {channel.mention}",
                    color=discord.Color.green()
                )
                embed.add_field(name="Channel", value=channel.mention, inline=True)
                embed.add_field(name="Purpose", value="New member verification messages", inline=True)
                embed.add_field(name="Note", value="Only this channel will receive verification welcome messages", inline=False)
                
                await interaction.response.send_message(embed=embed)
                logger.info(f"Verification welcome channel set to {channel.name} in {interaction.guild.name}")

        except Exception as e:
            logger.error(f"Error in verification command: {e}", exc_info=True)
            await interaction.response.send_message(f"❌ An error occurred: {str(e)}", ephemeral=True)

    logger.info("✅ Verification system setup complete")
