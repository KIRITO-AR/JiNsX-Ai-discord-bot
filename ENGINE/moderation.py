# moderation_logic.py
# This file now contains an advanced pattern to catch more types of suspicious links.

import discord
import re
import json
import os
import logging

# --- JSON Memory Setup ---
WARNINGS_FILE = 'warnings.json'
logger = logging.getLogger(__name__)

def load_warnings():
    """Loads the warnings data from the JSON file."""
    if os.path.exists(WARNINGS_FILE):
        with open(WARNINGS_FILE, 'r') as f:
            return json.load(f)
    return {}

def save_warnings(data):
    """Saves the warnings data to the JSON file."""
    with open(WARNINGS_FILE, 'w') as f:
        json.dump(data, f, indent=4)

# Pattern 1: Looks for suspicious top-level domains (TLDs).
suspicious_tld_pattern = re.compile(
    r'https?://(?:[a-zA-Z0-9-]+\.)*(?:xyz|top|club|site|online|stream|download|win|bid|steamcommunity.com/gift|party|loan|date|is|gay)'
)

# Detect URL-like strings even without scheme (e.g., domain.com/path)
url_like_pattern = re.compile(
    r'(?:(?:https?://)?(?:www\.)?[a-z0-9.-]+\.[a-z]{2,})(?:/\S*)?',
    re.IGNORECASE
)

# Targeted pattern for common Steam gift/activation scams (scheme optional)
steam_gift_activation_pattern = re.compile(
    r'(?:https?://)?(?:www\.)?steamcommunity\.com/\s*gift/\s*activation',
    re.IGNORECASE
)

# Broader Steam gift link pattern (captures steamcommunity.com/gift/<anything>)
steam_gift_pattern = re.compile(
    r'(?:https?://)?(?:www\.)?steamcommunity\.com/\s*gift(?:/[\w-]+)?',
    re.IGNORECASE
)

# Pattern 2: Looks for common scam keywords and patterns inside the URL path.
suspicious_keyword_pattern = re.compile(
    r'(gift|free|nitro|steam|activation|redeem|airdrop)',
    re.IGNORECASE  # This makes the search case-insensitive
)

async def check_for_suspicious_links(message: discord.Message) -> bool:
    """
    Checks a message for suspicious links using multiple patterns.
    Returns True if a suspicious link is found, False otherwise.
    """
    # Check if the message content matches either of the patterns.
    content = message.content or ""
    
    # Debug logging for message analysis
    logger.info(f"🔍 MODERATION CHECK: Analyzing message from {message.author.name}")
    logger.info(f"   Content: {repr(content[:200])}")
    logger.info(f"   Guild: {message.guild.name if message.guild else 'DM'}")

    has_suspicious_tld = suspicious_tld_pattern.search(content) is not None
    has_url_like = url_like_pattern.search(content) is not None
    has_suspicious_keywords = suspicious_keyword_pattern.search(content) is not None
    is_steam_gift_activation = steam_gift_activation_pattern.search(content.replace(" ", "")) is not None
    is_steam_gift_link = steam_gift_pattern.search(content.replace(" ", "")) is not None
    
    # Better @everyone detection - check multiple ways
    mentions_everyone = (
        getattr(message, 'mention_everyone', False) or  # Discord.py property
        '@everyone' in content or                       # Text contains @everyone
        '@here' in content                             # Text contains @here
    )

    # Debug pattern matching
    logger.info(f"   Pattern results: tld={has_suspicious_tld}, url={has_url_like}, keywords={has_suspicious_keywords}")
    logger.info(f"   Steam patterns: activation={is_steam_gift_activation}, gift={is_steam_gift_link}")
    logger.info(f"   Mass mention: {mentions_everyone} (property={getattr(message, 'mention_everyone', False)}, text={'@everyone' in content or '@here' in content})")

    # Mark suspicious if:
    # 1) Known scam domain/TLD with scheme, or
    # 2) Specific Steam gift/activation pattern (scheme optional), or
    # 3) Message contains a URL-like string AND suspicious keywords
    base_suspicious = has_suspicious_tld or is_steam_gift_activation or (has_url_like and has_suspicious_keywords)

    # Extra rule: mass-mention (@everyone/@here) combined with any suspicious link pattern
    is_mass_mention_suspicious = mentions_everyone and (
        is_steam_gift_link or is_steam_gift_activation or has_suspicious_tld or (has_url_like and has_suspicious_keywords)
    )

    is_suspicious = base_suspicious or is_mass_mention_suspicious
    
    logger.info(f"   Suspicious assessment: base={base_suspicious}, mass_mention={is_mass_mention_suspicious}, final={is_suspicious}")

    if is_suspicious:
        logger.warning(f"🚨 SUSPICIOUS MESSAGE DETECTED from {message.author.name}!")
        try:
            # Check bot permissions before attempting deletion
            if message.guild:
                bot_member = message.guild.get_member(message.guild.me.id)
                if bot_member:
                    permissions = message.channel.permissions_for(bot_member)
                    logger.info(f"   Bot permissions: manage_messages={permissions.manage_messages}")
                    
                    if not permissions.manage_messages:
                        logger.error("❌ BOT LACKS MANAGE_MESSAGES PERMISSION - Cannot delete suspicious message!")
                        # Still try to warn even if we can't delete
                        warning_embed = discord.Embed(
                            title="⚠️ Suspicious Link Detected!",
                            description=f"{message.author.mention}, your message contains a potentially harmful link. Please remove it immediately.",
                            color=discord.Color.red()
                        )
                        await message.channel.send(embed=warning_embed, delete_after=15)
                        return True
            
            logger.info("🗑️ Attempting to delete suspicious message...")
            await message.delete()
            logger.info("✅ Suspicious message deleted successfully!")
            
            warning_embed = discord.Embed(
                title="⚠️ Suspicious Link Detected!",
                description=f"{message.author.mention}, your message contained a potentially harmful link and has been deleted.",
                color=discord.Color.red()
            )
            await message.channel.send(embed=warning_embed, delete_after=15)
            logger.info(
                "✅ Deleted suspicious message in guild=%s channel=%s author=%s | reasons: tld=%s steam_activation=%s steam_gift=%s url=%s keywords=%s everyone=%s",
                getattr(message.guild, 'id', None), getattr(message.channel, 'id', None), getattr(message.author, 'id', None),
                has_suspicious_tld, is_steam_gift_activation, is_steam_gift_link, has_url_like, has_suspicious_keywords, mentions_everyone
            )
            return True  # Indicates that the message was handled and deleted
        except discord.Forbidden as e:
            logger.error(f"❌ FORBIDDEN: Could not delete message from {message.author} - Missing Permissions: {e}")
            return True # Still handled, even if deletion failed
        except discord.NotFound as e:
            logger.warning(f"⚠️ Message already deleted or not found: {e}")
            return True # Message is gone anyway
        except Exception as e:
            logger.error(f"❌ An error occurred during moderation: {e}", exc_info=True)
            return True # Still handled
            
    logger.info("✅ Message passed moderation checks")
    return False # No suspicious link found
