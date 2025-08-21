# Multi-Server Bot Configuration

## Overview
Your JINSX AI Bot is now fully configured for unlimited multi-server usage! The bot can be invited to and used across multiple Discord servers simultaneously without any restrictions.

## Key Features for Multi-Server Support

### ✅ **Rate Limiting Protection**
- Added comprehensive rate limiting handler with exponential backoff
- Prevents Discord API 429 errors across all servers
- Smart retry logic for failed requests

### ✅ **Guild-Isolated Data Storage**
- Each server (guild) has its own isolated data:
  - Music queues per server
  - Leveling system per server  
  - Memory and conversation history per server
  - Personality settings per server
  - FAQ entries per server

### ✅ **Database Architecture**
- **Supabase**: Primary database with guild-based isolation
- **JSON Fallback**: Automatic fallback if Supabase is unavailable
- All operations include `guild_id` for proper server separation

### ✅ **Scalable Command System**
- All slash commands work independently per server
- Admin commands respect server permissions
- Music system maintains separate queues per server
- AI tools and personality settings are server-specific

## Configuration for Multiple Servers

### 1. **No Channel Restrictions**
```python
# In eventhandler.py - FAQ works in ALL channels across ALL servers
FAQ_CHANNELS = []  # Empty = no restrictions
```

### 2. **Guild-Based Music Queues**
```python
# Each server gets its own music queue
self.song_queues = {}  # guild_id -> queue
self.music_state = {}  # guild_id -> state
```

### 3. **Server-Isolated Memory**
- Conversations are stored per `guild_id + user_id`
- Each server maintains separate AI personality
- Learning patterns are server-specific

## Deployment Instructions

### 1. **Invite Bot to Multiple Servers**
Use this invite URL with necessary permissions:
```
https://discord.com/api/oauth2/authorize?client_id=YOUR_BOT_ID&permissions=8&scope=bot%20applications.commands
```

### 2. **Required Permissions**
- Administrator (for all features)
- Or specific permissions:
  - Send Messages
  - Use Slash Commands
  - Embed Links
  - Attach Files
  - Connect to Voice
  - Speak in Voice
  - Manage Messages

### 3. **Environment Variables**
```env
DISCORD_TOKEN=your_bot_token
GEMINI_API_KEY=your_gemini_key
SUPABASE_URL=your_supabase_url
SUPABASE_KEY=your_supabase_key
```

## Database Schema (Supabase)

All tables include `guild_id` for server isolation:

```sql
-- Examples of guild-isolated tables
CREATE TABLE user_levels (
    id SERIAL PRIMARY KEY,
    guild_id TEXT NOT NULL,
    user_id TEXT NOT NULL,
    level INTEGER DEFAULT 1,
    xp INTEGER DEFAULT 0
);

CREATE TABLE faq_entries (
    id SERIAL PRIMARY KEY,
    guild_id TEXT NOT NULL,
    question TEXT NOT NULL,
    answer TEXT NOT NULL
);

CREATE TABLE memory_entries (
    id SERIAL PRIMARY KEY,
    guild_id TEXT NOT NULL,
    user_id TEXT NOT NULL,
    content TEXT NOT NULL,
    created_at TIMESTAMP DEFAULT NOW()
);
```

## Testing Multi-Server Setup

1. **Invite bot to multiple test servers**
2. **Verify isolated functionality:**
   - Different music queues per server
   - Separate leveling systems
   - Independent AI personalities
   - Server-specific admin commands

3. **Check rate limiting:**
   - Use bot heavily across multiple servers
   - Monitor for 429 errors (should be handled gracefully)

## Monitoring and Maintenance

### Health Checks
- Health endpoint: `http://your-bot-url/health`
- Logs show multi-server activity
- Rate limit statistics available

### Performance Optimization
- Rate limiting prevents API overuse
- Efficient database queries with guild indexing
- Automatic cleanup of old data

## Troubleshooting

### Common Issues
1. **Rate Limiting**: Fixed with new rate limiting handler
2. **Permission Errors**: Check bot permissions in each server
3. **Database Conflicts**: All data is guild-isolated
4. **Memory Usage**: Automatic cleanup prevents memory leaks

### Support Commands
```bash
# Check bot status
/utility ping

# View server-specific settings
/admin settings

# Debug memory usage (admin only)
/admin debug
```

## Security Notes

- Bot token and API keys are secured
- Each server only sees its own data
- Admin commands require proper permissions
- Rate limiting prevents abuse

Your bot is now ready for unlimited multi-server deployment! 🚀
