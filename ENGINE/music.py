# music_commands.py - WITH DEDICATED /next COMMAND
import discord
from discord import app_commands
import asyncio
import yt_dlp
import time
import logging
import requests # Added for lyrics fetching
import re # Added for cleaning song titles
import base64 # For Spotify API authentication
import json # For loading config.json
import urllib.parse
from discord.ui import View, button, Button
from typing import Optional, Dict, Any, List

# Import rate limiting handler
from rate_limit_handler import safe_edit_message, safe_send_message

# Set up logging for music commands
logger = logging.getLogger(__name__)

# Log yt-dlp version for debugging
try:
    import yt_dlp
    logger.info(f"✅ yt-dlp version: {yt_dlp.version.__version__}")
except Exception as e:
    logger.error(f"❌ Failed to get yt-dlp version: {e}")

# --- Spotify API Setup ---
# Load Spotify credentials from config.json
try:
    with open('config.json', 'r') as f:
        config = json.load(f)
    SPOTIFY_CLIENT_ID = config.get('spotify_client_id')
    SPOTIFY_CLIENT_SECRET = config.get('spotify_client_secret')
    if not SPOTIFY_CLIENT_ID or not SPOTIFY_CLIENT_SECRET:
        logger.warning("⚠️ Spotify credentials not found in config.json. Spotify integration will be disabled.")
        SPOTIFY_CLIENT_ID = None
        SPOTIFY_CLIENT_SECRET = None
    else:
        logger.info("✅ Spotify credentials loaded from config.json")
except FileNotFoundError:
    logger.warning("⚠️ config.json not found. Spotify integration will be disabled.")
    SPOTIFY_CLIENT_ID = None
    SPOTIFY_CLIENT_SECRET = None
except Exception as e:
    logger.error(f"❌ Error loading Spotify credentials from config.json: {e}")
    SPOTIFY_CLIENT_ID = None
    SPOTIFY_CLIENT_SECRET = None

SPOTIFY_TOKEN = None
SPOTIFY_TOKEN_EXPIRY = 0

def get_spotify_token():
    """Get Spotify access token using client credentials flow."""
    global SPOTIFY_TOKEN, SPOTIFY_TOKEN_EXPIRY
    
    # Check if credentials are available
    if not SPOTIFY_CLIENT_ID or not SPOTIFY_CLIENT_SECRET:
        logger.warning("⚠️ Spotify credentials not available")
        return None
    
    # Check if current token is still valid
    if SPOTIFY_TOKEN and time.time() < SPOTIFY_TOKEN_EXPIRY:
        return SPOTIFY_TOKEN
    
    # Get new token
    auth_url = "https://accounts.spotify.com/api/token"
    auth_header = base64.b64encode(f"{SPOTIFY_CLIENT_ID}:{SPOTIFY_CLIENT_SECRET}".encode()).decode()
    
    headers = {
        "Authorization": f"Basic {auth_header}",
        "Content-Type": "application/x-www-form-urlencoded"
    }
    
    data = {"grant_type": "client_credentials"}
    
    try:
        response = requests.post(auth_url, headers=headers, data=data, timeout=10)
        response.raise_for_status()
        token_data = response.json()
        
        SPOTIFY_TOKEN = token_data["access_token"]
        SPOTIFY_TOKEN_EXPIRY = time.time() + token_data["expires_in"] - 60  # Expire 1 minute early
        
        logger.info("✅ Spotify token refreshed successfully")
        return SPOTIFY_TOKEN
    except Exception as e:
        logger.error(f"❌ Failed to get Spotify token: {e}")
        return None

def simple_youtube_search(query):
    """Simple YouTube search fallback when yt-dlp fails"""
    try:
        # Clean the query for URL encoding
        clean_query = re.sub(r'[^\w\s\-]', ' ', query)
        clean_query = ' '.join(clean_query.split())
        
        # Try multiple search approaches
        search_urls = [
            f"https://www.youtube.com/results?search_query={urllib.parse.quote_plus(clean_query)}",
            f"https://m.youtube.com/results?search_query={urllib.parse.quote_plus(clean_query)}",  # Mobile version
        ]
        
        headers_list = [
            {
                'User-Agent': 'Mozilla/5.0 (iPhone; CPU iPhone OS 17_0 like Mac OS X) AppleWebKit/605.1.15 (KHTML, like Gecko) Version/17.0 Mobile/15E148 Safari/604.1',
                'Accept': 'text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8',
                'Accept-Language': 'en-US,en;q=0.5',
                'Accept-Encoding': 'gzip, deflate',
                'DNT': '1',
                'Connection': 'keep-alive',
                'Upgrade-Insecure-Requests': '1',
            },
            {
                'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36',
                'Accept': 'text/html,application/xhtml+xml,application/xml;q=0.9,image/webp,*/*;q=0.8',
                'Accept-Language': 'en-US,en;q=0.9',
            }
        ]
        
        for search_url in search_urls:
            for headers in headers_list:
                try:
                    response = requests.get(search_url, headers=headers, timeout=10)
                    if response.status_code == 200:
                        # Look for video IDs in the response
                        video_id_matches = re.findall(r'"videoId":"([a-zA-Z0-9_-]{11})"', response.text)
                        if video_id_matches:
                            video_id = video_id_matches[0]
                            return f"https://www.youtube.com/watch?v={video_id}"
                except Exception as req_e:
                    logger.debug(f"Search request failed: {req_e}")
                    continue
        
        return None
    except Exception as e:
        logger.debug(f"Simple YouTube search failed: {e}")
        return None

def search_spotify(query: str, limit: int = 1):
    """Search Spotify for tracks and return the best match."""
    token = get_spotify_token()
    if not token:
        logger.warning("⚠️ No Spotify token available, skipping Spotify search")
        return None
    
    search_url = "https://api.spotify.com/v1/search"
    headers = {"Authorization": f"Bearer {token}"}
    params = {
        "q": query,
        "type": "track",
        "limit": limit,
        "market": "US"  # Add market parameter for better results
    }
    
    try:
        response = requests.get(search_url, headers=headers, params=params, timeout=10)
        response.raise_for_status()
        data = response.json()
        
        if data["tracks"]["items"]:
            track = data["tracks"]["items"][0]
            # Clean up the search query to avoid special characters
            artist = track["artists"][0]["name"]
            name = track["name"]
            search_query = f"{artist} - {name}"
            
            logger.info(f"🎵 Spotify found: {search_query}")
            return {
                "name": name,
                "artist": artist,
                "search_query": search_query,
                "spotify_id": track["id"],
                "duration_ms": track["duration_ms"]
            }
        else:
            logger.info(f"🔍 No Spotify results found for: {query}")
            return None
    except requests.exceptions.RequestException as e:
        logger.error(f"❌ Spotify API request failed: {e}")
        return None
    except Exception as e:
        logger.error(f"❌ Spotify search failed: {e}")
        return None

