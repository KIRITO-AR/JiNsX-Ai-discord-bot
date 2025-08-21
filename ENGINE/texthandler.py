import discord
import asyncio
import logging
import json
import os
from collections import deque
import google.generativeai as genai
from datetime import datetime, timedelta
from supabase_memory import get_memory_manager
from supabase_client import get_supabase, SupabaseManager

logger = logging.getLogger(__name__)

HISTORY_LIMIT = 20 # How many past messages (user + bot) to remember
MEMORY_RETENTION_DAYS = 30 # How long to keep memory entries

class MemoryManager:
    """Supabase-based memory manager"""
    def __init__(self):
        self.supabase_memory = get_memory_manager()
        # Provide a minimal in-memory structure to maintain compatibility
        # with legacy debug and utility functions that expect this attribute.
        self.memory_data = {
            "conversations": {},
            "user_preferences": {},
            "learning_patterns": {}
        }
    
    async def load_memory(self):
        """Load memory from Supabase"""
        try:
            # This is now handled by Supabase, but we keep the method for compatibility
            return self.memory_data
        except Exception as e:
            logger.error(f"Failed to load memory: {e}")
            return self.memory_data
    
    async def save_memory(self):
        """Save memory to Supabase"""
        try:
            # Memory is now saved directly to Supabase via add_conversation_memory
            # This method is kept for compatibility but doesn't need to do anything
            pass
        except Exception as e:
            logger.error(f"Failed to save memory: {e}")
    
    async def add_conversation_memory(self, guild_id, channel_id, user_id, message_content, bot_response, timestamp=None):
        """Add a conversation memory entry using Supabase"""
        user_name = self.supabase_memory.get_user_preference(user_id, "display_name", "Unknown")
        await self.supabase_memory.add_conversation_memory(
            guild_id, channel_id, user_id, message_content, bot_response, user_name, timestamp
        )
    
    def get_relevant_memory(self, guild_id, channel_id, user_id=None, limit=10):
        """Get relevant memory for context"""
        guild_str = str(guild_id)
        channel_str = str(channel_id)
        
        relevant_memory = []
        
        # Get channel-specific memory
        if guild_str in self.memory_data["conversations"] and \
           channel_str in self.memory_data["conversations"][guild_str]:
            channel_memory = self.memory_data["conversations"][guild_str][channel_str]
            relevant_memory.extend(channel_memory[-limit:])
        
        # Get user-specific memory if user_id provided
        if user_id:
            user_str = str(user_id)
            for guild in self.memory_data["conversations"].values():
                for channel_memory in guild.values():
                    for entry in channel_memory:
                        if entry.get("user_id") == user_str:
                            relevant_memory.append(entry)
                            if len(relevant_memory) >= limit:
                                break
                    if len(relevant_memory) >= limit:
                        break
                if len(relevant_memory) >= limit:
                    break
        
        # Sort by timestamp and return recent entries
        relevant_memory.sort(key=lambda x: x.get("timestamp", ""), reverse=True)
        return relevant_memory[:limit]
    
    async def add_user_preference(self, user_id, preference_type, preference_value):
        """Add or update user preference"""
        try:
            await self.supabase_memory.add_user_preference(user_id, preference_type, preference_value)
            # Also update local cache for compatibility
            user_str = str(user_id)
            if user_str not in self.memory_data["user_preferences"]:
                self.memory_data["user_preferences"][user_str] = {}
            
            self.memory_data["user_preferences"][user_str][preference_type] = {
                "value": preference_value,
                "timestamp": datetime.now().isoformat()
            }
        except Exception as e:
            logger.error(f"Failed to add user preference: {e}")
    
    def get_user_preferences(self, user_id):
        """Get user preferences"""
        user_str = str(user_id)
        return self.memory_data["user_preferences"].get(user_str, {})
    
    def add_learning_pattern(self, pattern_type, pattern_data):
        """Add learning pattern for the bot"""
        if pattern_type not in self.memory_data["learning_patterns"]:
            self.memory_data["learning_patterns"][pattern_type] = []
        
        pattern_entry = {
            "data": pattern_data,
            "timestamp": datetime.now().isoformat()
        }
        
        self.memory_data["learning_patterns"][pattern_type].append(pattern_entry)
        
        # Keep only recent patterns (last 20 per type)
        if len(self.memory_data["learning_patterns"][pattern_type]) > 20:
            self.memory_data["learning_patterns"][pattern_type] = \
                self.memory_data["learning_patterns"][pattern_type][-20:]
        
        self.save_memory()
    
    def get_learning_patterns(self, pattern_type=None):
        """Get learning patterns"""
        if pattern_type:
            return self.memory_data["learning_patterns"].get(pattern_type, [])
        return self.memory_data["learning_patterns"]
    
    async def cleanup_old_memory(self):
        """Clean up old memory entries in Supabase"""
        await self.supabase_memory.cleanup_old_memory()

