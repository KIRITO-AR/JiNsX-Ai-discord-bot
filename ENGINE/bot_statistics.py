# bot_statistics.py - Real-time bot statistics integration
import aiohttp
import asyncio
import json
import logging
import time
from typing import Dict, Any, Optional
from dataclasses import dataclass, asdict
import os

logger = logging.getLogger(__name__)

@dataclass
class BotStats:
    """Bot statistics data structure"""
    active_users: int = 0
    total_servers: int = 0
    uptime: float = 99.9
    commands_used: int = 0
    messages_processed: int = 0
    ai_requests: int = 0
    music_requests: int = 0
    last_updated: int = 0

    def to_dict(self) -> Dict[str, Any]:
        """Convert to dictionary for API requests"""
        return asdict(self)

class BotStatisticsManager:
    """Manages bot statistics and API communication"""
    
    def __init__(self, api_base_url: str = None, api_key: str = None):
        self.api_base_url = api_base_url or os.getenv('BOT_STATS_API_URL', 'http://localhost:3001')
        self.api_key = api_key or os.getenv('BOT_STATS_API_KEY', 'your-secret-api-key-here')
        self.stats = BotStats()
        self.session: Optional[aiohttp.ClientSession] = None
        self.bot_start_time = time.time()
        self.enabled = bool(api_base_url or os.getenv('BOT_STATS_API_URL'))
        
        if not self.enabled:
            logger.warning("Bot statistics disabled - no API URL configured")
        else:
            logger.info(f"Bot statistics enabled - API URL: {self.api_base_url}")

    async def initialize(self):
        """Initialize the statistics manager"""
        if not self.enabled:
            return
            
        self.session = aiohttp.ClientSession(
            headers={
                'Authorization': f'Bearer {self.api_key}',
                'Content-Type': 'application/json'
            },
            timeout=aiohttp.ClientTimeout(total=10)
        )
        logger.info("Bot statistics manager initialized")

    async def close(self):
        """Close the HTTP session"""
        if self.session:
            await self.session.close()

    def calculate_uptime(self) -> float:
        """Calculate bot uptime percentage"""
        current_time = time.time()
        uptime_seconds = current_time - self.bot_start_time
        uptime_hours = uptime_seconds / 3600
        
        # Simple uptime calculation - could be enhanced with downtime tracking
        if uptime_hours < 1:
            return 99.9
        else:
            # Assume 99.9% uptime for demonstration
            return min(99.9, 95 + (uptime_hours * 0.1))

    async def update_stats(self, **kwargs) -> bool:
        """Update bot statistics"""
        if not self.enabled or not self.session:
            return False

        try:
            # Update local stats
            for key, value in kwargs.items():
                if hasattr(self.stats, key):
                    setattr(self.stats, key, value)
            
            self.stats.uptime = self.calculate_uptime()
            self.stats.last_updated = int(time.time())

            # Send to API
            async with self.session.post(
                f'{self.api_base_url}/api/stats',
                json=self.stats.to_dict()
            ) as response:
                if response.status == 200:
                    logger.debug("Bot statistics updated successfully")
                    return True
                else:
                    logger.warning(f"Failed to update bot statistics: {response.status}")
                    return False

        except Exception as e:
            logger.error(f"Error updating bot statistics: {e}")
            return False

    async def increment_counter(self, counter_type: str, amount: int = 1) -> bool:
        """Increment a specific counter"""
        if not self.enabled or not self.session:
            return False

        try:
            # Update local stats
            if counter_type == 'users':
                self.stats.active_users += amount
            elif counter_type == 'servers':
                self.stats.total_servers += amount
            elif counter_type == 'commands':
                self.stats.commands_used += amount
            elif counter_type == 'messages':
                self.stats.messages_processed += amount
            elif counter_type == 'ai_requests':
                self.stats.ai_requests += amount
            elif counter_type == 'music_requests':
                self.stats.music_requests += amount
            else:
                logger.warning(f"Unknown counter type: {counter_type}")
                return False

            self.stats.last_updated = int(time.time())

            # Send to API
            async with self.session.post(
                f'{self.api_base_url}/api/stats/increment',
                json={'type': counter_type, 'amount': amount}
            ) as response:
                if response.status == 200:
                    logger.debug(f"Incremented {counter_type} by {amount}")
                    return True
                else:
                    logger.warning(f"Failed to increment {counter_type}: {response.status}")
                    return False

        except Exception as e:
            logger.error(f"Error incrementing {counter_type}: {e}")
            return False

    async def sync_with_bot(self, bot) -> bool:
        """Sync statistics with current bot state"""
        if not self.enabled:
            return False

        try:
            current_stats = {
                'active_users': len(bot.users),
                'total_servers': len(bot.guilds),
                'uptime': self.calculate_uptime()
            }
            
            return await self.update_stats(**current_stats)
        except Exception as e:
            logger.error(f"Error syncing bot statistics: {e}")
            return False

    def get_local_stats(self) -> Dict[str, Any]:
        """Get current local statistics"""
        return self.stats.to_dict()

    async def start_periodic_sync(self, bot, interval: int = 60):
        """Start periodic statistics synchronization"""
        if not self.enabled:
            return

        async def periodic_sync():
            while True:
                try:
                    await asyncio.sleep(interval)
                    await self.sync_with_bot(bot)
                except Exception as e:
                    logger.error(f"Error in periodic sync: {e}")

        asyncio.create_task(periodic_sync())
        logger.info(f"Started periodic statistics sync (interval: {interval}s)")

# Global statistics manager instance
stats_manager: Optional[BotStatisticsManager] = None

def initialize_stats_manager(api_base_url: str = None, api_key: str = None) -> BotStatisticsManager:
    """Initialize the global statistics manager"""
    global stats_manager
    stats_manager = BotStatisticsManager(api_base_url, api_key)
    return stats_manager

def get_stats_manager() -> Optional[BotStatisticsManager]:
    """Get the global statistics manager"""
    return stats_manager

# Convenience functions for easy integration
async def track_command_usage():
    """Track command usage"""
    if stats_manager:
        await stats_manager.increment_counter('commands')

async def track_message_processed():
    """Track message processing"""
    if stats_manager:
        await stats_manager.increment_counter('messages')

async def track_ai_request():
    """Track AI request usage"""
    if stats_manager:
        await stats_manager.increment_counter('ai_requests')

async def track_music_request():
    """Track music request usage"""
    if stats_manager:
        await stats_manager.increment_counter('music_requests')

async def track_server_join():
    """Track server join"""
    if stats_manager:
        await stats_manager.increment_counter('servers', 1)

async def track_server_leave():
    """Track server leave"""
    if stats_manager:
        await stats_manager.increment_counter('servers', -1)

async def update_bot_stats(**kwargs):
    """Update bot statistics"""
    if stats_manager:
        await stats_manager.update_stats(**kwargs)

async def sync_bot_stats(bot):
    """Sync statistics with current bot state"""
    if stats_manager:
        await stats_manager.sync_with_bot(bot)
