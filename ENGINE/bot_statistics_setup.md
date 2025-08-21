# Bot Statistics Integration Setup

This guide explains how to set up real-time bot statistics for your JiNsX-AI Discord bot with the Python implementation.

## 🚀 Quick Setup

### 1. Environment Variables

Add these environment variables to your `.env` file or deployment platform:

```env
# Bot Statistics Configuration
BOT_STATS_API_URL=http://localhost:3001
BOT_STATS_API_KEY=your-secret-api-key-here

# Optional: API Server Configuration (if running embedded server)
BOT_STATS_API_PORT=3001
```

### 2. Running the Standalone API Server

You can run the API server separately from the bot:

```bash
cd ENGINE
python stats_api_server.py
```

To start your Discord bot:

```bash
cd ENGINE
python main.py
```

This will start:
- HTTP API server on port 3001
- WebSocket server on port 8080 (embedded in the same server)
- Automatic statistics persistence to `bot_stats.json`

### 3. Running with Embedded Server

The bot can also run its own embedded API server. This is automatically enabled when you set the environment variables.

### 4. Website Integration

Update your website's JavaScript to connect to the Python API:

```javascript
// Replace the API URL in your website
const API_BASE_URL = 'http://localhost:3001'; // Your API server URL
const WS_URL = 'ws://localhost:3001/ws';     // WebSocket URL

// Test the connection
fetch(`${API_BASE_URL}/api/stats`)
    .then(response => response.json())
    .then(data => console.log('Bot stats:', data));
```

## 📊 Statistics Tracked

The system automatically tracks:

### Real-time Counters
- **Active Users**: Number of users the bot can see
- **Total Servers**: Number of servers the bot is in  
- **Commands Used**: Every slash command and mention command
- **Messages Processed**: Every message the bot processes
- **AI Requests**: Gemini AI command usage
- **Music Requests**: Music play commands
- **Uptime**: Bot's current uptime percentage

### Automatic Events
- ✅ Bot joins a new server → `servers +1`
- ✅ Bot leaves a server → `servers -1`
- ✅ User sends a message → `messages +1`
- ✅ User uses a command → `commands +1`
- ✅ User uses `/ask` → `ai_requests +1`
- ✅ User uses `/music play` → `music_requests +1`
- ✅ Bot starts up → sync all stats
- ✅ Periodic updates every 60 seconds

## 🛠️ API Endpoints

### GET /api/stats
Get current bot statistics
```json
{
    "active_users": 1250,
    "total_servers": 89,
    "uptime": 99.7,
    "commands_used": 15420,
    "messages_processed": 89653,
    "ai_requests": 2341,
    "music_requests": 8923,
    "last_updated": 1703123456,
    "timestamp": 1703123456
}
```

### POST /api/stats
Update bot statistics (requires API key)
```json
{
    "active_users": 1250,
    "total_servers": 89,
    "uptime": 99.7
}
```

### POST /api/stats/increment
Increment specific counters (requires API key)
```json
{
    "type": "commands",
    "amount": 1
}
```

### WebSocket /ws
Real-time statistics updates
```json
{
    "type": "stats-update",
    "stats": { ... }
}
```

## 🔧 Configuration Options

### Custom API Server Settings

```python
# In your bot startup code
from bot_statistics import initialize_stats_manager

# Initialize with custom settings
stats_manager = initialize_stats_manager(
    api_base_url='https://your-api-server.com',
    api_key='your-secret-key'
)
```

### Disable Statistics

To disable statistics tracking, simply don't set the environment variables:
- `BOT_STATS_API_URL`
- `BOT_STATS_API_KEY`

The bot will continue to work normally without statistics.

### Custom Tracking

Add custom statistics tracking anywhere in your bot:

```python
from bot_statistics import get_stats_manager

# In any command or event handler
async def your_custom_function():
    stats_manager = get_stats_manager()
    if stats_manager:
        await stats_manager.increment_counter('commands')
        await stats_manager.update_stats(custom_metric=123)
```

## 🔒 Security

- **API Key**: Required for all POST requests
- **CORS**: Configured to allow your website domain
- **Rate Limiting**: Built-in error handling and retry logic
- **Data Persistence**: Statistics saved to file every 5 minutes

## 🚨 Troubleshooting

### Common Issues

1. **Statistics not updating**
   - Check that `BOT_STATS_API_URL` and `BOT_STATS_API_KEY` are set
   - Verify the API server is running and accessible
   - Check bot logs for connection errors

2. **API server won't start**
   - Ensure port 3001 is available
   - Check for firewall blocking the port
   - Verify all dependencies are installed

3. **WebSocket connection failed**
   - Check that the API server is running
   - Verify WebSocket URL is correct (`ws://your-server:3001/ws`)
   - Check browser console for errors

### Debug Commands

```bash
# Test the API server
curl http://localhost:3001/api/stats

# Check bot logs
tail -f bot.log | grep -i stats

# Test WebSocket connection
wscat -c ws://localhost:3001/ws
```

## 📈 Production Deployment

### Docker
```dockerfile
# Add to your Dockerfile
EXPOSE 3001
ENV BOT_STATS_API_PORT=3001
```

### Railway/Render
```yaml
# Add to railway.toml or render.yaml
services:
  - name: bot
    env:
      BOT_STATS_API_URL: https://your-bot.railway.app
      BOT_STATS_API_KEY: your-secret-key
      BOT_STATS_API_PORT: 3001
```

### Environment Variables for Production
```env
BOT_STATS_API_URL=https://your-domain.com
BOT_STATS_API_KEY=super-secret-production-key-here
BOT_STATS_API_PORT=3001
```

Your bot will now automatically track and report real-time statistics that your website can display! 🎉
