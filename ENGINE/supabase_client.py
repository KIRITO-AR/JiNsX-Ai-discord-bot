# supabase_client.py - Supabase Integration for JiNsX AI Bot
import logging
import json
import asyncio
from typing import Dict, List, Optional, Tuple, Any
from datetime import datetime, timedelta
from supabase import create_client, Client
from supabase.client import ClientOptions

logger = logging.getLogger(__name__)

class SupabaseManager:
    def __init__(self, url: str, key: str):
        """Initialize Supabase client"""
        self.url = url
        self.key = key
        self.client: Optional[Client] = None
        self._initialize_client()
    
    def _initialize_client(self):
        """Initialize the Supabase client with error handling"""
        try:
            self.client = create_client(self.url, self.key)
            logger.info("✅ Supabase client initialized successfully")
        except Exception as e:
            logger.error(f"❌ Failed to initialize Supabase client: {e}")
            self.client = None
    
    def is_connected(self) -> bool:
        """Check if Supabase client is connected"""
        return self.client is not None
    
    # ==================== USER MANAGEMENT ====================
    
    async def upsert_user(self, user_id: str, username: str = None, discriminator: str = None, avatar_url: str = None) -> bool:
        """Insert or update user information"""
        try:
            data = {
                "user_id": str(user_id),
                "updated_at": datetime.now().isoformat()
            }
            
            if username:
                data["username"] = username
            if discriminator:
                data["discriminator"] = discriminator
            if avatar_url:
                data["avatar_url"] = avatar_url
            
            # Use upsert with on_conflict parameter
            result = self.client.table("users").upsert(data, on_conflict="user_id").execute()
            logger.debug(f"User {user_id} upserted successfully")
            return True
        except Exception as e:
            logger.error(f"Error upserting user {user_id}: {e}")
            return False
    
    async def get_user(self, user_id: str) -> Optional[Dict]:
        """Get user information"""
        try:
            result = self.client.table("users").select("*").eq("user_id", str(user_id)).execute()
            return result.data[0] if result.data else None
        except Exception as e:
            logger.error(f"Error getting user {user_id}: {e}")
            return None
    
    # ==================== GUILD MANAGEMENT ====================
    
    async def upsert_guild(self, guild_id: str, guild_name: str = None, owner_id: str = None, member_count: int = None) -> bool:
        """Insert or update guild information"""
        try:
            data = {
                "guild_id": str(guild_id),
                "updated_at": datetime.now().isoformat()
            }
            
            if guild_name:
                data["guild_name"] = guild_name
            if owner_id:
                data["owner_id"] = str(owner_id)
            if member_count:
                data["member_count"] = member_count
            
            result = self.client.table("guilds").upsert(data, on_conflict="guild_id").execute()
            logger.debug(f"Guild {guild_id} upserted successfully")
            return True
        except Exception as e:
            logger.error(f"Error upserting guild {guild_id}: {e}")
            return False
    
    # ==================== LEVELING SYSTEM ====================
    
    async def add_user_xp(self, user_id: str, guild_id: str, xp_gain: int, username: str = None) -> Optional[Tuple[int, int]]:
        """Add XP to user and return (old_level, new_level)"""
        try:
            # First ensure user exists
            await self.upsert_user(user_id, username)
            
            # Call the database function to update XP and calculate level
            result = self.client.rpc("update_user_level", {
                "p_user_id": str(user_id),
                "p_guild_id": str(guild_id),
                "p_xp_gain": xp_gain,
                "p_username": username
            }).execute()
            
            if result.data:
                data = result.data[0]
                return (data["old_level"], data["new_level"])
            return None
        except Exception as e:
            logger.error(f"Error adding XP for user {user_id} in guild {guild_id}: {e}")
            return None
    
    async def get_user_level(self, user_id: str, guild_id: str) -> Optional[Dict]:
        """Get user's level data for a guild"""
        try:
            result = self.client.table("user_levels").select("*").eq("user_id", str(user_id)).eq("guild_id", str(guild_id)).execute()
            return result.data[0] if result.data else None
        except Exception as e:
            logger.error(f"Error getting user level for {user_id} in guild {guild_id}: {e}")
            return None
    
    async def get_guild_leaderboard(self, guild_id: str, limit: int = 10, offset: int = 0) -> List[Dict]:
        """Get guild leaderboard"""
        try:
            result = self.client.rpc("get_guild_leaderboard", {
                "p_guild_id": str(guild_id),
                "p_limit": limit,
                "p_offset": offset
            }).execute()
            return result.data or []
        except Exception as e:
            logger.error(f"Error getting leaderboard for guild {guild_id}: {e}")
            return []
    
    async def get_user_rank(self, user_id: str, guild_id: str) -> Optional[int]:
        """Get user's rank in guild"""
        try:
            # Get all users ordered by level and XP
            result = self.client.table("user_levels").select("user_id").eq("guild_id", str(guild_id)).order("level", desc=True).order("xp", desc=True).execute()
            
            if result.data:
                for rank, user_data in enumerate(result.data, 1):
                    if user_data["user_id"] == str(user_id):
                        return rank
            return None
        except Exception as e:
            logger.error(f"Error getting user rank for {user_id} in guild {guild_id}: {e}")
            return None
    
    async def reset_user_level(self, user_id: str, guild_id: str) -> bool:
        """Reset user's level data"""
        try:
            result = self.client.table("user_levels").delete().eq("user_id", str(user_id)).eq("guild_id", str(guild_id)).execute()
            logger.info(f"Reset level data for user {user_id} in guild {guild_id}")
            return True
        except Exception as e:
            logger.error(f"Error resetting user level for {user_id} in guild {guild_id}: {e}")
            return False
    
    # ==================== CONVERSATION MEMORY ====================
    
    async def add_conversation(self, user_id: str, guild_id: str, channel_id: str, user_name: str, message: str, bot_response: str) -> bool:
        """Add conversation to memory"""
        try:
            data = {
                "user_id": str(user_id),
                "guild_id": str(guild_id),
                "channel_id": str(channel_id),
                "user_name": user_name,
                "message": message,
                "bot_response": bot_response,
                "timestamp": datetime.now().isoformat()
            }
            
            result = self.client.table("conversations").insert(data).execute()
            logger.debug(f"Conversation added for user {user_id} in channel {channel_id}")
            return True
        except Exception as e:
            logger.error(f"Error adding conversation: {e}")
            return False
    
    async def get_recent_conversations(self, guild_id: str, channel_id: str, limit: int = 10) -> List[Dict]:
        """Get recent conversations for context"""
        try:
            result = self.client.table("conversations").select("*").eq("guild_id", str(guild_id)).eq("channel_id", str(channel_id)).order("timestamp", desc=True).limit(limit).execute()
            return result.data or []
        except Exception as e:
            logger.error(f"Error getting conversations for guild {guild_id}, channel {channel_id}: {e}")
            return []
    
    async def cleanup_old_conversations(self, days: int = 30) -> bool:
        """Clean up conversations older than specified days"""
        try:
            cutoff_date = (datetime.now() - timedelta(days=days)).isoformat()
            result = self.client.table("conversations").delete().lt("timestamp", cutoff_date).execute()
            logger.info(f"Cleaned up conversations older than {days} days")
            return True
        except Exception as e:
            logger.error(f"Error cleaning up old conversations: {e}")
            return False
    
    # ==================== BOT PERSONALITIES ====================
    
    async def get_guild_personality(self, guild_id: str) -> Optional[str]:
        """Get bot personality for guild"""
        try:
            result = self.client.table("bot_personalities").select("personality").eq("guild_id", str(guild_id)).execute()
            return result.data[0]["personality"] if result.data else None
        except Exception as e:
            logger.error(f"Error getting personality for guild {guild_id}: {e}")
            return None
    
    async def set_guild_personality(self, guild_id: str, personality: str, name: str = None, description: str = None) -> bool:
        """Set bot personality for guild"""
        try:
            data = {
                "guild_id": str(guild_id),
                "personality": personality,
                "updated_at": datetime.now().isoformat()
            }
            
            if name:
                data["name"] = name
            if description:
                data["description"] = description
            
            result = self.client.table("bot_personalities").upsert(data, on_conflict="guild_id").execute()
            logger.info(f"Personality set for guild {guild_id}")
            return True
        except Exception as e:
            logger.error(f"Error setting personality for guild {guild_id}: {e}")
            return False
    
    async def get_personality(self, guild_id: str) -> Optional[Dict]:
        """Get bot personality for guild"""
        try:
            result = self.client.table("bot_personalities").select("*").eq("guild_id", str(guild_id)).execute()
            return result.data[0] if result.data else None
        except Exception as e:
            logger.error(f"Error getting personality for guild {guild_id}: {e}")
            return None
    
    async def set_personality(self, guild_id: str, personality: str, name: str = None, description: str = None) -> bool:
        """Alias for set_guild_personality for backward compatibility"""
        return await self.set_guild_personality(guild_id, personality, name, description)
    
    # ==================== MODERATION ====================
    
    async def add_warning(self, user_id: str, guild_id: str, warning_type: str, reason: str = None, moderator_id: str = None, message_content: str = None) -> bool:
        """Add moderation warning"""
        try:
            data = {
                "user_id": str(user_id),
                "guild_id": str(guild_id),
                "warning_type": warning_type,
                "created_at": datetime.now().isoformat()
            }
            
            if reason:
                data["reason"] = reason
            if moderator_id:
                data["moderator_id"] = str(moderator_id)
            if message_content:
                data["message_content"] = message_content
            
            result = self.client.table("moderation_warnings").insert(data).execute()
            logger.info(f"Warning added for user {user_id} in guild {guild_id}: {warning_type}")
            return True
        except Exception as e:
            logger.error(f"Error adding warning: {e}")
            return False
    
    async def get_user_warnings(self, user_id: str, guild_id: str) -> List[Dict]:
        """Get user's warnings in a guild"""
        try:
            result = self.client.table("moderation_warnings").select("*").eq("user_id", str(user_id)).eq("guild_id", str(guild_id)).order("created_at", desc=True).execute()
            return result.data or []
        except Exception as e:
            logger.error(f"Error getting warnings for user {user_id} in guild {guild_id}: {e}")
            return []
    
    # ==================== FAQ SYSTEM ====================
    
    async def get_faq_entries(self, guild_id: str = None) -> List[Dict]:
        """Get FAQ entries for guild or global"""
        try:
            query = self.client.table("faq_entries").select("*")
            if guild_id:
                query = query.eq("guild_id", str(guild_id))
            else:
                query = query.is_("guild_id", "null")
            
            result = query.execute()
            return result.data or []
        except Exception as e:
            logger.error(f"Error getting FAQ entries: {e}")
            return []
    
    async def add_faq_entry(self, question: str, answer: str, guild_id: str = None, category: str = None) -> bool:
        """Add FAQ entry"""
        try:
            data = {
                "question": question,
                "answer": answer,
                "created_at": datetime.now().isoformat()
            }
            
            if guild_id:
                data["guild_id"] = str(guild_id)
            if category:
                data["category"] = category
            
            result = self.client.table("faq_entries").insert(data).execute()
            logger.info(f"FAQ entry added: {question[:50]}...")
            return True
        except Exception as e:
            logger.error(f"Error adding FAQ entry: {e}")
            return False
    
    async def increment_faq_usage(self, faq_id: int) -> bool:
        """Increment FAQ usage counter"""
        try:
            result = self.client.rpc("increment", {"table_name": "faq_entries", "row_id": faq_id, "column_name": "usage_count"}).execute()
            return True
        except Exception as e:
            logger.error(f"Error incrementing FAQ usage: {e}")
            return False
    
    # ==================== BOT SETTINGS ====================
    
    async def get_guild_settings(self, guild_id: str) -> Optional[Dict]:
        """Get bot settings for guild"""
        try:
            result = self.client.table("bot_settings").select("*").eq("guild_id", str(guild_id)).execute()
            return result.data[0] if result.data else None
        except Exception as e:
            logger.error(f"Error getting settings for guild {guild_id}: {e}")
            return None
    
    async def update_guild_settings(self, guild_id: str, **settings) -> bool:
        """Update bot settings for guild"""
        try:
            data = {
                "guild_id": str(guild_id),
                "updated_at": datetime.now().isoformat(),
                **settings
            }
            
            result = self.client.table("bot_settings").upsert(data, on_conflict="guild_id").execute()
            logger.info(f"Settings updated for guild {guild_id}")
            return True
        except Exception as e:
            logger.error(f"Error updating settings for guild {guild_id}: {e}")
            return False
    
    async def update_settings(self, guild_id: str, **settings) -> bool:
        """Alias for update_guild_settings for backward compatibility"""
        return await self.update_guild_settings(guild_id, **settings)
    
    # ==================== CONVERSATION MANAGEMENT ====================
    
    async def add_conversation_memory(self, guild_id: str, channel_id: str, user_id: str, message_content: str, bot_response: str, user_name: str = "Unknown") -> bool:
        """Add a conversation memory entry to Supabase"""
        try:
            data = {
                "user_id": str(user_id),
                "guild_id": str(guild_id), 
                "channel_id": str(channel_id),
                "user_name": user_name,
                "message": message_content,
                "bot_response": bot_response,
                "timestamp": datetime.now().isoformat()
            }
            
            result = self.client.table("conversations").insert(data).execute()
            logger.debug(f"Conversation memory added for user {user_id} in guild {guild_id}")
            return True
        except Exception as e:
            logger.error(f"Error adding conversation memory: {e}")
            return False
    
    async def get_conversation_history(self, guild_id: str, channel_id: str, limit: int = 20) -> List[Dict]:
        """Get recent conversation history for a channel"""
        try:
            result = self.client.table("conversations").select("*").eq("guild_id", str(guild_id)).eq("channel_id", str(channel_id)).order("timestamp", desc=True).limit(limit).execute()
            return result.data if result.data else []
        except Exception as e:
            logger.error(f"Error getting conversation history: {e}")
            return []
    
    async def cleanup_old_conversations(self, days: int = 30) -> bool:
        """Clean up conversations older than specified days"""
        try:
            cutoff_date = (datetime.now() - timedelta(days=days)).isoformat()
            result = self.client.table("conversations").delete().lt("timestamp", cutoff_date).execute()
            logger.info(f"Cleaned up conversations older than {days} days")
            return True
        except Exception as e:
            logger.error(f"Error cleaning up conversations: {e}")
            return False

    # ==================== ANALYTICS SYSTEM ====================
    
    async def record_analytics_event(self, guild_id: str, event_type: str, user_id: str = None, channel_id: str = None) -> bool:
        """Record an analytics event to Supabase"""
        try:
            data = {
                "guild_id": str(guild_id),
                "event_type": event_type,
                "timestamp": datetime.now().isoformat()
            }
            
            if user_id:
                data["user_id"] = str(user_id)
            if channel_id:
                data["channel_id"] = str(channel_id)
            
            result = self.client.table("analytics_events").insert(data).execute()
            logger.debug(f"Analytics event recorded: {event_type} for guild {guild_id}")
            return True
        except Exception as e:
            logger.error(f"Error recording analytics event: {e}")
            return False
    
    async def get_analytics_data(self, guild_id: str, timeframe: str = "30d") -> Dict:
        """Get analytics data for a specific timeframe"""
        try:
            # Calculate cutoff date based on timeframe
            now = datetime.now()
            if timeframe == "1d":
                cutoff = now - timedelta(days=1)
            elif timeframe == "7d":
                cutoff = now - timedelta(days=7)
            elif timeframe == "30d":
                cutoff = now - timedelta(days=30)
            elif timeframe == "90d":
                cutoff = now - timedelta(days=90)
            else:
                cutoff = now - timedelta(days=30)  # Default to 30 days
            
            cutoff_str = cutoff.isoformat()
            
            # Get events within timeframe
            result = self.client.table("analytics_events").select("*").eq("guild_id", str(guild_id)).gte("timestamp", cutoff_str).execute()
            
            if not result.data:
                return {
                    'messages': 0,
                    'commands': 0,
                    'voice_joins': 0,
                    'voice_leaves': 0,
                    'reactions': 0,
                    'active_users': 0,
                    'active_channels': 0
                }
            
            # Process events
            stats = {
                'messages': 0,
                'commands': 0,
                'voice_joins': 0,
                'voice_leaves': 0,
                'reactions': 0,
                'active_users': set(),
                'active_channels': set()
            }
            
            for event in result.data:
                event_type = event.get('event_type', '')
                if event_type == 'message':
                    stats['messages'] += 1
                elif event_type == 'command':
                    stats['commands'] += 1
                elif event_type == 'voice_join':
                    stats['voice_joins'] += 1
                elif event_type == 'voice_leave':
                    stats['voice_leaves'] += 1
                elif event_type == 'reaction':
                    stats['reactions'] += 1
                
                if event.get('user_id'):
                    stats['active_users'].add(event['user_id'])
                if event.get('channel_id'):
                    stats['active_channels'].add(event['channel_id'])
            
            # Convert sets to counts
            stats['active_users'] = len(stats['active_users'])
            stats['active_channels'] = len(stats['active_channels'])
            
            return stats
        except Exception as e:
            logger.error(f"Error getting analytics data: {e}")
            return {}
    
    async def cleanup_old_analytics(self, days: int = 90) -> bool:
        """Clean up analytics events older than specified days"""
        try:
            cutoff_date = (datetime.now() - timedelta(days=days)).isoformat()
            result = self.client.table("analytics_events").delete().lt("timestamp", cutoff_date).execute()
            logger.info(f"Cleaned up analytics events older than {days} days")
            return True
        except Exception as e:
            logger.error(f"Error cleaning up analytics: {e}")
            return False

    # ==================== UTILITY METHODS ====================
    
    async def health_check(self) -> bool:
        """Check if database connection is healthy"""
        try:
            result = self.client.table("users").select("count", count="exact").limit(1).execute()
            logger.info("✅ Supabase health check passed")
            return True
        except Exception as e:
            logger.error(f"❌ Supabase health check failed: {e}")
            return False
    
    async def get_stats(self) -> Dict[str, int]:
        """Get database statistics"""
        try:
            stats = {}
            
            # Get user count
            result = self.client.table("users").select("count", count="exact").execute()
            stats["total_users"] = result.count or 0
            
            # Get guild count
            result = self.client.table("guilds").select("count", count="exact").execute()
            stats["total_guilds"] = result.count or 0
            
            # Get conversation count
            result = self.client.table("conversations").select("count", count="exact").execute()
            stats["total_conversations"] = result.count or 0
            
            # Get warning count
            result = self.client.table("moderation_warnings").select("count", count="exact").execute()
            stats["total_warnings"] = result.count or 0
            
            return stats
        except Exception as e:
            logger.error(f"Error getting database stats: {e}")
            return {}

# Global Supabase manager instance
supabase_manager: Optional[SupabaseManager] = None

def initialize_supabase(url: str, key: str) -> SupabaseManager:
    """Initialize global Supabase manager"""
    global supabase_manager
    supabase_manager = SupabaseManager(url, key)
    return supabase_manager

def get_supabase() -> Optional[SupabaseManager]:
    """Get global Supabase manager instance"""
    return supabase_manager