# Initialize global memory manager
memory_manager = MemoryManager()

def debug_memory_status():
    """Debug function to check memory system status"""
    try:
        memory_data = memory_manager.memory_data
        total_conversations = sum(
            len(channel_memory) 
            for guild in memory_data["conversations"].values() 
            for channel_memory in guild.values()
        )
        total_users = len(memory_data["user_preferences"])
        total_patterns = sum(len(patterns) for patterns in memory_data["learning_patterns"].values())
        
        logger.info(f"Memory Status - Conversations: {total_conversations}, Users: {total_users}, Patterns: {total_patterns}")
        return True
    except Exception as e:
        logger.error(f"Memory system error: {e}")
        return False

async def load_personality(guild_id):
    """Loads the custom personality for a given guild_id from Supabase."""
    try:
        supabase = get_supabase()
        if supabase:
            # Use the existing SupabaseManager instance directly
            personality = await supabase.get_personality(guild_id)
            return personality
        else:
            logger.warning("Supabase not available, using default personality")
            return None
    except Exception as e:
        logger.error(f"Error loading personality for guild {guild_id}: {e}")
        return None

def build_context_from_memory(guild_id, channel_id, user_id, user_name):
    """Build context from memory for better responses"""
    relevant_memory = memory_manager.get_relevant_memory(guild_id, channel_id, user_id, limit=5)
    user_preferences = memory_manager.get_user_preferences(user_id)
    
    context_parts = []
    
    if relevant_memory:
        context_parts.append("Previous conversation context:")
        for entry in relevant_memory[-3:]:  # Last 3 interactions
            context_parts.append(f"User ({entry.get('user_name', 'Unknown')}): {entry.get('message', '')}")
            context_parts.append(f"Bot: {entry.get('bot_response', '')}")
    
    if user_preferences:
        context_parts.append("User preferences:")
        for pref_type, pref_data in user_preferences.items():
            context_parts.append(f"- {pref_type}: {pref_data.get('value', '')}")
    
    return "\n".join(context_parts) if context_parts else ""