# --- YouTube DL and FFmpeg Setup ---
yt_dlp.utils.bug_reports_message = lambda *args, **kwargs: '' # Corrected lambda
# Multiple configurations for different fallback strategies
ytdl_configs = {
    'ios_primary': {
        'format': 'bestaudio[ext=webm]/bestaudio[ext=m4a]/bestaudio/best',
        'outtmpl': '%(extractor)s-%(id)s-%(title)s.%(ext)s',
        'restrictfilenames': True,
        'noplaylist': True,
        'nocheckcertificate': True,
        'ignoreerrors': False,
        'logtostderr': False,
        'quiet': True,
        'no_warnings': True,
        'default_search': 'ytsearch1',
        'extract_flat': False,
        'skip_unavailable_fragments': True,
        'extractor_args': {
            'youtube': {
                'player_client': ['ios'],
                'player_skip': ['webpage'],
                'use_oauth': False,
            }
        },
        'http_headers': {
            'User-Agent': 'com.google.ios.youtube/19.29.1 (iPhone16,2; U; CPU iOS 17_5_1 like Mac OS X;)',
            'X-Youtube-Client-Name': '5',
            'X-Youtube-Client-Version': '19.29.1',
        },
        'sleep_interval_requests': 1,
        'max_sleep_interval_requests': 3,
    },
    'android_fallback': {
        'format': 'bestaudio[ext=webm]/bestaudio[ext=m4a]/bestaudio/best',
        'outtmpl': '%(extractor)s-%(id)s-%(title)s.%(ext)s',
        'restrictfilenames': True,
        'noplaylist': True,
        'nocheckcertificate': True,
        'ignoreerrors': False,
        'logtostderr': False,
        'quiet': True,
        'no_warnings': True,
        'default_search': 'ytsearch1',
        'extract_flat': False,
        'skip_unavailable_fragments': True,
        'extractor_args': {
            'youtube': {
                'player_client': ['android'],
                'player_skip': ['webpage'],
                'use_oauth': False,
            }
        },
        'http_headers': {
            'User-Agent': 'com.google.android.youtube/19.29.37 (Linux; U; Android 13; SM-S901U Build/TP1A.220624.014) gzip',
            'X-Youtube-Client-Name': '3',
            'X-Youtube-Client-Version': '19.29.37',
        },
        'sleep_interval_requests': 1.5,
        'max_sleep_interval_requests': 4,
    },
    'web_fallback': {
        'format': 'bestaudio[ext=webm]/bestaudio[ext=m4a]/bestaudio/best',
        'outtmpl': '%(extractor)s-%(id)s-%(title)s.%(ext)s',
        'restrictfilenames': True,
        'noplaylist': True,
        'nocheckcertificate': True,
        'ignoreerrors': False,
        'logtostderr': False,
        'quiet': True,
        'no_warnings': True,
        'default_search': 'ytsearch1',
        'extract_flat': False,
        'skip_unavailable_fragments': True,
        'extractor_args': {
            'youtube': {
                'player_client': ['web'],
                'player_skip': ['webpage'],
                'use_oauth': False,
            }
        },
        'http_headers': {
            'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36',
            'Accept': 'text/html,application/xhtml+xml,application/xml;q=0.9,image/webp,*/*;q=0.8',
            'Accept-Language': 'en-US,en;q=0.5',
            'DNT': '1',
            'Connection': 'keep-alive',
            'Upgrade-Insecure-Requests': '1',
        },
        'sleep_interval_requests': 2,
        'max_sleep_interval_requests': 5,
    }
}

# Enhanced primary config with anti-bot measures
ytdl_format_options = {
    'format': 'bestaudio[ext=webm]/bestaudio[ext=m4a]/bestaudio/best',
    'outtmpl': '%(extractor)s-%(id)s-%(title)s.%(ext)s',
    'restrictfilenames': True,
    'noplaylist': True,
    'nocheckcertificate': True,
    'ignoreerrors': False,
    'logtostderr': False,
    'quiet': True,
    'no_warnings': True,
    'default_search': 'ytsearch1',
    'extract_flat': False,
    'skip_unavailable_fragments': True,
    'extractor_args': {
        'youtube': {
            'player_client': ['ios', 'android_embedded'],
            'player_skip': ['webpage', 'configs'],
            'use_oauth': False,
            'lang': ['en'],
            'region': 'US',
        }
    },
    'http_headers': {
        'User-Agent': 'com.google.ios.youtube/19.29.1 (iPhone16,2; U; CPU iOS 17_5_1 like Mac OS X;)',
        'X-Youtube-Client-Name': '5',
        'X-Youtube-Client-Version': '19.29.1',
        'Accept': '*/*',
        'Accept-Language': 'en-US,en;q=0.9',
        'Accept-Encoding': 'gzip, deflate, br',
    },
    'sleep_interval_requests': 0.5,
    'max_sleep_interval_requests': 2,
    'extractor_retries': 2,
    'fragment_retries': 2,
    'retries': 3,
    'socket_timeout': 10,
    # Anti-bot measures
    'age_limit': None,
    'writesubtitles': False,
    'writeautomaticsub': False,
    'cachedir': False,
    'no_cache': True,
    # Use cookies to bypass bot detection
    'cookiefile': 'cookies.txt',
    'cookiesfrombrowser': None,
}

ffmpeg_options = {
    'before_options': '-reconnect 1 -reconnect_streamed 1 -reconnect_delay_max 5',
    'options': '-vn'
}

ytdl = yt_dlp.YoutubeDL(ytdl_format_options)

# Simple cache for recent searches to avoid re-processing
_search_cache = {}
_cache_max_size = 50
_cache_last_cleanup = time.time()
_cache_cleanup_interval = 3600  # Clean up every hour

def clear_music_cache():
    """Clear the music search cache to free memory."""
    global _search_cache
    _search_cache.clear()
    logger.info("Music search cache cleared")

def auto_cleanup_cache():
    """Automatically clean up cache based on time and memory usage."""
    global _search_cache, _cache_last_cleanup
    
    current_time = time.time()
    
    # Clean up every hour or if cache is getting too large
    if (current_time - _cache_last_cleanup > _cache_cleanup_interval or
        len(_search_cache) > _cache_max_size * 0.8):
        
        # Remove oldest entries if cache is getting full
        if len(_search_cache) > _cache_max_size * 0.7:
            items_to_remove = len(_search_cache) - int(_cache_max_size * 0.5)
            for _ in range(items_to_remove):
                if _search_cache:
                    oldest_key = next(iter(_search_cache))
                    del _search_cache[oldest_key]
            logger.info(f"Auto-cleanup: Removed {items_to_remove} old cache entries")
        
        _cache_last_cleanup = current_time

def get_cache_stats():
    """Get cache statistics for debugging."""
    return {
        'size': len(_search_cache),
        'max_size': _cache_max_size,
        'keys': list(_search_cache.keys())[:10]  # First 10 keys for debugging
    }

