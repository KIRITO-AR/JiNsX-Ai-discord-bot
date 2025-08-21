# utility_commands.py
# This new file contains general utility commands like weather.

import discord
from discord import app_commands
import aiohttp
import time

def setup_utility_commands(bot):
    utility_group = app_commands.Group(name="util", description="General utility commands.")

    @utility_group.command(name="weather", description="Gets the weather for a specified city.")
    @app_commands.describe(city="The city to get the weather for.")
    async def weather(interaction: discord.Interaction, city: str):
        await interaction.response.defer(thinking=True)
        # Using the wttr.in service which provides a simple JSON format
        url = f"https://wttr.in/{city.replace(' ', '+')}?format=j1"
        try:
            async with aiohttp.ClientSession() as session:
                async with session.get(url) as response:
                    if response.status != 200:
                        await interaction.followup.send(f"Could not find weather data for '{city}'.")
                        return
                    data = await response.json()

            current = data['current_condition'][0]
            weather_desc = current['weatherDesc'][0]['value']
            temp_c = current['temp_C']
            feels_like_c = current['FeelsLikeC']
            humidity = current['humidity']
            wind_speed = current['windspeedKmph']
            
            embed = discord.Embed(title=f"Weather in {data['nearest_area'][0]['areaName'][0]['value']}", color=discord.Color.blue())
            embed.add_field(name="Condition", value=weather_desc, inline=False)
            embed.add_field(name="Temperature", value=f"{temp_c}°C", inline=True)
            embed.add_field(name="Feels Like", value=f"{feels_like_c}°C", inline=True)
            embed.add_field(name="Humidity", value=f"{humidity}%", inline=True)
            embed.add_field(name="Wind Speed", value=f"{wind_speed} km/h", inline=True)
            
            await interaction.followup.send(embed=embed)

        except Exception as e:
            await interaction.followup.send(f"An error occurred while fetching weather data: {e}")

    # Add the banner command directly to the bot's command tree (not in utility group)
    @bot.tree.command(name="banner", description="Displays a user's Discord banner in high resolution.")
    @app_commands.describe(member="The user whose banner you want to see (defaults to yourself).")
    async def banner(interaction: discord.Interaction, member: discord.Member = None):
        """Displays a user's Discord banner."""
        
        # If no member is specified, the target is the person who ran the command
        target = member or interaction.user
        
        await interaction.response.defer(thinking=True)
        
        try:
            # Fetch the user to get their banner
            user = await interaction.client.fetch_user(target.id)
            
            if not user.banner:
                await interaction.followup.send(f"❌ {target.display_name} doesn't have a banner set.")
                return
            
            # Create an embed to display the banner
            embed = discord.Embed(
                title=f"Banner for {target.display_name}",
                color=target.top_role.color if isinstance(target, discord.Member) else discord.Color.default(),
                url=user.banner.url
            )
            
            # Set the banner image
            embed.set_image(url=user.banner.url)
            embed.set_footer(text=f"Requested by {interaction.user.display_name}")
            
            await interaction.followup.send(embed=embed)
            
        except Exception as e:
            await interaction.followup.send(f"❌ An error occurred while fetching the banner: {e}")

    # Add the ping command directly to the bot's command tree
    @bot.tree.command(name="ping", description="Shows detailed latency information for the bot.")
    async def ping(interaction: discord.Interaction):
        """Shows detailed latency information."""
        
        # Record the start time for API latency measurement
        start_time = time.time()
        
        # Get WebSocket latency
        ws_latency = round(interaction.client.latency * 1000, 2)
        
        # Measure API latency by timing the interaction response
        await interaction.response.defer(thinking=True)
        
        # Calculate API latency (time from command to response)
        api_latency = round((time.time() - start_time) * 1000, 2)
        
        # Calculate total latency
        total_latency = ws_latency + api_latency
        
        # Determine latency status and color
        if total_latency < 100:
            status = "🟢 Excellent"
            color = discord.Color.green()
        elif total_latency < 200:
            status = "🟡 Good"
            color = discord.Color.yellow()
        elif total_latency < 500:
            status = "🟠 Average"
            color = discord.Color.orange()
        else:
            status = "🔴 High"
            color = discord.Color.red()
        
        # Create detailed embed
        embed = discord.Embed(
            title="🏓 Pong!",
            description=f"**Status:** {status}\n**Total Latency:** {total_latency}ms",
            color=color
        )
        
        # Add latency breakdown
        embed.add_field(
            name="📊 Latency Breakdown",
            value=(
                f"**WebSocket:** {ws_latency}ms\n"
                f"**API Response:** {api_latency}ms\n"
                f"**Total:** {total_latency}ms"
            ),
            inline=False
        )
        
        # Add server information
        embed.add_field(
            name="🌐 Server Info",
            value=(
                f"**Servers:** {len(interaction.client.guilds)}\n"
                f"**Users:** {sum(g.member_count or 0 for g in interaction.client.guilds):,}"
            ),
            inline=True
        )
        
        # Add uptime information if available
        if hasattr(interaction.client, 'start_time'):
            uptime = time.time() - interaction.client.start_time
            days = int(uptime // 86400)
            hours = int((uptime % 86400) // 3600)
            minutes = int((uptime % 3600) // 60)
            embed.add_field(
                name="⏰ Uptime",
                value=f"{days}d {hours}h {minutes}m",
                inline=True
            )
        
        embed.set_footer(text=f"Requested by {interaction.user.display_name}")
        embed.timestamp = interaction.created_at
        
        await interaction.followup.send(embed=embed)

    @utility_group.command(name="botinfo", description="Shows bot information and available commands.")
    async def botinfo(interaction: discord.Interaction):
        await interaction.response.defer(thinking=True, ephemeral=True)

        try:
            client = interaction.client

            # --- Stats ---
            guild_count = len(client.guilds)
            user_count = sum(g.member_count or 0 for g in client.guilds)
            latency_ms = int((getattr(client, 'latency', 0.0) or 0.0) * 1000)

            about = discord.Embed(
                title="🤖 JiNsX AI Bot — Overview",
                description=(
                    "Your all-in-one Discord assistant for music, AI image generation/edition, utilities, and more.\n"
                    "Use the slash command menu (/) to discover commands."
                ),
                color=discord.Color.blurple()
            )
            about.add_field(name="Servers", value=str(guild_count), inline=True)
            about.add_field(name="Users (approx)", value=str(user_count), inline=True)
            about.add_field(name="Latency", value=f"{latency_ms} ms", inline=True)

            # --- Commands Listing ---
            commands_embed = discord.Embed(
                title="📚 Commands",
                description="Grouped by category. Admin-only commands are listed separately.",
                color=discord.Color.green()
            )

            # Collect commands from the tree
            top_level = client.tree.get_commands()
            category_to_cmds = {}
            admin_only_list = []

            # Known admin-only commands by design
            admin_ai = {"add_faq", "server_report", "emoji_stats", "setup_verification"}

            for cmd in top_level:
                if isinstance(cmd, app_commands.Group):
                    names = []
                    for sub in cmd.commands:
                        entry = f"/{cmd.name} {sub.name}"
                        if cmd.name == "admin":
                            admin_only_list.append(entry)
                        elif cmd.name == "ai" and sub.name in admin_ai:
                            admin_only_list.append(entry)
                        else:
                            names.append(entry)
                    if names:
                        category_to_cmds[f"{cmd.name.title()} ({len(names)})"] = names
                else:
                    # Top-level command (rare in this project)
                    category_to_cmds.setdefault("Other", []).append(f"/{cmd.name}")

            # Add non-admin categories
            for category, names in category_to_cmds.items():
                # Limit long fields; Discord field value limit is 1024 characters
                joined = ", ".join(names)
                if len(joined) > 1000:
                    joined = ", ".join(names[:max(1, len(names)//2)]) + ", ..."
                commands_embed.add_field(name=category, value=joined or "-", inline=False)

            # Admin-only section
            if admin_only_list:
                joined_admin = ", ".join(admin_only_list)
                if len(joined_admin) > 1000:
                    joined_admin = ", ".join(admin_only_list[:max(1, len(admin_only_list)//2)]) + ", ..."
                commands_embed.add_field(name="🔒 Admin Only", value=joined_admin, inline=False)

            # Mention commands section
            if hasattr(client, 'mention_handler'):
                mention_help = client.mention_handler.get_help_text()
                mention_embed = discord.Embed(
                    title="🎯 Quick Mention Commands",
                    description=mention_help,
                    color=discord.Color.purple()
                )
                await interaction.followup.send(embeds=[about, commands_embed, mention_embed], ephemeral=True)
            else:
                await interaction.followup.send(embeds=[about, commands_embed], ephemeral=True)

        except Exception as e:
            await interaction.followup.send(f"❌ Failed to fetch bot info: {e}", ephemeral=True)

    @utility_group.command(name="mentions", description="Shows all available mention commands.")
    async def mention_commands(interaction: discord.Interaction):
        """Shows all available mention commands."""
        await interaction.response.defer(thinking=True, ephemeral=True)
        
        try:
            if hasattr(interaction.client, 'mention_handler'):
                help_text = interaction.client.mention_handler.get_help_text()
                embed = discord.Embed(
                    title="🎯 Mention Commands",
                    description=help_text,
                    color=discord.Color.purple()
                )
                embed.set_footer(text="Tip: Mention @JiNsX-Ai followed by a command to use these!")
                await interaction.followup.send(embed=embed, ephemeral=True)
            else:
                await interaction.followup.send("❌ Mention command system is not available.", ephemeral=True)
                
        except Exception as e:
            await interaction.followup.send(f"❌ Failed to fetch mention commands: {e}", ephemeral=True)

    bot.tree.add_command(utility_group)