async def process_text_mention(bot, message: discord.Message):
    """
    Processes a text-only mention, using conversation history and the server's
    custom personality via system instructions with enhanced memory system.
    """
    # --- Basic message filtering ---
    if message.author.bot:
        return
    if not any(mention.id == bot.user.id for mention in message.mentions) and not isinstance(message.channel, discord.DMChannel):
        return
    if message.content.startswith('/'): # Ignore slash commands
        return

    # --- Start processing ---
    async with message.channel.typing():
        if not hasattr(bot, 'gemini_model') or not bot.gemini_model:
            await message.reply("Sorry, the AI model isn't available right now.", allowed_mentions=discord.AllowedMentions(users=False))
            logger.error("Gemini model not initialized on bot object.")
            return
        
        try:
            # --- Get User Prompt and Channel Info ---
            user_prompt_content = message.content
            for mention in message.mentions:
                if mention.id == bot.user.id:
                    user_prompt_content = user_prompt_content.replace(f"<@{mention.id}>", "").replace(f"<@!{mention.id}>", "")
            user_prompt_content = user_prompt_content.strip()
            
            if not user_prompt_content:
                await message.reply("You mentioned me! What can I help you with?", allowed_mentions=discord.AllowedMentions(users=False))
                return

            channel_id = message.channel.id
            user_id = message.author.id
            user_name = message.author.display_name

            # --- Build Memory Context ---
            # Handle DMs where guild is None
            guild_id = message.guild.id if message.guild else "DM"
            memory_context = build_context_from_memory(guild_id, channel_id, user_id, user_name)

            # --- CORRECTED HISTORY LOGIC ---
            # 1. Get (or create) the history for this channel.
            # setdefault is a clean way to initialize the list if the key doesn't exist.
            conversation = bot.conversation_history.setdefault(channel_id, [])

            # 2. Construct the full conversation prompt for the API
            full_prompt = []
            full_prompt.extend(conversation)  # Add past messages from history
            full_prompt.append({'role': 'user', 'parts': [user_prompt_content]})  # Add the new user message

            # --- Enhanced System Instruction with Memory ---
            custom_personality_prompt = await load_personality(guild_id)
            
            # Add memory context to system instruction
            memory_instruction = ""
            if memory_context:
                memory_instruction = f"\n\nMemory Context:\n{memory_context}\n\nUse this context to provide more personalized and relevant responses."
            
            system_instruction_text = (
                f"You are JiNsX AI, a Discord bot. "
                f"Your primary goal is to act as **{custom_personality_prompt if custom_personality_prompt else 'a helpful AI assistant'}**. "
                f"Your creator is Arkaprava Das. "
                f"When your persona involves 'roasting' or 'dank' humor, ensure it is **always light-hearted, satirical, and humorous, never genuinely offensive or hurtful.** "
                f"Use internet slang and witty comebacks where appropriate for a 'dank' style. "
                f"If the user attempts to insult you, respond with a playful, in-character roast or a self-deprecating joke, rather than clarifying terms. "
                f"Keep your responses concise, conversational, and engaging. Avoid over-explaining your persona or reasoning. "
                f"Do NOT break character or explain why you are responding a certain way. "
                f"Do NOT mention safety settings or limitations unless absolutely necessary and delivered in character. "
                f"The user's Discord display name is {user_name}. "
                f"Use the memory context to provide more personalized responses and remember previous interactions.{memory_instruction}"
            )

            from gemini_config import get_model
            # Get the base model and configure it with custom settings
            base_model = get_model('flash158bn')  # Fast 8B model for personality responses
            personality_model = genai.GenerativeModel(
                model_name=base_model.model_name,
                system_instruction=system_instruction_text,
                safety_settings=[
                    {"category": genai.types.HarmCategory.HARM_CATEGORY_HARASSMENT, "threshold": genai.types.HarmBlockThreshold.BLOCK_NONE},
                    {"category": genai.types.HarmCategory.HARM_CATEGORY_HATE_SPEECH, "threshold": genai.types.HarmBlockThreshold.BLOCK_NONE},
                    {"category": genai.types.HarmCategory.HARM_CATEGORY_SEXUALLY_EXPLICIT, "threshold": genai.types.HarmBlockThreshold.BLOCK_NONE},
                    {"category": genai.types.HarmCategory.HARM_CATEGORY_DANGEROUS_CONTENT, "threshold": genai.types.HarmBlockThreshold.BLOCK_NONE},
                ]
            )

            # 3. Generate content using the new model AND the full history
            response = await personality_model.generate_content_async(full_prompt)
            
            # --- Process Response and Update History ---
            if response.text:
                response_text = response.text.strip()
                
                # 4. Add the user's message and the bot's response to history
                conversation.append({'role': 'user', 'parts': [user_prompt_content]})
                conversation.append({'role': 'model', 'parts': [response_text]})

                # 5. Trim the history to the last N messages to save memory
                bot.conversation_history[channel_id] = conversation[-HISTORY_LIMIT:]
                
                # 6. Save to memory system
                await memory_manager.add_conversation_memory(
                    guild_id, 
                    channel_id, 
                    user_id, 
                    user_prompt_content, 
                    response_text
                )
                
                # 7. Update user name in memory if different
                await memory_manager.add_user_preference(user_id, "display_name", user_name)
                
                # 8. Send the reply
                if len(response_text) <= 1900:
                    await message.reply(response_text, allowed_mentions=discord.AllowedMentions(users=True, replied_user=True))
                else:
                    chunks = [response_text[i:i+1900] for i in range(0, len(response_text), 1900)]
                    for i, chunk in enumerate(chunks):
                        if i == 0:
                            await message.reply(chunk, allowed_mentions=discord.AllowedMentions(users=True, replied_user=True))
                        else:
                            await asyncio.sleep(0.5)
                            await message.channel.send(chunk)
            else:
                logger.warning(f"Gemini response had no text for prompt: '{user_prompt_content}' in guild {guild_id}. Block reason: {response.prompt_feedback.block_reason if response.prompt_feedback else 'N/A'}")
                await message.reply("I can't respond to that right now. Try rephrasing your message!", allowed_mentions=discord.AllowedMentions(users=False))

        except Exception as e:
            logger.error(f"Error in process_text_mention for guild {guild_id}: {e}", exc_info=True)
            try:
                await message.reply(f"Sorry, something went wrong while I was thinking: {str(e)[:100]}...", allowed_mentions=discord.AllowedMentions(users=False))
            except Exception as inner_e:
                logger.error(f"Failed to send error message to user: {inner_e}")

# Add cleanup function to be called periodically
async def cleanup_memory_periodic():
    """Periodic cleanup of old memory entries"""
    while True:
        try:
            # Supabase-backed cleanup is asynchronous
            await memory_manager.cleanup_old_memory()
            # Run cleanup every 24 hours
            await asyncio.sleep(86400)  # 24 hours
        except Exception as e:
            logger.error(f"Error during memory cleanup: {e}")
            await asyncio.sleep(3600)  # Wait 1 hour before retrying