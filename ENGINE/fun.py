import discord
from discord import app_commands
import aiohttp
import json
import asyncio
from typing import List

# Global variable to store active polls
active_polls = {}

def setup_fun_commands(bot):
    # Load GIPHY API key from config
    try:
        with open('config.json', 'r') as f:
            config = json.load(f)
        GIPHY_API_KEY = config.get('giphy_api_key')
    except (FileNotFoundError, KeyError):
        GIPHY_API_KEY = None
        print("Warning: GIPHY API key not found in config.json")

    @bot.tree.command(name="meme", description="Generates a random meme.")
    async def meme(interaction: discord.Interaction):
        try:
            await interaction.response.defer(thinking=True)
        except discord.errors.NotFound:
            # Interaction has already expired
            return
        try:
            async with aiohttp.ClientSession() as session:
                async with session.get('https://meme-api.com/gimme') as resp:
                    if resp.status == 200:
                        data = await resp.json()
                        embed = discord.Embed(title=data['title'], url=data['postLink'], color=discord.Color.orange())
                        embed.set_image(url=data['url'])
                        embed.set_footer(text=f"From r/{data['subreddit']} | Upvotes: {data['ups']}")
                        await interaction.followup.send(embed=embed)
                    else:
                        await interaction.followup.send("Could not fetch a meme, please try again.")
        except Exception as e:
            await interaction.followup.send(f"An error occurred: {e}")

    @bot.tree.command(name="gif", description="Search for a GIF using Giphy.")
    @app_commands.describe(query="What kind of GIF are you looking for?")
    async def gif(interaction: discord.Interaction, query: str):
        if not GIPHY_API_KEY:
            await interaction.response.send_message("❌ GIPHY API key not configured. Please contact the bot administrator.")
            return
            
        try:
            await interaction.response.defer(thinking=True)
        except discord.errors.NotFound:
            return
            
        try:
            async with aiohttp.ClientSession() as session:
                async with session.get(
                    "https://api.giphy.com/v1/gifs/search",
                    params={"api_key": GIPHY_API_KEY, "q": query, "limit": 1}
                ) as response:
                    if response.status == 200:
                        data = await response.json()
                        if data["data"]:
                            gif_url = data["data"][0]["images"]["original"]["url"]
                            embed = discord.Embed(
                                title=f"🎬 GIF Search: {query}",
                                color=discord.Color.green()
                            )
                            embed.set_image(url=gif_url)
                            embed.set_footer(text="Powered by GIPHY")
                            await interaction.followup.send(embed=embed)
                        else:
                            await interaction.followup.send(f"❌ No GIFs found for '{query}'. Try a different search term.")
                    else:
                        await interaction.followup.send("❌ Error fetching GIF from GIPHY. Please try again later.")
        except Exception as e:
            await interaction.followup.send(f"❌ An error occurred while searching for GIFs: {str(e)}")

    @bot.tree.command(name="poll", description="Create a poll with multiple options.")
    @app_commands.describe(
        question="What question do you want to ask?",
        option1="First option",
        option2="Second option",
        option3="Third option (optional)",
        option4="Fourth option (optional)",
        option5="Fifth option (optional)",
        duration="How long should the poll run? (in minutes, default: 60)"
    )
    async def poll(
        interaction: discord.Interaction,
        question: str,
        option1: str,
        option2: str,
        option3: str = None,
        option4: str = None,
        option5: str = None,
        duration: int = 60
    ):
        # Validate inputs
        if len(question) > 256:
            await interaction.response.send_message("❌ Question is too long! Please keep it under 256 characters.")
            return
            
        if duration < 1 or duration > 10080:  # Max 1 week
            await interaction.response.send_message("❌ Duration must be between 1 minute and 1 week (10080 minutes).")
            return

        # Collect options
        options = [option1, option2]
        if option3:
            options.append(option3)
        if option4:
            options.append(option4)
        if option5:
            options.append(option5)

        # Validate option lengths
        for i, option in enumerate(options, 1):
            if len(option) > 100:
                await interaction.response.send_message(f"❌ Option {i} is too long! Please keep options under 100 characters.")
                return

        # Create poll embed
        embed = discord.Embed(
            title="📊 " + question,
            description="React to vote!",
            color=discord.Color.blue(),
            timestamp=interaction.created_at
        )
        
        # Add options with emoji
        emojis = ["1️⃣", "2️⃣", "3️⃣", "4️⃣", "5️⃣"]
        option_text = ""
        for i, option in enumerate(options):
            option_text += f"{emojis[i]} {option}\n"
        
        embed.add_field(name="Options:", value=option_text, inline=False)
        embed.add_field(name="Duration:", value=f"{duration} minutes", inline=True)
        embed.add_field(name="Created by:", value=interaction.user.mention, inline=True)
        embed.set_footer(text="Poll ends at")

        # Send the poll
        try:
            await interaction.response.send_message(embed=embed)
            # Get the message that was sent
            poll_message = await interaction.original_response()
        except Exception as e:
            print(f"Error sending poll message: {e}")
            # Fallback to followup
            await interaction.followup.send(embed=embed)
            return

        # Add reaction options
        for i in range(len(options)):
            try:
                await poll_message.add_reaction(emojis[i])
                print(f"Added reaction {emojis[i]} to poll message {poll_message.id}")
            except Exception as e:
                print(f"Error adding reaction {emojis[i]}: {e}")

        # Store poll data
        poll_id = f"{interaction.guild_id}_{poll_message.id}"
        active_polls[poll_id] = {
            "message_id": poll_message.id,
            "channel_id": interaction.channel_id,
            "guild_id": interaction.guild_id,
            "question": question,
            "options": options,
            "votes": {emoji: [] for emoji in emojis[:len(options)]},
            "end_time": interaction.created_at.timestamp() + (duration * 60),
            "created_by": interaction.user.id
        }
        print(f"Created poll with ID: {poll_id}")
        print(f"Message ID: {poll_message.id}")
        print(f"Guild ID: {interaction.guild_id}")
        print(f"Active polls now: {list(active_polls.keys())}")

        # Schedule poll end
        asyncio.create_task(end_poll_after_duration(bot, poll_id, duration * 60))

    async def end_poll_after_duration(bot, poll_id: str, duration_seconds: int):
        """End the poll after the specified duration"""
        await asyncio.sleep(duration_seconds)
        
        if poll_id not in active_polls:
            return
            
        poll_data = active_polls[poll_id]
        
        try:
            # Get the channel and message
            guild = bot.get_guild(poll_data["guild_id"])
            if not guild:
                return
                
            channel = guild.get_channel(poll_data["channel_id"])
            if not channel:
                return
                
            message = await channel.fetch_message(poll_data["message_id"])
            
            # Calculate results
            total_votes = sum(len(votes) for votes in poll_data["votes"].values())
            
            # Create results embed
            embed = discord.Embed(
                title="📊 Poll Results: " + poll_data["question"],
                color=discord.Color.gold(),
                timestamp=message.created_at
            )
            
            if total_votes == 0:
                embed.description = "No votes were cast in this poll."
            else:
                results_text = ""
                emojis = ["1️⃣", "2️⃣", "3️⃣", "4️⃣", "5️⃣"]
                
                for i, option in enumerate(poll_data["options"]):
                    votes = len(poll_data["votes"][emojis[i]])
                    percentage = (votes / total_votes) * 100 if total_votes > 0 else 0
                    bar_length = int(percentage / 5)  # 5% per block
                    bar = "█" * bar_length + "░" * (20 - bar_length)
                    results_text += f"{emojis[i]} **{option}**\n"
                    results_text += f"`{bar}` {votes} votes ({percentage:.1f}%)\n\n"
                
                embed.description = results_text
                embed.add_field(name="Total Votes:", value=str(total_votes), inline=True)
            
            embed.set_footer(text="Poll ended")
            
            # Update the original message
            await message.edit(embed=embed)
            
            # Remove reactions
            for emoji in poll_data["votes"].keys():
                try:
                    await message.clear_reaction(emoji)
                except:
                    pass
                    
        except Exception as e:
            print(f"Error ending poll {poll_id}: {e}")
        finally:
            # Clean up poll data
            if poll_id in active_polls:
                del active_polls[poll_id]

    # Register event handlers
    @bot.event
    async def on_reaction_add(reaction, user):
        """Handle poll voting"""
        if user.bot:
            return
            
        poll_id = f"{reaction.message.guild.id}_{reaction.message.id}"
        print(f"Reaction added: {reaction.emoji} by {user.name} on message {reaction.message.id}")
        print(f"Poll ID: {poll_id}")
        print(f"Active polls: {list(active_polls.keys())}")
        
        if poll_id in active_polls:
            poll_data = active_polls[poll_id]
            print(f"Found poll data: {poll_data['question']}")
            
            # Check if user already voted for this option
            emoji = str(reaction.emoji)
            if emoji in poll_data["votes"]:
                # Remove user from all other options first
                for other_emoji in poll_data["votes"]:
                    if user.id in poll_data["votes"][other_emoji]:
                        poll_data["votes"][other_emoji].remove(user.id)
                        print(f"Removed {user.name} from {other_emoji}")
                
                # Add user to this option
                if user.id not in poll_data["votes"][emoji]:
                    poll_data["votes"][emoji].append(user.id)
                    print(f"Added {user.name} to {emoji}")
            else:
                print(f"Emoji {emoji} not found in poll votes")
        else:
            print(f"Poll ID {poll_id} not found in active polls")

    @bot.event
    async def on_reaction_remove(reaction, user):
        """Handle poll vote removal"""
        if user.bot:
            return
            
        poll_id = f"{reaction.message.guild.id}_{reaction.message.id}"
        
        if poll_id in active_polls:
            poll_data = active_polls[poll_id]
            emoji = str(reaction.emoji)
            
            if emoji in poll_data["votes"] and user.id in poll_data["votes"][emoji]:
                poll_data["votes"][emoji].remove(user.id)
