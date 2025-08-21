# eventhandler.py - REVISED TO DELEGATE TEXT PROCESSING
import discord
import logging # Import logging for this module
import json
import os
import google.generativeai as genai

# Import your other modules
from moderation import check_for_suspicious_links
from multimodule import process_message_with_attachment
from texthandler import process_text_mention # This will now be the main text handler
from leveling import leveling_system, send_level_up_message
from supabase_leveling import supabase_leveling_system, send_level_up_message as supabase_send_level_up_message
from supabase_client import get_supabase

# Get a logger instance for this module
logger = logging.getLogger(__name__)

# FAQ Configuration - Empty list means FAQ works in ALL channels across ALL servers
FAQ_CHANNELS = [
    # Leave empty for multi-server support, or add specific channel IDs to restrict FAQ to certain channels
    # Example: 1234567890123456789,  # #help channel
]

async def check_faq_response(message: discord.Message):
    """Check if the message matches any FAQ and respond if it does"""
    try:
        # Only check FAQ in designated channels or if no channels specified
        if FAQ_CHANNELS and message.channel.id not in FAQ_CHANNELS:
            return False
            
        # Load FAQs from Supabase
        try:
            from supabase_client import get_supabase
            supabase = get_supabase()
            
            if not supabase:
                logger.warning("Supabase not available, skipping FAQ check")
                return False
            
            faqs = await supabase.get_faq_entries(guild_id=str(message.guild.id))
            
            if not faqs:
                return False  # No FAQs to check against
                
        except Exception as e:
            logger.error(f"Error loading FAQs from Supabase: {e}")
            return False

        # Create the context for the AI
        faq_list = "\n".join([f"Q{i+1}: {item['question']}" for i, item in enumerate(faqs)])
        
        from gemini_config import get_model
        model = get_model('flash15normal')  # Fast processing for FAQ matching
        prompt = (
            "You are an expert FAQ bot. A user has sent a message. "
            "Does their message closely match the meaning of any of the following questions? "
            "If it's a very close match, respond with ONLY the corresponding number (e.g., 'Q1'). "
            "If it is not a close match, respond with ONLY the word 'NO'.\n\n"
            f"--- FAQ LIST ---\n{faq_list}\n\n"
            f"--- USER MESSAGE ---\n{message.content}"
        )
        
        response = await model.generate_content_async(prompt)
        match = response.text.strip()

        if match.upper().startswith('Q'):
            try:
                faq_index = int(match[1:]) - 1
                if 0 <= faq_index < len(faqs):
                    selected_faq = faqs[faq_index]
                    answer = selected_faq['answer']
                    
                    # Increment usage count
                    try:
                        await supabase.increment_faq_usage(selected_faq['id'])
                    except Exception as e:
                        logger.warning(f"Failed to increment FAQ usage: {e}")
                    
                    embed = discord.Embed(
                        title="📋 FAQ Response",
                        description=f"**Q:** {selected_faq['question']}\n\n**A:** {answer}",
                        color=discord.Color.blue()
                    )
                    embed.set_footer(text="This is an automated FAQ response")
                    await message.reply(embed=embed)
                    logger.info(f"Sent FAQ response #{faq_index + 1} to {message.author.name}")
                    return True
            except (ValueError, IndexError):
                pass  # AI gave a bad response, continue normal processing
        
        return False
        
    except Exception as e:
        logger.error(f"Error in FAQ check: {e}")
        return False