class YTDLSource(discord.PCMVolumeTransformer):
    def __init__(self, source, *, data, volume=0.5):
        super().__init__(source, volume)
        self.data = data
        self.title = data.get('title')
        self.url = data.get('webpage_url')
        self.duration = data.get('duration')
        self.artist = data.get('artist') or data.get('uploader') # Store artist info

    @classmethod
    async def from_url(cls, url, *, loop=None, stream=False):
        loop = loop or asyncio.get_event_loop()

        # Auto-cleanup cache before processing
        auto_cleanup_cache()

        # Check cache first
        cache_key = f"{url}_{stream}"
        if cache_key in _search_cache:
            cached_data = _search_cache[cache_key]
            logger.debug(f"Using cached data for {url}")
            filename = cached_data['url'] if stream else ytdl.prepare_filename(cached_data)
            return cls(discord.FFmpegPCMAudio(filename, **ffmpeg_options), data=cached_data)

        def extract_info():
            # Clean and validate the URL
            clean_url = url.strip()
            
            # Check for malformed URLs that might cause DNS issues
            if clean_url and not clean_url.startswith(('http://', 'https://', 'www.')):
                # It's a search query, ensure it's properly formatted
                clean_url = clean_url.replace('\n', ' ').replace('\r', ' ')
                # Remove any potentially problematic characters
                import re
                clean_url = re.sub(r'[^\w\s\-\.\(\)\[\]\'\"]+', ' ', clean_url)
                clean_url = ' '.join(clean_url.split())  # Normalize whitespace
            
            spotify_result = None
            try:
                # If it's not a URL, prioritize simple YouTube search first
                if not clean_url.startswith(('http://', 'https://', 'www.')):
                    # Try Spotify search for song metadata
                    spotify_result = search_spotify(clean_url)
                    if spotify_result:
                        search_query = spotify_result['search_query']
                        title = spotify_result['name']
                        artist = spotify_result['artist']
                        logger.info(f"🎵 Spotify found: {search_query}")
                        
                        # PRIORITY: Simple YouTube search with android_embedded (most reliable)
                        logger.info("🚀 Trying simple YouTube search first (priority method)...")
                        simple_url = simple_youtube_search(f"{artist} {title}")
                        if simple_url:
                            try:
                                logger.info(f"🔄 Using android_embedded extraction (fastest & most reliable)...")
                                android_config = {
                                    'format': 'bestaudio/best',
                                    'quiet': True,
                                    'no_warnings': True,
                                    'ignoreerrors': True,
                                    'cookiefile': 'cookies.txt',
                                    'extractor_args': {
                                        'youtube': {
                                            'player_client': ['android_embedded'],
                                            'player_skip': ['webpage', 'configs'],
                                        }
                                    },
                                    'http_headers': {
                                        'User-Agent': 'com.google.android.youtube/17.31.35 (Linux; U; Android 11) gzip',
                                        'X-Youtube-Client-Name': '55',
                                        'X-Youtube-Client-Version': '17.31.35',
                                    }
                                }
                                android_ytdl = yt_dlp.YoutubeDL(android_config)
                                result = android_ytdl.extract_info(simple_url, download=not stream)
                                logger.info(f"✅ Simple search + android_embedded successful!")
                                return result
                            except Exception as android_e:
                                logger.debug(f"Simple search android_embedded failed: {android_e}")
                        
                        # FALLBACK: Only if simple search fails, try yt-dlp searches
                        logger.info("🔄 Simple search failed, falling back to yt-dlp searches...")
                        search_strategies = [
                            f"ytsearch1:{search_query}",  # Full Spotify query
                            f"ytsearch1:{artist} {title}",  # Artist + Title  
                            f"ytsearch1:{title} {artist}",  # Title + Artist (reversed)
                            f"ytsearch1:{title}",  # Just title
                            f"ytsearch1:{title} official",  # Title + "official"
                            f"ytsearch1:{clean_url}"  # Original user query
                        ]
                        
                        for search_strategy in search_strategies:
                            try:
                                logger.info(f"🔍 Fallback yt-dlp search: {search_strategy}")
                                result = ytdl.extract_info(search_strategy, download=not stream)
                                if result and 'entries' in result and result['entries']:
                                    logger.info(f"✅ Fallback search successful: {search_strategy}")
                                    return result
                                elif result and 'entries' not in result:
                                    logger.info(f"✅ Fallback direct match: {search_strategy}")
                                    return result
                                else:
                                    logger.debug(f"Fallback search {search_strategy} returned empty results")
                                    continue
                            except Exception as search_e:
                                logger.debug(f"Fallback search strategy failed: {search_strategy} - {search_e}")
                                continue
                        
                        # If all fallbacks fail, try additional extraction strategies
                            extraction_strategies = [
                                {
                                    'name': 'android_embedded',
                                    'config': {
                                        'format': 'bestaudio/best',
                                        'quiet': True,
                                        'no_warnings': True,
                                        'ignoreerrors': True,
                                        'extractor_args': {
                                            'youtube': {
                                                'player_client': ['android_embedded'],
                                                'player_skip': ['webpage', 'configs'],
                                            }
                                        },
                                        'http_headers': {
                                            'User-Agent': 'com.google.android.youtube/17.31.35 (Linux; U; Android 11) gzip',
                                            'X-Youtube-Client-Name': '55',
                                            'X-Youtube-Client-Version': '17.31.35',
                                        }
                                    }
                                },
                                {
                                    'name': 'ios_music',
                                    'config': {
                                        'format': 'bestaudio/best',
                                        'quiet': True,
                                        'no_warnings': True,
                                        'ignoreerrors': True,
                                        'extractor_args': {
                                            'youtube': {
                                                'player_client': ['ios'],
                                                'player_skip': ['webpage'],
                                            }
                                        },
                                        'http_headers': {
                                            'User-Agent': 'com.google.ios.youtubemusic/5.21 (iPhone14,3; U; CPU iOS 15_6 like Mac OS X)',
                                            'X-Youtube-Client-Name': '26',
                                            'X-Youtube-Client-Version': '5.21',
                                        }
                                    }
                                },
                                {
                                    'name': 'tv_embedded',
                                    'config': {
                                        'format': 'bestaudio/best',
                                        'quiet': True,
                                        'no_warnings': True,
                                        'ignoreerrors': True,
                                        'extractor_args': {
                                            'youtube': {
                                                'player_client': ['tv_embedded'],
                                                'player_skip': ['webpage'],
                                            }
                                        }
                                    }
                                },
                                {
                                    'name': 'minimal',
                                    'config': {
                                        'format': 'worst',
                                        'quiet': True,
                                        'no_warnings': True,
                                        'ignoreerrors': True,
                                        'no_check_certificate': True,
                                    }
                                }
                            ]
                            
                            for strategy in extraction_strategies:
                                try:
                                    logger.info(f"🔄 Trying {strategy['name']} extraction...")
                                    strategy_ytdl = yt_dlp.YoutubeDL(strategy['config'])
                                    result = strategy_ytdl.extract_info(simple_url, download=not stream)
                                    logger.info(f"✅ {strategy['name']} extraction successful!")
                                    return result
                                except Exception as strategy_e:
                                    logger.debug(f"{strategy['name']} extraction failed: {strategy_e}")
                                    continue
                            
                            logger.error("All extraction strategies failed for found video")
                        
                        # If all search strategies fail, try with format fallbacks
                        raise Exception("All search strategies failed")
                    else:
                        # No Spotify result, try simple YouTube search first
                        logger.info("🚀 No Spotify match - trying simple YouTube search first...")
                        simple_url = simple_youtube_search(clean_url)
                        if simple_url:
                            try:
                                logger.info(f"🔄 Using android_embedded for direct search...")
                                android_config = {
                                    'format': 'bestaudio/best',
                                    'quiet': True,
                                    'no_warnings': True,
                                    'ignoreerrors': True,
                                    'cookiefile': 'cookies.txt',
                                    'extractor_args': {
                                        'youtube': {
                                            'player_client': ['android_embedded'],
                                            'player_skip': ['webpage', 'configs'],
                                        }
                                    },
                                    'http_headers': {
                                        'User-Agent': 'com.google.android.youtube/17.31.35 (Linux; U; Android 11) gzip',
                                        'X-Youtube-Client-Name': '55',
                                        'X-Youtube-Client-Version': '17.31.35',
                                    }
                                }
                                android_ytdl = yt_dlp.YoutubeDL(android_config)
                                result = android_ytdl.extract_info(simple_url, download=not stream)
                                logger.info(f"✅ Direct simple search successful!")
                                return result
                            except Exception as simple_e:
                                logger.debug(f"Direct simple search failed: {simple_e}")
                        
                        # Fallback to yt-dlp direct search only if simple search fails
                        logger.info("🔄 Simple search failed, using yt-dlp fallback...")
                        return ytdl.extract_info(f"ytsearch1:{clean_url}", download=not stream)
                else:
                    return ytdl.extract_info(clean_url, download=not stream)
            except Exception as e:
                logger.error(f"Error extracting info from {url}: {e}")
                
                # Try with different client configurations first
                config_fallbacks = ['android_fallback', 'web_fallback']
                
                for config_name in config_fallbacks:
                    try:
                        logger.info(f"🔄 Trying {config_name} configuration...")
                        fallback_ytdl = yt_dlp.YoutubeDL(ytdl_configs[config_name])
                        
                        if not clean_url.startswith(('http://', 'https://', 'www.')):
                            if spotify_result:
                                search_query = spotify_result['search_query']
                                search_strategies = [
                                    f"ytsearch1:{search_query}",
                                    f"ytsearch1:{spotify_result['title']} {spotify_result['artist']}",
                                    f"ytsearch1:{clean_url}"
                                ]
                                for search_strategy in search_strategies:
                                    try:
                                        return fallback_ytdl.extract_info(search_strategy, download=not stream)
                                    except Exception as search_e:
                                        logger.debug(f"{config_name} with search {search_strategy} failed: {search_e}")
                                        continue
                            else:
                                return fallback_ytdl.extract_info(f"ytsearch1:{clean_url}", download=not stream)
                        else:
                            return fallback_ytdl.extract_info(clean_url, download=not stream)
                    except Exception as config_e:
                        logger.debug(f"{config_name} configuration failed: {config_e}")
                        continue
                
                # If client fallbacks fail, try format fallbacks with original config
                format_fallbacks = [
                    'bestaudio[ext=webm]/bestaudio[ext=m4a]/bestaudio/best',
                    'bestaudio/best',
                    'worstaudio/worst',
                    'best[height<=720]/best',
                    'best'
                ]
                
                for format_option in format_fallbacks:
                    try:
                        logger.info(f"🔄 Trying format: {format_option}")
                        fallback_options = ytdl_format_options.copy()
                        fallback_options['format'] = format_option
                        fallback_ytdl = yt_dlp.YoutubeDL(fallback_options)
                        
                        if not url.startswith(('http://', 'https://', 'www.')):
                            if spotify_result:
                                # Try different search strategies with this format
                                search_strategies = [
                                    f"ytsearch1:{spotify_result['search_query']}",
                                    f"ytsearch1:{spotify_result['artist']} {spotify_result['name']}",
                                    f"ytsearch1:{spotify_result['name']} {spotify_result['artist']}",
                                    f"ytsearch1:{url}"
                                ]
                                
                                for search_strategy in search_strategies:
                                    try:
                                        logger.info(f"🔍 Trying format {format_option} with search: {search_strategy}")
                                        return fallback_ytdl.extract_info(search_strategy, download=not stream)
                                    except Exception as search_e:
                                        logger.debug(f"Format {format_option} with search {search_strategy} failed: {search_e}")
                                        continue
                            else:
                                return fallback_ytdl.extract_info(f"ytsearch1:{url}", download=not stream)
                        else:
                            return fallback_ytdl.extract_info(url, download=not stream)
                    except Exception as format_e:
                        logger.debug(f"Format {format_option} failed: {format_e}")
                        continue
                
                # If all formats fail, try with minimal options
                try:
                    logger.info("🔄 Trying minimal options")
                    minimal_options = {
                        'format': 'best',
                        'quiet': True,
                        'no_warnings': True,
                        'extract_flat': False,
                        'ignoreerrors': True,  # Add this to ignore some errors
                        'cookiefile': 'cookies.txt',
                        'cookiesfrombrowser': None,  # Ensure no browser cookies
                        'extractor_args': {
                            'youtube': {
                                'player_client': ['android'],
                                'player_skip': ['webpage', 'configs'],
                            }
                        },
                    }
                    minimal_ytdl = yt_dlp.YoutubeDL(minimal_options)
                    
                    if not url.startswith(('http://', 'https://', 'www.')):
                        if spotify_result:
                            search_strategies = [
                                f"ytsearch1:{spotify_result['search_query']}",
                                f"ytsearch1:{spotify_result['artist']} {spotify_result['name']}",
                                f"ytsearch1:{spotify_result['name']} {spotify_result['artist']}",
                                f"ytsearch1:{url}"
                            ]
                            
                            for search_strategy in search_strategies:
                                try:
                                    logger.info(f"🔍 Trying minimal with search: {search_strategy}")
                                    return minimal_ytdl.extract_info(search_strategy, download=not stream)
                                except Exception as search_e:
                                    logger.debug(f"Minimal with search {search_strategy} failed: {search_e}")
                                    continue
                        else:
                            return minimal_ytdl.extract_info(f"ytsearch1:{url}", download=not stream)
                    else:
                        return minimal_ytdl.extract_info(url, download=not stream)
                except Exception as minimal_e:
                    logger.error(f"All format options failed: {minimal_e}")
                    
                    # Final fallback: Try with mobile user agent and different approach
                    try:
                        logger.info("🔄 Trying mobile fallback")
                        mobile_options = {
                            'format': 'best',
                            'quiet': True,
                            'no_warnings': True,
                            'extract_flat': False,
                            'ignoreerrors': True,
                            'cookiefile': 'cookies.txt',
                            'cookiesfrombrowser': None,  # Ensure no browser cookies
                            'http_headers': {
                                'User-Agent': 'Mozilla/5.0 (Linux; Android 10; SM-G975F) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/91.0.4472.120 Mobile Safari/537.36',
                                'Accept': 'text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8',
                                'Accept-Language': 'en-US,en;q=0.5',
                                'Accept-Encoding': 'gzip, deflate',
                                'Connection': 'keep-alive',
                            },
                            'extractor_args': {
                                'youtube': {
                                    'player_client': ['android'],
                                    'player_skip': ['webpage', 'configs'],
                                }
                            },
                        }
                        mobile_ytdl = yt_dlp.YoutubeDL(mobile_options)
                        
                        if not url.startswith(('http://', 'https://', 'www.')):
                            if spotify_result:
                                search_strategies = [
                                    f"ytsearch1:{spotify_result['search_query']}",
                                    f"ytsearch1:{spotify_result['artist']} {spotify_result['name']}",
                                    f"ytsearch1:{spotify_result['name']} {spotify_result['artist']}",
                                    f"ytsearch1:{url}"
                                ]
                                
                                for search_strategy in search_strategies:
                                    try:
                                        logger.info(f"🔍 Trying mobile fallback with search: {search_strategy}")
                                        return mobile_ytdl.extract_info(search_strategy, download=not stream)
                                    except Exception as mobile_e:
                                        logger.debug(f"Mobile fallback with search {search_strategy} failed: {mobile_e}")
                                        continue
                            else:
                                return mobile_ytdl.extract_info(f"ytsearch1:{url}", download=not stream)
                        else:
                            return mobile_ytdl.extract_info(url, download=not stream)
                    except Exception as mobile_fallback_e:
                        logger.error(f"Mobile fallback also failed: {mobile_fallback_e}")
                        
                        # Final desperate attempt: try simple YouTube search
                        if not clean_url.startswith(('http://', 'https://', 'www.')):
                            logger.info("🔄 Trying simple YouTube search as final fallback...")
                            simple_url = simple_youtube_search(clean_url)
                            if simple_url:
                                try:
                                    # Try with the simplest possible config
                                    simple_config = {
                                        'format': 'bestaudio/best',
                                        'quiet': True,
                                        'no_warnings': True,
                                        'ignoreerrors': False,
                                    }
                                    simple_ytdl = yt_dlp.YoutubeDL(simple_config)
                                    return simple_ytdl.extract_info(simple_url, download=not stream)
                                except Exception as simple_e:
                                    logger.error(f"Simple search fallback failed: {simple_e}")
                                    
                                    # Final attempt: Try with most basic configuration possible
                                    logger.info("🔄 Final attempt with basic configuration...")
                                    if simple_url:
                                        try:
                                            basic_config = {
                                                'format': 'worst',  # Use worst quality to avoid restrictions
                                                'quiet': True,
                                                'no_warnings': True,
                                                'ignoreerrors': True,  # Ignore errors and try anyway
                                                'no_check_certificate': True,
                                                'prefer_insecure': True,
                                                'extractor_args': {
                                                    'youtube': {
                                                        'player_client': ['android_embedded'],
                                                        'skip': ['dash', 'hls'],
                                                    }
                                                }
                                            }
                                            basic_ytdl = yt_dlp.YoutubeDL(basic_config)
                                            return basic_ytdl.extract_info(simple_url, download=not stream)
                                        except Exception as basic_e:
                                            logger.debug(f"Basic config failed: {basic_e}")
                        
                        raise e

        try:
            # Add timeout to prevent hanging
            data = await asyncio.wait_for(
                loop.run_in_executor(None, extract_info),
                timeout=40.0  # Increased timeout to allow for all fallback strategies
            )
            
            logger.debug(f"Raw data keys: {list(data.keys()) if isinstance(data, dict) else 'Not a dict'}")

            if 'entries' in data:
                logger.debug(f"Found {len(data['entries'])} entries")
                if not data['entries']:
                    raise Exception("No search results found")
                data = data['entries'][0]
                logger.debug(f"Selected entry keys: {list(data.keys()) if isinstance(data, dict) else 'Not a dict'}")
            
            # Validate the data has required fields
            if not data or not isinstance(data, dict):
                raise Exception("Invalid data format returned")
            
            if 'url' not in data and 'webpage_url' not in data:
                raise Exception("No valid URL found in search results")

            # Cache the result
            if len(_search_cache) >= _cache_max_size:
                # Remove oldest entry
                oldest_key = next(iter(_search_cache))
                del _search_cache[oldest_key]
            _search_cache[cache_key] = data

            filename = data['url'] if stream else ytdl.prepare_filename(data)
            
            logger.debug(f"Creating FFmpeg audio source with filename: {filename}")
            logger.debug(f"FFmpeg options: {ffmpeg_options}")
            
            try:
                audio_source = discord.FFmpegPCMAudio(filename, **ffmpeg_options)
                logger.info(f"✅ FFmpeg audio source created successfully")
                return cls(audio_source, data=data)
            except Exception as ffmpeg_error:
                logger.error(f"❌ FFmpeg audio source creation failed: {ffmpeg_error}")
                raise Exception(f"Audio processing failed: {str(ffmpeg_error)}")
        except asyncio.TimeoutError:
            logger.error(f"Extraction timed out for '{url}' after 30 seconds")
            raise Exception(f"Search timed out. Please try again with a different search term.")
        except Exception as e:
            error_msg = str(e)
            if "list index out of range" in error_msg:
                logger.error(f"Search returned no results for '{url}': {e}")
                raise Exception(f"No search results found for '{url}'. Try a different search term.")
            elif "No search results found" in error_msg:
                logger.error(f"Empty search results for '{url}': {e}")
                raise Exception(f"No videos found for '{url}'. Try a more specific search term.")
            elif "Invalid data format" in error_msg:
                logger.error(f"Invalid response format for '{url}': {e}")
                raise Exception(f"YouTube returned invalid data for '{url}'. Please try again.")
            else:
                logger.error(f"Failed to create YTDLSource for '{url}': {e}")
                raise Exception(f"Failed to load '{url}': {error_msg}")
            

