# supabase_memory.py - Supabase-based Memory Manager
import discord
import asyncio
import logging
from datetime import datetime, timedelta
from typing import Dict, List, Optional
from supabase_client import get_supabase

logger = logging.getLogger(__name__)

HISTORY_LIMIT = 20  # How many past messages (user + bot) to remember
MEMORY_RETENTION_DAYS = 30  # How long to keep memory entries

class SupabaseMemoryManager:
    def __init__(self):
        self.supabase = None
        self.user_preferences = {}  # Cache for user preferences
    
    def get_supabase(self):
        """Get fresh Supabase connection"""
        if not self.supabase:
            self.supabase = get_supabase()
        return self.supabase
    
    async def add_conversation_memory(self, guild_id, channel_id, user_id, message_content, bot_response, user_name="Unknown", timestamp=None):
        """Add a conversation memory entry to Supabase"""
        supabase = self.get_supabase()
        if not supabase or not supabase.is_connected():
            logger.warning("Supabase not available, skipping conversation memory")
            return
        
        try:
            await supabase.add_conversation_memory(
                guild_id=str(guild_id),
                channel_id=str(channel_id), 
                user_id=str(user_id),
                message_content=message_content,
                bot_response=bot_response,
                user_name=user_name
            )
            logger.debug(f"Conversation memory saved to Supabase for user {user_id}")
        except Exception as e:
            logger.error(f"Failed to save conversation memory to Supabase: {e}")
    
    async def get_conversation_context(self, guild_id, channel_id, limit=HISTORY_LIMIT):
        """Get recent conversation history for context"""
        supabase = self.get_supabase()
        if not supabase or not supabase.is_connected():
            logger.warning("Supabase not available, no conversation context")
            return []
        
        try:
            history = await supabase.get_conversation_history(
                guild_id=str(guild_id),
                channel_id=str(channel_id),
                limit=limit
            )
            
            # Convert to the format expected by the text handler
            context = []
            for entry in reversed(history):  # Reverse to get chronological order
                context.append({
                    "user_message": entry.get("message", ""),
                    "bot_response": entry.get("bot_response", ""),
                    "user_name": entry.get("user_name", "Unknown"),
                    "timestamp": entry.get("timestamp", "")
                })
            
            return context
        except Exception as e:
            logger.error(f"Failed to get conversation context from Supabase: {e}")
            return []
    
    def update_user_preference(self, user_id, key, value):
        """Update user preference (cached in memory for now)"""
        if user_id not in self.user_preferences:
            self.user_preferences[user_id] = {}
        
        self.user_preferences[user_id][key] = {
            "value": value,
            "timestamp": datetime.now().isoformat()
        }
        
        logger.debug(f"Updated user preference for {user_id}: {key} = {value}")
    
    async def add_user_preference(self, user_id, key, value):
        """Add user preference (alias for update_user_preference for compatibility)"""
        self.update_user_preference(user_id, key, value)
    
    def get_user_preference(self, user_id, key, default=None):
        """Get user preference"""
        if user_id in self.user_preferences and key in self.user_preferences[user_id]:
            return self.user_preferences[user_id][key]["value"]
        return default
    
    async def cleanup_old_memory(self):
        """Clean up old conversation memories"""
        supabase = self.get_supabase()
        if not supabase or not supabase.is_connected():
            logger.warning("Supabase not available, skipping memory cleanup")
            return
        
        try:
            await supabase.cleanup_old_conversations(days=MEMORY_RETENTION_DAYS)
            logger.info(f"Cleaned up conversations older than {MEMORY_RETENTION_DAYS} days")
        except Exception as e:
            logger.error(f"Failed to cleanup old memory: {e}")
    
    def get_memory_stats(self):
        """Get memory statistics"""
        return {
            "conversations": "Stored in Supabase",
            "users": len(self.user_preferences),
            "patterns": 0,  # Not implemented yet
            "retention_days": MEMORY_RETENTION_DAYS
        }

# Global instance
supabase_memory_manager = SupabaseMemoryManager()

def get_memory_manager():
    """Get the global Supabase memory manager instance"""
    return supabase_memory_manager
