"""
Rate Limiting Handler for Discord API
Provides utilities to handle Discord API rate limits with exponential backoff.
"""

import asyncio
import logging
import time
from typing import Optional, Callable, Any
import discord

logger = logging.getLogger(__name__)

class RateLimitHandler:
    """Handles Discord API rate limiting with exponential backoff."""
    
    def __init__(self, max_retries: int = 3, base_delay: float = 1.0, max_delay: float = 60.0):
        self.max_retries = max_retries
        self.base_delay = base_delay
        self.max_delay = max_delay
        self._retry_counts = {}  # Track retry counts per operation type
    
    async def safe_edit_message(self, message: discord.Message, **kwargs) -> bool:
        """
        Safely edit a message with rate limit handling.
        
        Args:
            message: Discord message to edit
            **kwargs: Arguments to pass to message.edit()
            
        Returns:
            bool: True if successful, False otherwise
        """
        return await self._safe_discord_operation(
            operation=message.edit,
            operation_name="edit_message",
            **kwargs
        )
    
    async def safe_send_message(self, channel: discord.TextChannel, **kwargs) -> Optional[discord.Message]:
        """
        Safely send a message with rate limit handling.
        
        Args:
            channel: Discord channel to send to
            **kwargs: Arguments to pass to channel.send()
            
        Returns:
            discord.Message: Sent message if successful, None otherwise
        """
        return await self._safe_discord_operation(
            operation=channel.send,
            operation_name="send_message",
            **kwargs
        )
    
    async def safe_reply_message(self, message: discord.Message, **kwargs) -> Optional[discord.Message]:
        """
        Safely reply to a message with rate limit handling.
        
        Args:
            message: Discord message to reply to
            **kwargs: Arguments to pass to message.reply()
            
        Returns:
            discord.Message: Reply message if successful, None otherwise
        """
        return await self._safe_discord_operation(
            operation=message.reply,
            operation_name="reply_message",
            **kwargs
        )
    
    async def safe_delete_message(self, message: discord.Message) -> bool:
        """
        Safely delete a message with rate limit handling.
        
        Args:
            message: Discord message to delete
            
        Returns:
            bool: True if successful, False otherwise
        """
        return await self._safe_discord_operation(
            operation=message.delete,
            operation_name="delete_message"
        )
    
    async def _safe_discord_operation(self, operation: Callable, operation_name: str, **kwargs) -> Any:
        """
        Execute a Discord API operation with rate limit handling.
        
        Args:
            operation: The Discord API operation to execute
            operation_name: Name of operation for logging
            **kwargs: Arguments to pass to the operation
            
        Returns:
            Result of operation or None/False on failure
        """
        retry_count = 0
        
        while retry_count <= self.max_retries:
            try:
                result = await operation(**kwargs)
                
                # Reset retry count on success
                if operation_name in self._retry_counts:
                    del self._retry_counts[operation_name]
                
                return result
                
            except discord.HTTPException as e:
                if e.status == 429:  # Rate limited
                    retry_after = getattr(e, 'retry_after', None)
                    if retry_after is None:
                        # Extract retry_after from response if available
                        retry_after = self._extract_retry_after(e)
                    
                    if retry_after is None:
                        # Calculate exponential backoff
                        retry_after = min(
                            self.base_delay * (2 ** retry_count),
                            self.max_delay
                        )
                    
                    logger.warning(
                        f"Rate limited on {operation_name}. "
                        f"Retrying in {retry_after:.2f}s (attempt {retry_count + 1}/{self.max_retries + 1})"
                    )
                    
                    await asyncio.sleep(retry_after)
                    retry_count += 1
                    self._retry_counts[operation_name] = retry_count
                    continue
                    
                elif e.status in [403, 404]:  # Permission/Not Found errors
                    logger.warning(f"Permission/NotFound error on {operation_name}: {e}")
                    return None if "send" in operation_name or "reply" in operation_name else False
                    
                else:
                    logger.error(f"HTTP error on {operation_name}: {e}")
                    return None if "send" in operation_name or "reply" in operation_name else False
                    
            except discord.Forbidden:
                logger.warning(f"Forbidden error on {operation_name} - missing permissions")
                return None if "send" in operation_name or "reply" in operation_name else False
                
            except discord.NotFound:
                logger.warning(f"NotFound error on {operation_name} - message/channel not found")
                return None if "send" in operation_name or "reply" in operation_name else False
                
            except Exception as e:
                logger.error(f"Unexpected error on {operation_name}: {e}")
                return None if "send" in operation_name or "reply" in operation_name else False
        
        logger.error(f"Max retries exceeded for {operation_name}")
        return None if "send" in operation_name or "reply" in operation_name else False
    
    def _extract_retry_after(self, exception: discord.HTTPException) -> Optional[float]:
        """
        Extract retry_after from HTTP exception response.
        
        Args:
            exception: Discord HTTP exception
            
        Returns:
            float: Retry after time in seconds, or None if not found
        """
        try:
            if hasattr(exception, 'response') and exception.response:
                response = exception.response
                if hasattr(response, 'headers'):
                    retry_after_header = response.headers.get('Retry-After')
                    if retry_after_header:
                        return float(retry_after_header)
                        
                # Try to extract from response text
                if hasattr(response, 'text'):
                    import json
                    try:
                        data = json.loads(response.text)
                        if 'retry_after' in data:
                            return float(data['retry_after'])
                    except (json.JSONDecodeError, ValueError, KeyError):
                        pass
        except Exception as e:
            logger.debug(f"Could not extract retry_after: {e}")
        
        return None
    
    def get_retry_stats(self) -> dict:
        """Get current retry statistics."""
        return self._retry_counts.copy()
    
    def reset_retry_stats(self):
        """Reset retry statistics."""
        self._retry_counts.clear()

# Global rate limit handler instance
_global_rate_limit_handler = RateLimitHandler()

# Convenience functions for global handler
async def safe_edit_message(message: discord.Message, **kwargs) -> bool:
    """Global convenience function for safe message editing."""
    return await _global_rate_limit_handler.safe_edit_message(message, **kwargs)

async def safe_send_message(channel: discord.TextChannel, **kwargs) -> Optional[discord.Message]:
    """Global convenience function for safe message sending."""
    return await _global_rate_limit_handler.safe_send_message(channel, **kwargs)

async def safe_reply_message(message: discord.Message, **kwargs) -> Optional[discord.Message]:
    """Global convenience function for safe message replying."""
    return await _global_rate_limit_handler.safe_reply_message(message, **kwargs)

async def safe_delete_message(message: discord.Message) -> bool:
    """Global convenience function for safe message deletion."""
    return await _global_rate_limit_handler.safe_delete_message(message)

def get_rate_limit_stats() -> dict:
    """Get global rate limit statistics."""
    return _global_rate_limit_handler.get_retry_stats()

def reset_rate_limit_stats():
    """Reset global rate limit statistics."""
    _global_rate_limit_handler.reset_retry_stats()