def setup_music_commands(bot):
    music_group = app_commands.Group(name="music", description="Commands for playing music.")

    def get_queue(guild_id):
        if guild_id not in bot.song_queues:
            bot.song_queues[guild_id] = []
        return bot.song_queues[guild_id]

    # --- Per-guild music state for controller/visualization ---
    if not hasattr(bot, "music_state"):
        bot.music_state: Dict[int, Dict[str, Any]] = {}

    def get_state(guild_id: int) -> Dict[str, Any]:
        state = bot.music_state.get(guild_id)
        if state is None:
            state = {
                "controller_message": None,   # discord.Message
                "view": None,                 # PlayerControllerView
                "text_channel": None,         # discord.TextChannel
                "start_time": None,           # float epoch for current track start
                "duration": None,             # seconds
                "title": None,
                "artist": None,               # Added artist to state
                "url": None,
                "volume": 0.5,
                "history_urls": [],           # List[str]
                "override_player": None,      # Optional[YTDLSource]
                "update_task": None,          # asyncio.Task
                "paused": False,
                "auto_disconnect_task": None, # asyncio.Task for auto-disconnect timer
            }
            bot.music_state[guild_id] = state
        return state

    def format_time(seconds: Optional[int]) -> str:
        if seconds is None:
            return "--:--"
        seconds = int(max(0, seconds))
        return time.strftime('%M:%S', time.gmtime(seconds))

    def build_now_playing_embed(guild_id: int) -> discord.Embed:
        state = get_state(guild_id)
        title = state["title"] or "Nothing playing"
        url = state["url"]
        duration = state["duration"]
        start_time = state["start_time"]
        paused = state["paused"]

        if start_time is not None and duration:
            elapsed = 0 if paused else int(time.time() - start_time)
            elapsed = max(0, min(elapsed, duration))
            remaining = max(0, duration - elapsed)
            progress_text = f"{format_time(elapsed)} / {format_time(duration)} • {format_time(remaining)} left"
        elif start_time is not None and duration is None:
            elapsed = 0 if paused else int(time.time() - start_time)
            progress_text = f"{format_time(elapsed)} elapsed • Live"
        else:
            progress_text = "No track playing"

        embed = discord.Embed(
            title="🎵 Now Playing",
            description=f"**{title}**" + (f"\n[Link]({url})" if url else ""),
            color=0x00ff00 if not paused else 0x999999,
        )
        embed.add_field(name="Progress", value=progress_text, inline=False)

        queue = get_queue(guild_id)
        if queue:
            next_title = getattr(queue[0], 'title', None)
            next_url = getattr(queue[0], 'url', None)
            if next_title:
                embed.add_field(name="Next Up", value=f"{next_title}" + (f"\n[Link]({next_url})" if next_url else ""), inline=False)

        vol_percent = int((state["volume"] or 0.5) * 100)
        embed.set_footer(text=f"Volume: {vol_percent}%" + (" • Paused" if paused else ""))
        return embed

    async def ensure_controller_message(guild_id: int, text_channel: discord.TextChannel):
        state = get_state(guild_id)
        state["text_channel"] = text_channel
        if state["view"] is None:
            state["view"] = PlayerControllerView(guild_id)
        embed = build_now_playing_embed(guild_id)
        try:
            if state["controller_message"] is None:
                state["controller_message"] = await safe_send_message(text_channel, embed=embed, view=state["view"])
            else:
                await safe_edit_message(state["controller_message"], embed=embed, view=state["view"])
        except Exception as e:
            logger.error(f"Failed to send/edit controller message in guild {guild_id}: {e}")

    async def start_update_loop(guild_id: int):
        state = get_state(guild_id)
        # Cancel existing
        task = state.get("update_task")
        if task and not task.done():
            task.cancel()

        async def updater():
            try:
                while True:
                    await asyncio.sleep(5)
                    msg = state.get("controller_message")
                    chan = state.get("text_channel")
                    if msg is None or chan is None:
                        continue
                    success = await safe_edit_message(msg, embed=build_now_playing_embed(guild_id), view=state["view"])
                    if not success:
                        logger.debug(f"Controller update edit failed in guild {guild_id}")
            except asyncio.CancelledError:
                return

        state["update_task"] = asyncio.create_task(updater())

    async def persistent_activity_check(guild_id: int):
        """A persistent task that checks for inactivity and disconnects the bot if necessary."""
        guild = bot.get_guild(guild_id)
        if not guild:
            return

        state = get_state(guild_id)
        inactivity_timeout = 300  # 5 minutes - give more time for music loading
        last_activity_time = time.time()
        last_member_count = 0

        while True:
            await asyncio.sleep(15)  # Check every 15 seconds for more responsive disconnection

            voice_client = guild.voice_client
            if not voice_client or not voice_client.is_connected():
                # Bot has disconnected, so we can stop this task
                logger.info(f"Bot disconnected from guild {guild_id}, stopping activity check")
                bot.music_state.pop(guild_id, None)
                return

            # Get current member count
            current_member_count = len(voice_client.channel.members)
            
            # Condition 1: Bot is alone (immediate disconnect)
            if current_member_count <= 1:
                text_channel = state.get("text_channel")
                if text_channel:
                    try:
                        await text_channel.send("👋 Looks like I'm alone here. Disconnecting now!")
                    except Exception as e:
                        logger.error(f"Failed to send disconnect message: {e}")
                logger.info(f"Bot alone in voice channel, disconnecting from guild {guild_id}")
                await voice_client.disconnect()
                bot.music_state.pop(guild_id, None)
                return

            # Condition 2: No music playing and no queue (but allow time for loading)
            queue = get_queue(guild_id)
            # Check if music is currently being loaded
            is_loading_music = any(task for task in asyncio.all_tasks() if 'YTDLSource.from_url' in str(task))
            
            if not voice_client.is_playing() and not voice_client.is_paused() and not queue and not is_loading_music:
                # Check if users are active (not all deafened)
                human_members = [m for m in voice_client.channel.members if not m.bot]
                
                if human_members:
                    # Check if all users are deafened (inactive)
                    all_deafened = all(m.voice.self_deaf for m in human_members if m.voice)
                    
                    if all_deafened:
                        if time.time() - last_activity_time > inactivity_timeout:
                            text_channel = state.get("text_channel")
                            if text_channel:
                                try:
                                    await text_channel.send("😴 Everyone seems to be away. Disconnecting due to inactivity.")
                                except Exception as e:
                                    logger.error(f"Failed to send inactivity message: {e}")
                            logger.info(f"All users inactive, disconnecting from guild {guild_id}")
                            await voice_client.disconnect()
                            bot.music_state.pop(guild_id, None)
                            return
                        else:
                            # Users are active, reset timer
                            last_activity_time = time.time()
                    else:
                        # No human users (shouldn't happen due to condition 1, but just in case)
                        logger.info(f"No human users found, disconnecting from guild {guild_id}")
                        await voice_client.disconnect()
                        bot.music_state.pop(guild_id, None)
                        return
            else:
                # Music is playing or there's a queue, reset activity timer
                last_activity_time = time.time()

            # Log member count changes for debugging
            if current_member_count != last_member_count:
                logger.debug(f"Guild {guild_id}: Member count changed from {last_member_count} to {current_member_count}")
                last_member_count = current_member_count

    class PlayerControllerView(View):
        def __init__(self, guild_id: int):
            super().__init__(timeout=None)
            self.guild_id = guild_id

        @button(label="⏮️ Previous", style=discord.ButtonStyle.secondary, custom_id="music_prev")
        async def prev_cb(self, interaction: discord.Interaction, _: Button):
            if not interaction.guild or interaction.guild.id != self.guild_id:
                return await interaction.response.send_message("Wrong guild.", ephemeral=True)
            vc = interaction.guild.voice_client
            if not vc:
                return await interaction.response.send_message("Not connected.", ephemeral=True)
            state = get_state(self.guild_id)
            if not state["history_urls"]:
                return await interaction.response.send_message("No previous track.", ephemeral=True)
            prev_url = state["history_urls"].pop()  # get last played
            # Put current back to front of queue
            if state["url"]:
                queue = get_queue(self.guild_id)
                queue.insert(0, await YTDLSource.from_url(state["url"], loop=bot.loop, stream=True))
            # Prepare override player
            state["override_player"] = await YTDLSource.from_url(prev_url, loop=bot.loop, stream=True)
            try:
                vc.stop()  # triggers after callback; it will pick override_player
                await interaction.response.defer(ephemeral=True)
            except Exception:
                await interaction.response.send_message("Failed to go to previous.", ephemeral=True)

        @button(label="⏯️ Pause/Resume", style=discord.ButtonStyle.primary, custom_id="music_pause")
        async def pause_cb(self, interaction: discord.Interaction, _: Button):
            vc = interaction.guild.voice_client if interaction.guild else None
            if not vc:
                return await interaction.response.send_message("Not connected.", ephemeral=True)
            state = get_state(self.guild_id)
            try:
                if vc.is_playing():
                    vc.pause()
                    state["paused"] = True
                elif vc.is_paused():
                    vc.resume()
                    # adjust start_time forward by paused duration is complex; we accept slight drift
                    state["paused"] = False
                await ensure_controller_message(self.guild_id, state["text_channel"])  # refresh
                await interaction.response.defer(ephemeral=True)
            except Exception:
                await interaction.response.send_message("Failed to toggle pause.", ephemeral=True)

        @button(label="⏭️ Next", style=discord.ButtonStyle.secondary, custom_id="music_next")
        async def next_cb(self, interaction: discord.Interaction, _: Button):
            vc = interaction.guild.voice_client if interaction.guild else None
            if not vc:
                return await interaction.response.send_message("Not connected.", ephemeral=True)
            try:
                vc.stop()
                await interaction.response.defer(ephemeral=True)
            except Exception:
                await interaction.response.send_message("Failed to skip.", ephemeral=True)

        @button(label="🔉 -10%", style=discord.ButtonStyle.secondary, custom_id="music_vol_down")
        async def vol_down_cb(self, interaction: discord.Interaction, _: Button):
            state = get_state(self.guild_id)
            state["volume"] = max(0.0, (state["volume"] or 0.5) - 0.1)
            vc = interaction.guild.voice_client if interaction.guild else None
            if vc and vc.source and hasattr(vc.source, 'volume'):
                vc.source.volume = state["volume"]
            await ensure_controller_message(self.guild_id, state["text_channel"])  # refresh
            await interaction.response.defer(ephemeral=True)

        @button(label="🔊 +10%", style=discord.ButtonStyle.secondary, custom_id="music_vol_up")
        async def vol_up_cb(self, interaction: discord.Interaction, _: Button):
            state = get_state(self.guild_id)
            state["volume"] = min(1.0, (state["volume"] or 0.5) + 0.1)
            vc = interaction.guild.voice_client if interaction.guild else None
            if vc and vc.source and hasattr(vc.source, 'volume'):
                vc.source.volume = state["volume"]
            await ensure_controller_message(self.guild_id, state["text_channel"])  # refresh
            await interaction.response.defer(ephemeral=True)

    # This function now encapsulates the core logic for playing the next song
    # from the queue, and handles errors passed from the 'after' callback.
    def _play_next_song_in_queue(guild_id: int, text_channel: discord.TextChannel, error=None):
        if error:
            logger.error(f"Player error in guild {guild_id}: {error}")
            asyncio.run_coroutine_threadsafe(
                text_channel.send(f'An error occurred during playback: {error}'),
                bot.loop
            )
            # You might want to skip the current song if an error occurs.
            # For now, it will proceed to check the queue.

        queue = get_queue(guild_id)
        voice_client = bot.get_guild(guild_id).voice_client
        state = get_state(guild_id)

        # Ensure bot is still in voice channel and there is something to play (queue or override)
        if voice_client and voice_client.is_connected() and (queue or state.get("override_player") is not None):
            # If a manual override player is set (e.g., Previous), use it once
            override = state.get("override_player")
            if override is not None:
                player = override
                state["override_player"] = None
            else:
                player = queue.pop(0)

            def _after_current_song(e):
                # This runs in a separate thread. Schedule the next action on the main loop.
                bot.loop.call_soon_threadsafe(
                    lambda: _play_next_song_in_queue(guild_id, text_channel, e)
                )

            voice_client.play(player, after=_after_current_song)
            # Update state for controller
            # Record previous url into history
            if state.get("url"):
                state["history_urls"].append(state["url"])
                # Keep history bounded
                if len(state["history_urls"]) > 50:
                    state["history_urls"] = state["history_urls"][-50:]
            state["title"] = getattr(player, 'title', None)
            state["artist"] = getattr(player, 'artist', None) # Save artist
            state["url"] = getattr(player, 'url', None)
            state["duration"] = getattr(player, 'duration', None)
            state["start_time"] = time.time()
            state["paused"] = False
            # Apply volume
            try:
                if voice_client.source and hasattr(voice_client.source, 'volume') and state["volume"] is not None:
                    voice_client.source.volume = state["volume"]
            except Exception:
                pass
            asyncio.run_coroutine_threadsafe(ensure_controller_message(guild_id, text_channel), bot.loop)
            asyncio.run_coroutine_threadsafe(start_update_loop(guild_id), bot.loop)
        elif not queue and voice_client and voice_client.is_connected():
            # If queue is empty and bot is still in voice channel
            asyncio.run_coroutine_threadsafe(
                text_channel.send("🎵 Queue finished! Starting auto-disconnect timer..."),
                bot.loop
            )
            # Reset play state
            state["title"] = None
            state["artist"] = None
            state["url"] = None
            state["duration"] = None
            state["start_time"] = None
            state["paused"] = False
            try:
                asyncio.run_coroutine_threadsafe(ensure_controller_message(guild_id, text_channel), bot.loop)
            except Exception:
                pass
            
            # Start auto-disconnect timer if not already running
            if not state.get("auto_disconnect_task") or state["auto_disconnect_task"].done():
                state["auto_disconnect_task"] = bot.loop.create_task(persistent_activity_check(guild_id))
            
        elif voice_client is None or not voice_client.is_connected():
            logger.info(f"Bot disconnected from voice channel in guild {guild_id}, clearing queue.")
            get_queue(guild_id).clear() # Clear queue if bot somehow disconnected

    @music_group.command(name="play", description="Plays a song from YouTube.")
    @app_commands.describe(search="The song name or YouTube URL.")
    async def play(interaction: discord.Interaction, search: str):
        if not interaction.user.voice:
            await interaction.response.send_message("❌ You need to be in a voice channel.", ephemeral=True)
            return

        # Send immediate feedback
        try:
            # Check if it's a search term (not a URL) to show Spotify integration
            if not search.startswith(('http://', 'https://', 'www.')):
                await interaction.response.send_message("🎵 Searching Spotify and YouTube for your music...", ephemeral=False)
            else:
                await interaction.response.send_message("🎵 Searching for your music...", ephemeral=False)
        except discord.errors.NotFound:
            return
        except Exception as defer_error:
            logger.error(f"Error sending response: {defer_error}")
            return

        voice_channel = interaction.user.voice.channel
        guild_id = interaction.guild.id
        text_channel = interaction.channel # Store the text channel for callbacks
        
        # Track music request usage
        if hasattr(bot, 'stats_manager') and bot.stats_manager:
            await bot.stats_manager.increment_counter('music_requests')

        try:
            # Connect to voice channel first
            if interaction.guild.voice_client is None:
                logger.info(f"🔗 Connecting to voice channel: {voice_channel.name}")
                voice_client = await voice_channel.connect()
                logger.info(f"✅ Connected to voice channel successfully")
            elif interaction.guild.voice_client.channel != voice_channel:
                logger.info(f"🔄 Moving to voice channel: {voice_channel.name}")
                await interaction.guild.voice_client.move_to(voice_channel)
                voice_client = interaction.guild.voice_client
                logger.info(f"✅ Moved to voice channel successfully")
            else:
                voice_client = interaction.guild.voice_client
                logger.info(f"✅ Already connected to voice channel: {voice_channel.name}")
            
            # Verify voice connection
            if not voice_client or not voice_client.is_connected():
                logger.error(f"❌ Voice client not properly connected")
                await text_channel.send("❌ Failed to connect to voice channel. Please try again.")
                return
            else:
                logger.info(f"✅ Voice connection verified")
            
            # Start the persistent activity check if it's not already running
            state = get_state(guild_id)
            if not state.get("auto_disconnect_task") or state["auto_disconnect_task"].done():
                state["auto_disconnect_task"] = bot.loop.create_task(persistent_activity_check(guild_id))
            
            # Extract music info with timeout
            try:
                player = await asyncio.wait_for(
                    YTDLSource.from_url(search, loop=bot.loop, stream=True),
                    timeout=45.0  # Increased timeout for complex extractions
                )
            except asyncio.TimeoutError:
                await text_channel.send("❌ Search timed out. Please try again with a different search term.")
                return
            except Exception as e:
                error_msg = str(e)
                if "403" in error_msg or "Forbidden" in error_msg:
                    await text_channel.send("❌ YouTube is currently blocking requests. This is a temporary issue. Please try again in a few minutes or try a different song.")
                elif "Requested format is not available" in error_msg:
                    await text_channel.send("❌ This video's format is not available. Please try a different song or search term.")
                elif "Search timed out" in error_msg:
                    await text_channel.send("❌ Search timed out. Please try again with a different search term.")
                else:
                    await text_channel.send(f"❌ Failed to find music: {error_msg}")
                return
            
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
                try:
                    await text_channel.send(embed=embed)
                except discord.errors.NotFound:
                    return
            else:
                def _after_first_song_playing(e):
                    bot.loop.call_soon_threadsafe(
                        lambda: _play_next_song_in_queue(guild_id, text_channel, e)
                    )

                try:
                    logger.info(f"🎵 Starting playback for: {getattr(player, 'title', 'Unknown')}")
                    voice_client.play(player, after=_after_first_song_playing)
                    logger.info(f"✅ Voice client play command executed successfully")
                    
                    # Check if playback actually started - give more time for audio processing
                    await asyncio.sleep(2.0)  # Give more time for FFmpeg processing to start
                    if voice_client.is_playing():
                        logger.info(f"✅ Playback confirmed - audio is playing")
                    else:
                        # Give it one more chance - sometimes takes longer
                        await asyncio.sleep(3.0)
                        if voice_client.is_playing():
                            logger.info(f"✅ Playback confirmed after delay - audio is playing")
                        else:
                            logger.error(f"❌ Playback failed - voice client not playing after 5 seconds")
                            await text_channel.send("❌ Failed to start playback. Audio processing error.")
                            return
                        
                except Exception as play_error:
                    logger.error(f"❌ Error during voice_client.play(): {play_error}")
                    await text_channel.send(f"❌ Playback error: {str(play_error)}")
                    return
                
                # Initialize state and controller
                state = get_state(guild_id)
                state["title"] = getattr(player, 'title', None)
                state["artist"] = getattr(player, 'artist', None) # Save artist
                state["url"] = getattr(player, 'url', None)
                state["duration"] = getattr(player, 'duration', None)
                state["start_time"] = time.time()
                state["text_channel"] = text_channel
                state["paused"] = False
                # Apply persisted volume
                try:
                    if voice_client.source and hasattr(voice_client.source, 'volume') and state["volume"] is not None:
                        voice_client.source.volume = state["volume"]
                except Exception:
                    pass
                
                try:
                    await ensure_controller_message(guild_id, text_channel)
                    await start_update_loop(guild_id)
                except Exception as e:
                    logger.error(f"Failed to init controller in guild {guild_id}: {e}")
                
        except Exception as e:
            logger.error(f"Error in play command for guild {guild_id}: {e}", exc_info=True)
            try:
                await text_channel.send(f"❌ An error occurred while trying to play: {str(e)}")
            except discord.errors.NotFound:
                pass
            except Exception as followup_error:
                logger.error(f"Error sending error message: {followup_error}")

    @music_group.command(name="pause", description="Pauses the current song.")
    async def pause(interaction: discord.Interaction):
        try:
            vc = interaction.guild.voice_client
            if vc and vc.is_playing():
                vc.pause()
                embed = discord.Embed(
                    title="⏸️ Paused",
                    description="Music has been paused.",
                    color=0x0099ff
                )
                await interaction.response.send_message(embed=embed)
            else:
                await interaction.response.send_message("❌ Nothing is playing to pause.", ephemeral=True)
        except discord.errors.NotFound:
            # Interaction has already expired
            return

    @music_group.command(name="resume", description="Resumes the paused song.")
    async def resume(interaction: discord.Interaction):
        try:
            vc = interaction.guild.voice_client
            if vc and vc.is_paused():
                vc.resume()
                embed = discord.Embed(
                    title="▶️ Resumed",
                    description="Music has been resumed.",
                    color=0x00ff00
                )
                await interaction.response.send_message(embed=embed)
            else:
                await interaction.response.send_message("❌ Music is not paused.", ephemeral=True)
        except discord.errors.NotFound:
            # Interaction has already expired
            return

    @music_group.command(name="nowplaying", description="Shows the currently playing song.")
    async def nowplaying(interaction: discord.Interaction):
        try:
            vc = interaction.guild.voice_client
            if vc and vc.source and hasattr(vc.source, 'title'):
                player = vc.source
                embed = discord.Embed(
                    title="🎵 Now Playing",
                    description=f"**{player.title}**",
                    color=0x00ff00
                )
                if hasattr(player, 'url') and player.url:
                    embed.add_field(name="Link", value=f"[Click Here]({player.url})", inline=False)
                if hasattr(player, 'duration') and player.duration:
                    duration_str = time.strftime('%M:%S', time.gmtime(player.duration))
                    embed.set_footer(text=f"Duration: {duration_str}")
                await interaction.response.send_message(embed=embed)
            else:
                await interaction.response.send_message("❌ Nothing is playing right now.", ephemeral=True)
        except discord.errors.NotFound:
            # Interaction has already expired
            return

    @music_group.command(name="queue", description="Displays the current song queue.")
    async def queue(interaction: discord.Interaction):
        try:
            queue = get_queue(interaction.guild.id)
            if not queue:
                embed = discord.Embed(
                    title="📝 Queue",
                    description="The queue is empty.",
                    color=0x0099ff
                )
                await interaction.response.send_message(embed=embed)
                return

            embed = discord.Embed(title="📝 Song Queue", color=0x0099ff)
            
            for i, player in enumerate(queue[:10]):
                embed.add_field(
                    name=f"{i + 1}. {player.title}",
                    value=f"[Link]({player.url})" if hasattr(player, 'url') and player.url else "No link",
                    inline=False
                )
                
            if len(queue) > 10:
                embed.set_footer(text=f"...and {len(queue) - 10} more songs")
            else:
                embed.set_footer(text=f"Total: {len(queue)} songs")
            
            await interaction.response.send_message(embed=embed)
        except discord.errors.NotFound:
            # Interaction has already expired
            return

    @music_group.command(name="skip", description="Skips the current song.")
    async def skip(interaction: discord.Interaction):
        try:
            vc = interaction.guild.voice_client
            if vc and vc.is_playing():
                vc.stop()   # This triggers the after callback (_play_next_song_in_queue)
                embed = discord.Embed(
                    title="⏭️ Skipped",
                    description="Song has been skipped.",
                    color=0x0099ff
                )
                await interaction.response.send_message(embed=embed)
            else:
                await interaction.response.send_message("❌ Nothing is playing to skip.", ephemeral=True)
        except discord.errors.NotFound:
            # Interaction has already expired
            return

    # NEW: The /next command, essentially an alias for /skip for clarity
    @music_group.command(name="next", description="Plays the next song in the queue.")
    async def next_song(interaction: discord.Interaction):
        try:
            vc = interaction.guild.voice_client
            if vc and vc.is_playing():
                vc.stop()   # This triggers the after callback (_play_next_song_in_queue)
                embed = discord.Embed(
                    title="⏭️ Next Song",
                    description="Moving to the next song in the queue.",
                    color=0x0099ff
                )
                await interaction.response.send_message(embed=embed)
            elif vc and vc.is_paused():
                # If paused, we can still skip
                vc.stop()
                embed = discord.Embed(
                    title="⏭️ Next Song",
                    description="Skipped the paused song and moving to the next.",
                    color=0x0099ff
                )
                await interaction.response.send_message(embed=embed)
            else:
                await interaction.response.send_message("❌ Nothing is playing or paused to move to the next song.", ephemeral=True)
        except discord.errors.NotFound:
            # Interaction has already expired
            return

    @music_group.command(name="stop", description="Stops the music and clears the queue.")
    async def stop(interaction: discord.Interaction):
        try:
            guild_id = interaction.guild.id
            get_queue(guild_id).clear()
            
            state = get_state(guild_id)
            # Cancel auto-disconnect task since we're manually stopping
            task = state.get("auto_disconnect_task")
            if task and not task.done():
                task.cancel()
                logger.info(f"Cancelled auto-disconnect task for guild {guild_id} due to stop command")

            vc = interaction.guild.voice_client
            if vc:
                vc.stop()
            embed = discord.Embed(
                title="⏹️ Stopped",
                description="Music stopped and queue cleared.",
                color=0x0099ff
            )
            await interaction.response.send_message(embed=embed)
        except discord.errors.NotFound:
            # Interaction has already expired
            return
            
    # --- NEW LYRICS COMMAND ---
    async def fetch_lyrics(artist, title):
        """Fetches lyrics from the lyrics.ovh API."""
        url = f"https://api.lyrics.ovh/v1/{artist}/{title}"
        try:
            response = requests.get(url, timeout=10)
            if response.status_code == 200:
                data = response.json()
                return data.get('lyrics')
            else:
                return None
        except requests.RequestException as e:
            logger.error(f"Error fetching lyrics: {e}")
            return None

    @music_group.command(name="lyrics", description="Shows the lyrics of the currently playing song.")
    async def lyrics(interaction: discord.Interaction):
        await interaction.response.defer()
        state = get_state(interaction.guild.id)
        
        if not state["title"]:
            await interaction.followup.send("❌ Nothing is currently playing.", ephemeral=True)
            return

        song_title = state["title"]
        artist = state["artist"]

        # Clean up the title to improve search accuracy
        # Remove things like (Official Video), [HD], etc.
        cleaned_title = re.sub(r'\(.*?\)|\[.*?\]', '', song_title).strip()
        
        # Try to get artist from the title if not available in state
        if not artist:
            parts = re.split(r'\s*-\s*', cleaned_title, 1)
            if len(parts) > 1:
                artist = parts[0]
                cleaned_title = parts[1]
            else:
                await interaction.followup.send("🤔 Could not determine the artist from the song title. Unable to find lyrics.", ephemeral=True)
                return

        lyrics_text = await fetch_lyrics(artist, cleaned_title)

        if not lyrics_text:
            await interaction.followup.send(f"😭 Sorry, I couldn't find the lyrics for **{song_title}**.", ephemeral=True)
            return

        # Discord embed description has a 4096 character limit. Truncate if necessary.
        if len(lyrics_text) > 4000:
            lyrics_text = lyrics_text[:4000] + "\n\n... (lyrics truncated)"

        embed = discord.Embed(
            title=f"📜 Lyrics for {song_title}",
            description=lyrics_text,
            color=0x0099ff
        )
        embed.set_footer(text="Lyrics provided by lyrics.ovh")
        
        await interaction.followup.send(embed=embed)



    @music_group.command(name="leave", description="Disconnects the bot from the voice channel.")
    async def leave(interaction: discord.Interaction):
        try:
            guild_id = interaction.guild.id
            get_queue(guild_id).clear()
            
            state = get_state(guild_id)
            # Cancel auto-disconnect task since we're manually leaving
            task = state.get("auto_disconnect_task")
            if task and not task.done():
                task.cancel()
                logger.info(f"Cancelled auto-disconnect task for guild {guild_id} due to leave command")

            vc = interaction.guild.voice_client
            if vc:
                await vc.disconnect()
                # Clear the music state since we're manually leaving
                bot.music_state.pop(guild_id, None)
                embed = discord.Embed(
                    title="👋 Disconnected",
                    description="Left the voice channel.",
                    color=0x0099ff
                )
                await interaction.response.send_message(embed=embed)
            else:
                await interaction.response.send_message("❌ Not in a voice channel.", ephemeral=True)
        except discord.errors.NotFound:
            # Interaction has already expired
            return

    # Add voice state update handler for better auto-disconnect
    @bot.event
    async def on_voice_state_update(member, before, after):
        """Handle voice state updates to improve auto-disconnect responsiveness."""
        # Only care about human users, not the bot itself
        if member.bot:
            return
            
        # Check if this affects any guild where the bot is in a voice channel
        for guild_id, state in bot.music_state.items():
            guild = bot.get_guild(guild_id)
            if not guild:
                continue
                
            voice_client = guild.voice_client
            if not voice_client or not voice_client.is_connected():
                continue
                
            # Check if the user left the bot's voice channel
            if before.channel == voice_client.channel and after.channel != voice_client.channel:
                # User left the bot's channel
                remaining_members = [m for m in voice_client.channel.members if not m.bot]
                
                if not remaining_members:
                    # No human users left, start immediate disconnect check
                    logger.info(f"All users left voice channel in guild {guild_id}, starting disconnect check")
                    text_channel = state.get("text_channel")
                    if text_channel:
                        try:
                            await text_channel.send("👋 Everyone left the voice channel. Disconnecting now!")
                        except Exception as e:
                            logger.error(f"Failed to send leave message: {e}")
                    
                    # Cancel existing auto-disconnect task and start immediate disconnect
                    if state.get("auto_disconnect_task") and not state["auto_disconnect_task"].done():
                        state["auto_disconnect_task"].cancel()
                    
                    await voice_client.disconnect()
                    bot.music_state.pop(guild_id, None)
                    return

    bot.tree.add_command(music_group)
    logger.info("✅ Music commands loaded successfully with Spotify integration and enhanced auto-disconnect")