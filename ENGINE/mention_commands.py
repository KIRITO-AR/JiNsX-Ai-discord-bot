# mention_commands.py
# This module handles mention-based slash command execution for JiNsX AI bot

import discord
import logging
import re
import time
from typing import Optional, Dict, Any

logger = logging.getLogger(__name__)

class MentionCommandHandler:
    def __init__(self, bot):
        self.bot = bot
        self.command_aliases = {
            # Music commands
            'play': 'music play',
            'pause': 'music pause', 
            'resume': 'music resume',
            'skip': 'music skip',
            'next': 'music next',
            'stop': 'music stop',
            'leave': 'music leave',
            'queue': 'music queue',
            'nowplaying': 'music nowplaying',
            'np': 'music nowplaying',
            
            # AI commands
            'ask': 'ai ask',
            'summarize': 'ai summarize',
            'translate': 'ai translate',
            'say': 'ai say',
            'image': 'ai image_generator',
            'generate': 'ai image_generator',
            'edit': 'ai edit_image',
            'meme': 'ai create_meme',
            'logo': 'ai design_logo',
            
            # Fun commands
            'joke': 'fun joke',
            'quote': 'fun quote',
            'fact': 'fun fact',
            'roll': 'fun roll',
            'flip': 'fun flip',
            '8ball': 'fun eightball',
            
            # Utility commands
            'ping': 'utility ping',
            'serverinfo': 'utility serverinfo',
            'userinfo': 'utility userinfo',
            'avatar': 'utility avatar',
            
            # Video commands
            'video': 'memevideo',
            'memevideo': 'memevideo',
            
            # Games
            'tictactoe': 'games tictactoe',
            'hangman': 'games hangman',
            'rps': 'games rockpaperscissors',
            
            # Help
            'help': 'utility help',
            'commands': 'utility help'
        }
        
        # Commands that require specific parameters
        self.parameter_commands = {
            'play': 'Requires a song URL or search term',
            'ask': 'Requires a question',
            'summarize': 'Requires text to summarize',
            'translate': 'Requires text and target language',
            'say': 'Requires text to say',
            'image': 'Requires a description',
            'generate': 'Requires a description',
            'edit': 'Requires an image attachment and instructions',
            'meme': 'Requires text for the meme',
            'logo': 'Requires company name and description',
            'roll': 'Requires number of dice (e.g., 2d6)',
            'video': 'Optional: channel, message count, duration',
            'memevideo': 'Optional: channel, message count, duration'
        }

    def parse_mention_command(self, content: str, bot_user_id: int) -> Optional[Dict[str, Any]]:
        """
        Parse a mention command from message content.
        
        Args:
            content: The message content
            bot_user_id: The bot's user ID
            
        Returns:
            Dict with command info or None if not a valid mention command
        """
        # Remove bot mention from content
        mention_pattern = rf'<@!?{bot_user_id}>'
        clean_content = re.sub(mention_pattern, '', content).strip()
        
        if not clean_content:
            return None
            
        # Split into command and arguments
        parts = clean_content.split(maxsplit=1)
        command = parts[0].lower()
        args = parts[1] if len(parts) > 1 else ""
        
        # Check if it's a direct slash command
        if command.startswith('/'):
            # Remove the slash and return as-is
            return {
                'type': 'slash',
                'command': command[1:],  # Remove the slash
                'args': args,
                'original': clean_content
            }
        
        # Check for multi-word video commands first
        if clean_content.lower().startswith('create meme video'):
            return {
                'type': 'alias',
                'command': 'memevideo',
                'args': clean_content[18:].strip(),  # Remove "create meme video" from args
                'original': clean_content,
                'alias': 'create meme video'
            }
        elif clean_content.lower().startswith('meme video'):
            return {
                'type': 'alias',
                'command': 'memevideo',
                'args': clean_content[11:].strip(),  # Remove "meme video" from args
                'original': clean_content,
                'alias': 'meme video'
            }
        
        # Check aliases
        if command in self.command_aliases:
            full_command = self.command_aliases[command]
            return {
                'type': 'alias',
                'command': full_command,
                'args': args,
                'original': clean_content,
                'alias': command
            }
        
        # Check if it's a direct command name (without slash)
        if command in self.parameter_commands:
            return {
                'type': 'direct',
                'command': command,
                'args': args,
                'original': clean_content
            }
        
        return None

    async def execute_mention_command(self, message: discord.Message, command_info: Dict[str, Any]) -> bool:
        """
        Execute a command parsed from a mention.
        
        Args:
            message: The Discord message
            command_info: Parsed command information
            
        Returns:
            True if command was executed, False otherwise
        """
        try:
            command_type = command_info['type']
            command = command_info['command']
            args = command_info['args']
            
            logger.info(f"Executing mention command: {command_type} - {command} with args: '{args}'")
            
            if command_type == 'slash':
                # For slash commands, we need to simulate the interaction
                await self._execute_slash_command(message, command, args)
            elif command_type in ['alias', 'direct']:
                # For aliases and direct commands, we need to map to actual functionality
                await self._execute_mapped_command(message, command, args)
            else:
                logger.warning(f"Unknown command type: {command_type}")
                return False
                
            return True
            
        except Exception as e:
            logger.error(f"Error executing mention command: {e}", exc_info=True)
            await message.reply(f"❌ Error executing command: {str(e)}")
            return False

    async def _execute_slash_command(self, message: discord.Message, command: str, args: str):
        """Execute a slash command by simulating an interaction."""
        try:
            # Find the command in the bot's command tree
            cmd = self.bot.tree.get_command(command)
            if not cmd:
                await message.reply(f"❌ Command `/{command}` not found.")
                return
            
            # For now, we'll send a helpful message about using slash commands
            await message.reply(
                f"💡 **Tip:** Use `/` to access slash commands directly!\n"
                f"Try typing `/{command}` in the chat to use this command properly.\n\n"
                f"**Command:** `/{command}`\n"
                f"**Arguments:** `{args}`\n\n"
                f"*Note: Mention commands are for quick access. For full functionality, use slash commands.*"
            )
            
        except Exception as e:
            logger.error(f"Error in slash command execution: {e}")
            await message.reply(f"❌ Error: {str(e)}")

    async def _execute_mapped_command(self, message: discord.Message, command: str, args: str):
        """Execute a mapped command by calling the appropriate function."""
        try:
            # Split command into group and subcommand
            parts = command.split()
            
            # Handle standalone commands (like memevideo)
            if len(parts) == 1:
                if command == 'memevideo':
                    await self._handle_video_command(message, args)
                    return
                else:
                    await message.reply(f"❌ Invalid command format: {command}")
                    return
            
            # Handle group commands (like music play, ai ask, etc.)
            if len(parts) < 2:
                await message.reply(f"❌ Invalid command format: {command}")
                return
                
            group = parts[0]
            subcommand = parts[1]
            
            # Handle different command groups
            if group == 'music':
                await self._handle_music_command(message, subcommand, args)
            elif group == 'ai':
                await self._handle_ai_command(message, subcommand, args)
            elif group == 'fun':
                await self._handle_fun_command(message, subcommand, args)
            elif group == 'utility':
                await self._handle_utility_command(message, subcommand, args)
            elif group == 'games':
                await self._handle_games_command(message, subcommand, args)
            else:
                await message.reply(f"❌ Command group `{group}` not supported via mentions.")
                
        except Exception as e:
            logger.error(f"Error in mapped command execution: {e}")
            await message.reply(f"❌ Error: {str(e)}")

    async def _handle_music_command(self, message: discord.Message, subcommand: str, args: str):
        """Handle music commands."""
        if not message.guild:
            await message.reply("❌ Music commands only work in servers.")
            return
            
        # Check if user is in a voice channel for commands that require it
        if subcommand in ['play', 'pause', 'resume', 'skip', 'next', 'stop', 'leave']:
            voice_state = message.author.voice
            if not voice_state:
                await message.reply("❌ You need to be in a voice channel to use music commands.")
                return
        
        try:
            # Import music functions
            from music import YTDLSource
            
            # Helper functions to access bot's music state
            def get_queue(guild_id):
                if not hasattr(self.bot, 'song_queues'):
                    self.bot.song_queues = {}
                if guild_id not in self.bot.song_queues:
                    self.bot.song_queues[guild_id] = []
                return self.bot.song_queues[guild_id]
            
            def get_state(guild_id: int) -> Dict[str, Any]:
                if not hasattr(self.bot, 'music_state'):
                    self.bot.music_state = {}
                state = self.bot.music_state.get(guild_id)
                if state is None:
                    state = {
                        "controller_message": None,
                        "view": None,
                        "text_channel": None,
                        "start_time": None,
                        "duration": None,
                        "title": None,
                        "url": None,
                        "volume": 0.5,
                        "history_urls": [],
                        "override_player": None,
                        "update_task": None,
                        "paused": False,
                    }
                    self.bot.music_state[guild_id] = state
                return state
            
            def _play_next_song_in_queue(guild_id: int, text_channel, error=None):
                """Simplified version for mention commands"""
                queue = get_queue(guild_id)
                if queue:
                    next_song = queue.pop(0)
                    voice_client = text_channel.guild.voice_client
                    if voice_client and not voice_client.is_playing():
                        voice_client.play(next_song, after=lambda e: _play_next_song_in_queue(guild_id, text_channel, e))
                        # Update state
                        state = get_state(guild_id)
                        state["title"] = getattr(next_song, 'title', None)
                        state["url"] = getattr(next_song, 'url', None)
                        state["duration"] = getattr(next_song, 'duration', None)
                        state["start_time"] = time.time()
                        state["text_channel"] = text_channel
                        state["paused"] = False
            
            guild_id = message.guild.id
            text_channel = message.channel
            
            if subcommand == 'play':
                if not args:
                    await message.reply("❌ Please provide a song URL or search term.\nExample: `@JiNsX Ai play despacito`")
                    return
                
                # Send initial response
                await message.reply("🎵 **Searching for music...**\nPlease wait while I find and queue your song.")
                
                voice_channel = message.author.voice.channel
                
                try:
                    # Connect to voice channel
                    if message.guild.voice_client is None:
                        voice_client = await voice_channel.connect()
                    elif message.guild.voice_client.channel != voice_channel:
                        await message.guild.voice_client.move_to(voice_channel)
                        voice_client = message.guild.voice_client
                    else:
                        voice_client = message.guild.voice_client
                    
                    # Create player from search term
                    player = await YTDLSource.from_url(args, loop=self.bot.loop, stream=True)
                    queue = get_queue(guild_id)
                    
                    if voice_client.is_playing() or voice_client.is_paused():
                        queue.append(player)
                        embed = discord.Embed(
                            title="📝 Added to Queue",
                            description=f"**{player.title}**\nPosition: {len(queue)}",
                            color=0x0099ff
                        )
                        if player.url:
                            embed.add_field(name="Link", value=f"[Click Here]({player.url})", inline=True)
                        await message.reply(embed=embed)
                    else:
                        # Play immediately
                        import time
                        
                        def _after_first_song_playing(e):
                            self.bot.loop.call_soon_threadsafe(
                                lambda: _play_next_song_in_queue(guild_id, text_channel, e)
                            )

                        voice_client.play(player, after=_after_first_song_playing)
                        
                        # Initialize state
                        state = get_state(guild_id)
                        state["title"] = getattr(player, 'title', None)
                        state["url"] = getattr(player, 'url', None)
                        state["duration"] = getattr(player, 'duration', None)
                        state["start_time"] = time.time()
                        state["text_channel"] = text_channel
                        state["paused"] = False
                        
                        # Apply volume if available
                        try:
                            if voice_client.source and hasattr(voice_client.source, 'volume') and state.get("volume") is not None:
                                voice_client.source.volume = state["volume"]
                        except Exception:
                            pass
                        
                        # Create success embed
                        embed = discord.Embed(
                            title="🎵 Now Playing",
                            description=f"**{player.title}**",
                            color=0x0099ff
                        )
                        if player.url:
                            embed.add_field(name="Link", value=f"[Click Here]({player.url})", inline=True)
                        if player.duration:
                            embed.add_field(name="Duration", value=f"{player.duration//60}:{player.duration%60:02d}", inline=True)
                        
                        await message.reply(embed=embed)
                        
                except Exception as e:
                    import logging
                    logging.error(f"Error playing music via mention: {e}")
                    await message.reply(f"❌ An error occurred while trying to play: {str(e)}")
                    
            elif subcommand == 'pause':
                vc = message.guild.voice_client
                if vc and vc.is_playing():
                    vc.pause()
                    embed = discord.Embed(
                        title="⏸️ Paused",
                        description="Music has been paused.",
                        color=0x0099ff
                    )
                    await message.reply(embed=embed)
                else:
                    await message.reply("❌ Nothing is playing to pause.")
                    
            elif subcommand == 'resume':
                vc = message.guild.voice_client
                if vc and vc.is_paused():
                    vc.resume()
                    embed = discord.Embed(
                        title="▶️ Resumed",
                        description="Music has been resumed.",
                        color=0x0099ff
                    )
                    await message.reply(embed=embed)
                else:
                    await message.reply("❌ Nothing is paused to resume.")
                    
            elif subcommand in ['skip', 'next']:
                vc = message.guild.voice_client
                if vc and (vc.is_playing() or vc.is_paused()):
                    vc.stop()
                    embed = discord.Embed(
                        title="⏭️ Skipped",
                        description="Skipped to the next song.",
                        color=0x0099ff
                    )
                    await message.reply(embed=embed)
                else:
                    await message.reply("❌ Nothing is playing to skip.")
                    
            elif subcommand == 'stop':
                vc = message.guild.voice_client
                if vc and (vc.is_playing() or vc.is_paused()):
                    vc.stop()
                    queue = get_queue(guild_id)
                    queue.clear()
                    embed = discord.Embed(
                        title="⏹️ Stopped",
                        description="Music has been stopped and queue cleared.",
                        color=0x0099ff
                    )
                    await message.reply(embed=embed)
                else:
                    await message.reply("❌ Nothing is playing to stop.")
                    
            elif subcommand == 'leave':
                vc = message.guild.voice_client
                if vc and vc.is_connected():
                    await vc.disconnect()
                    queue = get_queue(guild_id)
                    queue.clear()
                    embed = discord.Embed(
                        title="👋 Left Voice Channel",
                        description="I've left the voice channel and cleared the queue.",
                        color=0x0099ff
                    )
                    await message.reply(embed=embed)
                else:
                    await message.reply("❌ I'm not connected to a voice channel.")
                    
            elif subcommand == 'queue':
                queue = get_queue(guild_id)
                if queue:
                    embed = discord.Embed(
                        title="📋 Music Queue",
                        description="",
                        color=0x0099ff
                    )
                    for i, player in enumerate(queue[:10], 1):  # Show first 10 songs
                        embed.add_field(
                            name=f"{i}. {player.title}",
                            value=f"Duration: {player.duration//60}:{player.duration%60:02d}" if player.duration else "Unknown duration",
                            inline=False
                        )
                    if len(queue) > 10:
                        embed.set_footer(text=f"And {len(queue) - 10} more songs...")
                    await message.reply(embed=embed)
                else:
                    await message.reply("📋 The queue is empty.")
                    
            elif subcommand in ['nowplaying', 'np']:
                vc = message.guild.voice_client
                if vc and vc.is_playing():
                    state = get_state(guild_id)
                    embed = discord.Embed(
                        title="🎵 Now Playing",
                        description=f"**{state.get('title', 'Unknown')}**",
                        color=0x0099ff
                    )
                    if state.get('url'):
                        embed.add_field(name="Link", value=f"[Click Here]({state['url']})", inline=True)
                    if state.get('duration'):
                        embed.add_field(name="Duration", value=f"{state['duration']//60}:{state['duration']%60:02d}", inline=True)
                    await message.reply(embed=embed)
                else:
                    await message.reply("❌ Nothing is currently playing.")
                    
            else:
                await message.reply(
                    f"🎵 **Music Command:** `{subcommand}`\n"
                    f"**Arguments:** `{args}`\n\n"
                    f"💡 **Tip:** Use `/music {subcommand}` for full music controls!"
                )
                
        except Exception as e:
            import logging
            logging.error(f"Error in music command via mention: {e}")
            await message.reply(f"❌ An error occurred: {str(e)}")

    async def _handle_ai_command(self, message: discord.Message, subcommand: str, args: str):
        """Handle AI commands."""
        if subcommand in ['ask', 'summarize', 'translate', 'say', 'image_generator', 'create_meme', 'design_logo'] and not args:
            required = self.parameter_commands.get(subcommand, "arguments")
            await message.reply(f"❌ {required}.\nExample: `@JiNsX-Ai {subcommand} your text here`")
            return
        
        # Try to execute the actual AI command by finding the corresponding slash command
        try:
            # Find the AI command group
            ai_group = self.bot.tree.get_command('ai')
            if ai_group and hasattr(ai_group, 'commands'):
                # Find the specific subcommand
                target_command = None
                for cmd in ai_group.commands:
                    if cmd.name == subcommand:
                        target_command = cmd
                        break
                
                if target_command:
                    # Special handling for image_generator
                    if subcommand == 'image_generator':
                        await message.reply(
                            f"🎨 **Image Generation Request:**\n"
                            f"**Prompt:** `{args}`\n\n"
                            f"✅ **Command recognized!** To generate this image, use:\n"
                            f"`/ai image_generator prompt:{args}`\n\n"
                            f"💡 **Note:** Image generation requires the full slash command for security and processing."
                        )
                    else:
                        # For other AI commands, provide guidance but indicate we can execute it
                        await message.reply(
                            f"🤖 **AI Command:** `{subcommand}`\n"
                            f"**Arguments:** `{args}`\n\n"
                            f"✅ **Command recognized!** Use `/ai {subcommand}` for full execution.\n"
                            f"💡 **Note:** Mention commands provide quick access. For full AI features, use slash commands."
                        )
                    return
        except Exception as e:
            logger.error(f"Error finding AI command: {e}")
            
        # Fallback to guidance message
        await message.reply(
            f"🤖 **AI Command:** `{subcommand}`\n"
            f"**Arguments:** `{args}`\n\n"
            f"💡 **Tip:** Use `/ai {subcommand}` for full AI features!"
        )

    async def _handle_fun_command(self, message: discord.Message, subcommand: str, args: str):
        """Handle fun commands."""
        import random
        
        if subcommand == 'joke':
            jokes = [
                "Why don't scientists trust atoms? Because they make up everything!",
                "Why did the scarecrow win an award? Because he was outstanding in his field!",
                "Why don't eggs tell jokes? They'd crack each other up!",
                "What do you call a fake noodle? An impasta!",
                "Why did the math book look so sad? Because it had too many problems!"
            ]
            await message.reply(f"😄 **Joke:** {random.choice(jokes)}")
            
        elif subcommand == 'flip':
            result = "🪙 **Heads!**" if random.choice([True, False]) else "🪙 **Tails!**"
            await message.reply(result)
            
        elif subcommand == 'roll':
            if not args:
                await message.reply("❌ Please specify dice (e.g., `2d6`).\nExample: `@JiNsX-Ai roll 2d6`")
                return
            
            # Simple dice rolling (basic implementation)
            try:
                if 'd' in args.lower():
                    num, sides = args.lower().split('d')
                    num = int(num) if num else 1
                    sides = int(sides)
                    if num > 10 or sides > 100:
                        await message.reply("❌ Too many dice or sides! Max: 10d100")
                        return
                    rolls = [random.randint(1, sides) for _ in range(num)]
                    total = sum(rolls)
                    await message.reply(f"🎲 **Rolled {num}d{sides}:** {rolls} = **{total}**")
                else:
                    await message.reply("❌ Please use format like `2d6`")
            except:
                await message.reply("❌ Invalid dice format. Use like `2d6`")
                
        else:
            await message.reply(
                f"🎮 **Fun Command:** `{subcommand}`\n"
                f"**Arguments:** `{args}`\n\n"
                f"💡 **Tip:** Use `/fun {subcommand}` for more fun features!"
            )

    async def _handle_utility_command(self, message: discord.Message, subcommand: str, args: str):
        """Handle utility commands."""
        if subcommand == 'ping':
            # Calculate latency
            latency = round(self.bot.latency * 1000, 2)
            embed = discord.Embed(
                title="🏓 Pong!",
                description=f"**Latency:** {latency}ms",
                color=discord.Color.green()
            )
            await message.reply(embed=embed)
        elif subcommand == 'help':
            # Show mention commands help
            help_text = self.get_help_text()
            embed = discord.Embed(
                title="🎯 Mention Commands Help",
                description=help_text,
                color=discord.Color.purple()
            )
            await message.reply(embed=embed)
        else:
            await message.reply(
                f"🔧 **Utility Command:** `{subcommand}`\n"
                f"**Arguments:** `{args}`\n\n"
                f"💡 **Tip:** Use `/utility {subcommand}` for full utility features!"
            )

    async def _handle_games_command(self, message: discord.Message, subcommand: str, args: str):
        """Handle games commands."""
        await message.reply(
            f"🎲 **Game Command:** `{subcommand}`\n"
            f"**Arguments:** `{args}`\n\n"
            f"💡 **Tip:** Use `/games {subcommand}` to start playing!"
        )

    async def _handle_video_command(self, message: discord.Message, args: str):
        """Handle video commands."""
        try:
            # Parse arguments if provided
            message_count = 10
            duration = 21.0
            target_channel = None
            
            if args:
                # Parse arguments like "15 messages 30 seconds" or "from #general 15 messages"
                args_lower = args.lower()
                
                # Extract message count
                import re
                msg_match = re.search(r'(\d+)\s*messages?', args_lower)
                if msg_match:
                    message_count = int(msg_match.group(1))
                    message_count = max(1, min(20, message_count))  # Clamp between 1-20
                
                # Extract duration
                dur_match = re.search(r'(\d+)\s*seconds?', args_lower)
                if dur_match:
                    duration = float(dur_match.group(1))
                    duration = max(5.0, min(60.0, duration))  # Clamp between 5-60
                
                # Extract channel mention
                channel_match = re.search(r'<#(\d+)>', args)
                if channel_match:
                    channel_id = int(channel_match.group(1))
                    target_channel = message.guild.get_channel(channel_id)
            
            # Validate parameters
            if message_count < 1 or message_count > 20:
                await message.reply("❌ Message count must be between 1 and 20.")
                return
            
            if duration < 5.0 or duration > 60.0:
                await message.reply("❌ Duration must be between 5 and 60 seconds.")
                return
            
            # Use current channel if none specified
            if not target_channel:
                target_channel = message.channel
            
            # Check permissions
            if not target_channel.permissions_for(message.author).read_message_history:
                await message.reply("❌ You don't have permission to read message history in that channel.")
                return
            
            # Send initial response
            await message.reply("🎬 **Creating your meme video...**\nPlease wait while I process the messages and generate the video.")
            
            # Fetch recent messages
            messages = []
            async for msg in target_channel.history(limit=message_count):
                # Skip bot messages and empty messages
                if msg.author.bot or not msg.content.strip():
                    continue
                
                # Get avatar URL
                avatar_url = str(msg.author.display_avatar.url) if msg.author.display_avatar else None
                
                # Check for attachments
                image_url = None
                is_video = False
                has_image = False
                
                if msg.attachments:
                    attachment = msg.attachments[0]
                    if attachment.content_type and attachment.content_type.startswith('image/'):
                        image_url = attachment.url
                        has_image = True
                    elif attachment.content_type and attachment.content_type.startswith('video/'):
                        image_url = attachment.url
                        is_video = True
                        has_image = True
                
                messages.append({
                    "name": msg.author.display_name,
                    "message": msg.content,
                    "avatar": avatar_url,
                    "image_url": image_url,
                    "is_video": is_video,
                    "has_image": has_image,
                    "guild": message.guild
                })
            
            if not messages:
                await message.reply("❌ No valid messages found to create a video from.")
                return
            
            # Reverse messages to show oldest first
            messages.reverse()
            
            # Import the video generation function
            from video import generate_meme_video
            
            # Generate the video with audio enabled and auto-style
            video_buffer = await generate_meme_video(messages, duration=duration, add_audio=True, audio_style="auto")
            
            # Check if video was generated successfully
            if not video_buffer or video_buffer.getvalue() == b'':
                await message.reply("❌ Failed to generate video. Please try again.")
                return
            
            # Create Discord file
            video_file = discord.File(video_buffer, filename="meme_video.mp4")
            
            # Create embed
            embed = discord.Embed(
                title="🎬 Meme Video Created!",
                description=f"Generated from {len(messages)} messages in {target_channel.mention}",
                color=discord.Color.purple()
            )
            embed.add_field(name="Duration", value=f"{duration}s", inline=True)
            embed.add_field(name="Messages", value=str(len(messages)), inline=True)
            embed.add_field(name="Channel", value=target_channel.mention, inline=True)
            embed.add_field(name="Audio", value="🔊 Enabled", inline=True)
            embed.set_footer(text=f"Created by {message.author.display_name}")
            embed.timestamp = message.created_at
            
            await message.reply(embed=embed, file=video_file)
            
        except Exception as e:
            import logging
            logging.error(f"Error creating meme video via mention: {e}")
            await message.reply(f"❌ An error occurred while creating the video: {str(e)}")

    def get_help_text(self) -> str:
        """Get help text for mention commands."""
        help_text = "**🎯 Mention Commands**\n\n"
        help_text += "Mention me with a command to get quick access:\n\n"
        
        # Group commands by category
        categories = {
            "🎵 Music": ["play", "pause", "resume", "skip", "next", "stop", "leave", "queue", "nowplaying"],
            "🤖 AI": ["ask", "summarize", "translate", "say", "image", "generate", "edit", "meme", "logo"],
            "🎮 Fun": ["joke", "quote", "fact", "roll", "flip", "8ball"],
            "🔧 Utility": ["ping", "serverinfo", "userinfo", "avatar", "help"],
            "🎬 Video": ["video", "memevideo"],
            "🎲 Games": ["tictactoe", "hangman", "rps"]
        }
        
        for category, commands in categories.items():
            help_text += f"**{category}**\n"
            for cmd in commands:
                help_text += f"• `@JiNsX-Ai {cmd}`\n"
            help_text += "\n"
        
        help_text += "💡 **Note:** Mention commands provide quick access. Use `/` for full slash command features!\n\n"
        help_text += "**🎵 Music Examples:**\n"
        help_text += "• `@JiNsX Ai play despacito` - Play a song\n"
        help_text += "• `@JiNsX Ai pause` - Pause current song\n"
        help_text += "• `@JiNsX Ai skip` - Skip to next song\n"
        help_text += "• `@JiNsX Ai queue` - Show music queue\n\n"
        help_text += "**🎬 Video Examples:**\n"
        help_text += "• `@JiNsX Ai Create meme video` - Create video from current channel\n"
        help_text += "• `@JiNsX Ai Create meme video 15 messages` - Specify message count\n"
        help_text += "• `@JiNsX Ai Create meme video from #general 20 messages 30 seconds` - Full parameters\n"
        help_text += "• `@JiNsX Ai Create meme video with AI` - Enable AI enhancements\n"
        help_text += "• `@JiNsX Ai Create meme video no audio` - Create without audio"
        return help_text

def setup_mention_commands(bot):
    """Setup mention command handling."""
    handler = MentionCommandHandler(bot)
    
    # Add the handler to the bot for access in other modules
    bot.mention_handler = handler
    
    logger.info("✓ Mention command system loaded")