def setup_event_handler(bot):

    @bot.event
    async def on_message(message: discord.Message):
        # ALWAYS log that we received a message - even from the bot itself
        logger.info(f"🔥 MESSAGE RECEIVED: Author={message.author.name}, Content='{message.content[:50]}...', Guild={message.guild.name if message.guild else 'DM'}")
        
        # Ignore messages from the bot itself
        if message.author == bot.user:
            logger.info("⚠️ Ignoring message from bot itself")
            return
        
        # Track message processing statistics
        if hasattr(bot, 'stats_manager') and bot.stats_manager:
            await bot.stats_manager.increment_counter('messages')
            
            # Track command usage if it starts with / or is a mention command
            if message.content.startswith('/') or bot.user in message.mentions:
                await bot.stats_manager.increment_counter('commands')

        # Debug logging for ALL messages
        logger.info(f"🔍 PROCESSING MESSAGE: {message.author.name} in {message.guild.name if message.guild else 'DM'}: '{message.content[:100]}...'")
        logger.info(f"   Bot user: {bot.user.name} (ID: {bot.user.id})")
        logger.info(f"   Mentions: {[m.name for m in message.mentions]}")
        logger.info(f"   Mention IDs: {[m.id for m in message.mentions]}")
        logger.info(f"   Bot in mentions: {bot.user in message.mentions}")
        logger.info(f"   Is DM: {isinstance(message.channel, discord.DMChannel)}")
        logger.info(f"   Starts with /: {message.content.startswith('/')}")
        
        # Check bot permissions in the channel
        if message.guild:
            bot_member = message.guild.get_member(bot.user.id)
            if bot_member:
                permissions = message.channel.permissions_for(bot_member)
                logger.info(f"   Bot permissions: send_messages={permissions.send_messages}")
                
                # --- FIX ---
                # If the bot can't send messages in this channel, stop processing.
                if not permissions.send_messages:
                    logger.error(f"❌ BOT CANNOT SEND MESSAGES IN CHANNEL {message.channel.name}!")
                    return
            else:
                logger.warning(f"   Bot member not found in guild {message.guild.name}")

        # Step 1: Moderation Check
        if await check_for_suspicious_links(message):
            guild_name = message.guild.name if message.guild else "DM"
            logger.info(f"Suspicious link detected from {message.author.name} in {guild_name}. Message ignored.")
            return

        # Step 2: FAQ Check (for non-mention messages in help channels)
        # This allows FAQ to work even without mentioning the bot
        if not message.content.startswith('/') and not (bot.user in message.mentions):
            faq_responded = await check_faq_response(message)
            if faq_responded:
                logger.info(f"FAQ response sent to {message.author.name}, skipping normal AI processing")
                return

        # Step 3: Check if this is a mention command first
        if bot.user in message.mentions and not message.content.startswith('/'):
            # Check if the mention handler exists and can process this
            if hasattr(bot, 'mention_handler'):
                command_info = bot.mention_handler.parse_mention_command(message.content, bot.user.id)
                if command_info:
                    logger.info(f"🎯 Mention command detected: {command_info}")
                    # Let the mention handler process this
                    success = await bot.mention_handler.execute_mention_command(message, command_info)
                    if success:
                        # Mention command was handled successfully, skip AI processing
                        logger.info("✅ Mention command executed successfully, skipping AI processing")
                        # Continue with leveling but skip AI processing
                        if message.guild and not message.author.bot:
                            try:
                                # Try Supabase leveling first, fallback to JSON if unavailable
                                supabase = get_supabase()
                                if supabase and supabase.is_connected():
                                    new_level = await supabase_leveling_system.add_xp(message.author, message)
                                    if new_level:
                                        await supabase_send_level_up_message(message.author, new_level, message.guild)
                                else:
                                    new_level = await leveling_system.add_xp(message.author, message)
                                    if new_level:
                                        await send_level_up_message(message.author, new_level, message.guild)
                            except Exception as e:
                                logger.error(f"Error in leveling system: {e}", exc_info=True)
                        return  # Exit early to prevent AI processing
                    else:
                        # Mention command failed, fall through to AI processing
                        logger.info("❌ Mention command failed, falling back to AI processing")
                else:
                    logger.info("ℹ️ Mention detected but not a command, proceeding to AI processing")
            else:
                logger.warning("⚠️ Mention handler not available, proceeding to AI processing")

        # Step 4: AI Processing Logic (Centralized decision based on bot mention or DM)
        is_dm = isinstance(message.channel, discord.DMChannel)
        is_bot_mentioned = bot.user in message.mentions if message.guild else False # Check for mention only in guilds

        logger.info(f"   Processing decision: DM={is_dm}, Mentioned={is_bot_mentioned}, Slash={message.content.startswith('/')}")
        logger.info(f"   Guild exists: {message.guild is not None}")
        logger.info(f"   Should process: {(is_bot_mentioned or is_dm) and not message.content.startswith('/')}")
        logger.info(f"   Message content: '{message.content}'")
        logger.info(f"   Bot user ID: {bot.user.id}")
        logger.info(f"   Mention IDs: {[m.id for m in message.mentions]}")

        # If bot is mentioned or it's a DM, and it's not a slash command
        if (is_bot_mentioned or is_dm) and not message.content.startswith('/'):
            logger.info(f"✅ PROCESSING MESSAGE from {message.author.name} in {message.guild.name if message.guild else 'DM'}")
            
            has_attachment = len(message.attachments) > 0

            if has_attachment:
                # Use the powerful multimodal handler for files
                logger.info(f"📎 Processing attachment message from {message.author.name}")
                try:
                    await process_message_with_attachment(bot, message)
                except Exception as e:
                    logger.error(f"Error in process_message_with_attachment: {e}", exc_info=True)
                    try:
                        await message.reply("I'm here! But there was an error processing your attachment. Please try again.")
                    except discord.errors.Forbidden:
                        logger.warning("Cannot reply to message - missing permissions")
                    except Exception as reply_error:
                        logger.error(f"Failed to send error reply: {reply_error}")
            else:
                # Use the specialized text handler for text-only mentions/DMs
                # This function will now handle system_instruction and safety settings
                logger.info(f"💬 Processing text message from {message.author.name}")
                try:
                    await process_text_mention(bot, message)
                except Exception as e:
                    logger.error(f"Error in process_text_mention: {e}", exc_info=True)
                    # Fallback: send a simple response
                    try:
                        await message.reply("I'm here! But there was an error processing your message. Please try again.")
                    except Exception as reply_error:
                        logger.error(f"Failed to send error reply: {reply_error}")
        else:
            logger.info(f"❌ IGNORING message - not mentioned, not DM, or is slash command")
        
        # Step 5: Leveling System - Award XP for all non-bot messages in guilds
        if message.guild and not message.author.bot and not message.content.startswith('/'):
            try:
                # Try Supabase leveling first, fallback to JSON if unavailable
                supabase = get_supabase()
                if supabase and supabase.is_connected():
                    new_level = await supabase_leveling_system.add_xp(message.author, message)
                    if new_level:
                        # User leveled up! Send notification
                        await supabase_send_level_up_message(message.author, new_level, message.guild)
                else:
                    # Fallback to JSON-based leveling
                    new_level = await leveling_system.add_xp(message.author, message)
                    if new_level:
                        # User leveled up! Send notification
                        await send_level_up_message(message.author, new_level, message.guild)
            except Exception as e:
                logger.error(f"Error in leveling system: {e}", exc_info=True)
        
        # Analytics system disabled - using supabase_memory.py for conversation history instead