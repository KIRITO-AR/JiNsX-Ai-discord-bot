# 🤖 JiNsX AI Bot

A powerful, feature-rich Discord bot powered by Google's Gemini AI, offering music streaming, leveling systems, moderation, AI conversations, and much more!

## ✨ Features

### 🎵 **Music System**
- High-quality music streaming from YouTube
- Interactive player controls with buttons
- Queue management (add, skip, clear, shuffle)
- Now playing displays with progress tracking
- Per-server music queues

### 🧠 **AI Integration**
- **Gemini AI Conversations** - Natural language chat with multiple models
- **Image Analysis** - Describe and analyze images with AI captions
- **Video/Audio Processing** - Summarize media content with enhanced analysis
- **AI Image Generation** - Create images from text prompts
- **AI Image Editing** - Modify existing images
- **Code Generation** - Generate code in any language
- **Story Generation** - Interactive text adventures
- **AI Video Enhancement** - Generate meme videos with AI captions and styling
- **Content Sentiment Analysis** - Analyze message themes and suggest video styles
- **Multimodal Processing** - Handle text, images, videos, and audio seamlessly

### 🏆 **Leveling System**
- XP gain from messages (15-25 XP per message)
- Progressive level system with smart formula
- Beautiful level-up celebrations with milestones
- Server leaderboards with pagination
- User profiles with progress bars
- Anti-spam cooldown system (60 seconds)

### 🛡️ **Advanced Moderation**
- **Suspicious Link Detection** - Blocks scam/phishing links
- **Steam Gift Scam Protection** - Detects fake Steam gift links
- **@everyone Abuse Prevention** - Blocks mass mentions with suspicious content
- **Automatic Message Deletion** - Removes harmful content instantly
- **Admin Commands** - Kick, ban, and manage users

### 🔐 **Verification System**
- New member verification with button interaction
- Automatic role assignment for unverified users
- Welcome messages in verification channels
- Customizable verification flow

### 🎮 **Fun & Utility Commands**
- **Memes** - Random meme generation
- **Weather** - Real-time weather information
- **Bot Information** - Detailed bot stats and command list
- **FAQ System** - Automated frequently asked questions
- **Personality System** - Customizable bot personalities per server
- **Meme Video Generation** - Create videos from Discord messages with AI enhancements
- **Universal Welcome System** - Welcome new members regardless of verification settings

### 📊 **Analytics Dashboard**
- **Server Analytics** - Track messages, commands, voice activity
- **Time-based Reports** - View stats for 1d, 7d, 30d, 90d periods
- **User Activity Tracking** - Monitor member engagement
- **Channel Statistics** - Analyze channel usage patterns
- **Real-time Metrics** - Live server activity monitoring

### 🎯 **Interactive Games**
- **Trivia System** - Multiple categories with difficulty levels
- **Real-time Scoring** - Live leaderboards and competition
- **Urban Dictionary** - Look up slang terms and definitions
- **Advanced Search** - Search across messages, users, and files
- **Voice Statistics** - Track voice channel usage and activity

### 🧰 **AI Tools**
- **Document Analysis** - Analyze PDF, Excel, Word, CSV, TXT files
- **Text Analysis** - Sentiment, language detection
- **Translation** - Multi-language translation
- **Summarization** - Text and document summarization
- **Q&A System** - Answer questions from documents
- **Creative Writing** - Poems, stories, scripts
- **Video Content Analysis** - Extract and summarize video/audio content
- **Image Content Analysis** - Detailed image descriptions and analysis

## 🚀 Installation

### Prerequisites
- Python 3.8 or higher
- Discord Bot Token
- Google Gemini API Key

### Step 1: Clone the Repository
```bash
git clone https://github.com/yourusername/JINSX-AI-BOT.git
cd JINSX-AI-BOT
```

### Step 2: Install Dependencies
```bash
pip install -r requirements.txt
```

### Step 3: Configuration
Create a `ENGINE/config.json` file:
```json
{
    "token": "YOUR_DISCORD_BOT_TOKEN",
    "gemini_api_key": "YOUR_GEMINI_API_KEY"
}
```

### Step 4: Discord Bot Setup
1. Go to [Discord Developer Portal](https://discord.com/developers/applications)
2. Create a new application
3. Go to "Bot" section and create a bot
4. Copy the bot token to your config.json
5. Enable required intents:
   - ✅ Message Content Intent
   - ✅ Server Members Intent
   - ✅ Presence Intent

### Step 5: Google Gemini API Setup
1. Go to [Google AI Studio](https://aistudio.google.com/app/apikey)
2. Create a new API key
3. Copy the API key to your config.json

### Step 6: Bot Permissions
When inviting your bot, ensure it has these permissions:
- ✅ Send Messages
- ✅ Manage Messages (for moderation)
- ✅ Embed Links
- ✅ Attach Files
- ✅ Connect (for music)
- ✅ Speak (for music)
- ✅ Manage Roles (for verification)
- ✅ Use Slash Commands

### Step 7: Run the Bot
```bash
cd ENGINE
python main.py
```

## 🎯 Usage Guide

### Music Commands
```
/music play <song>     - Play a song or add to queue
/music skip           - Skip current song
/music stop           - Stop playback and disconnect
/music queue          - View current queue
/music clear          - Clear the queue
/music shuffle        - Shuffle the queue
```

### Leveling Commands
```
/level profile [user] - View level profile
/level leaderboard    - Server leaderboard
/level settings       - View leveling settings
/level reset <user>   - Reset user's level (Admin only)
```

### AI Commands
```
/ask <question>       - Chat with Gemini AI
/ai image_gen <prompt> - Generate AI images
/ai image_edit <prompt> - Edit uploaded images
/ai code <language> <description> - Generate code
/ai story <theme>     - Start interactive story
/ai translate <text>  - Translate text
/ai analyze_data <document> <query> - Analyze PDF, Excel, Word, CSV files
/memevideo [options]  - Create meme video with AI enhancements and meme audio
/aimodels             - List available AI models
/testai <prompt>      - Test AI functionality
```

### Moderation Commands
```
/admin kick <user>    - Kick a user
/admin ban <user>     - Ban a user
```

### Utility Commands
```
/util weather <city>  - Get weather information
/util botinfo         - Bot statistics and info
/meme                 - Generate random meme
/admin welcome [action] [channel] - Configure welcome system
```

### Analytics Commands
```
/analytics [timeframe] - View server analytics dashboard
```

### Games Commands
```
/trivia [category] [difficulty] [questions] - Start trivia game
/urban <term>         - Look up term on Urban Dictionary
/search <query> [limit] - Search server messages
/voice_stats          - Show voice channel statistics
```

## 🏗️ Architecture

### File Structure
```
JINSX-AI-BOT/
├── ENGINE/
│   ├── main.py           # Bot initialization and setup
│   ├── eventhandler.py   # Message processing and events
│   ├── music.py          # Music streaming system
│   ├── leveling.py       # XP and leveling system
│   ├── moderation.py     # Content moderation
│   ├── aitools.py        # AI-powered tools
│   ├── texthandler.py    # AI conversation handling
│   ├── verification.py   # Member verification system
│   ├── admin.py          # Administrative commands
│   ├── utility.py        # Utility commands
│   ├── fun.py            # Fun commands
│   ├── gemini.py         # Gemini AI integration
│   ├── gemini_config.py  # Optimized Gemini AI configuration
│   ├── personnality.py   # Personality system
│   ├── multimodule.py    # Multimodal content processing
│   ├── mention_commands.py # Mention-based command system
│   ├── video.py          # Video generation with AI enhancements
│   ├── analytics.py      # Analytics dashboard system
│   ├── games.py          # Interactive games and utilities
│   └── config.json       # Configuration file
├── requirements.txt      # Python dependencies
└── README.md            # This file
```

### Data Storage
- **levels.json** - User XP and level data
- **memory.json** - Conversation memory
- **personalities.json** - Custom bot personalities
- **warnings.json** - Moderation warnings
- **faq.json** - FAQ responses
- **analytics.json** - Server analytics data
- **games_data.json** - Games and trivia data

## 🔧 Configuration

### Leveling System
- **XP per message**: 15-25 (random)
- **Length bonus**: Up to 50% for longer messages
- **Cooldown**: 60 seconds between XP gains
- **Level formula**: XP = 100 × level^1.5

### Moderation Settings
- **Suspicious TLD detection**: Blocks known scam domains
- **Steam gift protection**: Detects fake Steam gift links
- **Mass mention protection**: Blocks @everyone with suspicious links
- **Auto-deletion**: Immediate removal of harmful content

### Music System
- **Audio quality**: High-quality streaming
- **Queue limit**: Unlimited songs per server
- **Timeout**: Auto-disconnect when alone in voice channel
- **Format support**: YouTube links and search queries

### Video Generation System
- **AI Enhancement**: Automatic captions and styling based on content analysis
- **Meme Audio Generation**: Dynamic meme-style background audio with multiple styles
- **Audio Styles**: Default, Epic, Funny, Dramatic, Retro, and Auto-detection
- **Multiple Visual Styles**: Modern, retro, dark, bubbly, neon themes
- **Smart Channel Detection**: Automatically finds the best channel for welcome messages
- **Universal Welcome**: Works regardless of verification settings

## 🛠️ Customization

### Adding Custom Personalities
Edit `ENGINE/personalities.json`:
```json
{
    "GUILD_ID": {
        "name": "Custom Bot",
        "description": "A helpful assistant",
        "personality": "Be friendly and helpful"
    }
}
```

### Configuring FAQ Channels
Edit `ENGINE/eventhandler.py`:
```python
FAQ_CHANNELS = [
    1234567890123456789,  # Your help channel ID
    9876543210987654321,  # Your support channel ID
]
```

### Setting Up Verification
1. Create an "Unverified" role
2. Create a verification channel named "verify", "verification", "welcome", or "join"
3. The bot will automatically handle new member verification

## 📊 Multi-Server Support

The bot is designed for **multi-server deployment**:
- ✅ **Independent data per server** (leveling, music queues, settings)
- ✅ **Concurrent user support** (multiple users can interact simultaneously)
- ✅ **Scalable architecture** (handles hundreds of servers)
- ✅ **Isolated configurations** (each server can have different settings)

## 🆕 Recent Improvements

### ✅ **Latest Updates (2024)**
- **🔧 Fixed Audio Issues** - Video generation now includes dynamic background audio
- **🤖 Enhanced AI Integration** - Optimized Gemini configuration with proper error handling
- **🎬 AI Video Enhancement** - Automatic captions and styling based on content analysis
- **👋 Universal Welcome System** - Welcomes new members regardless of verification settings
- **📱 Mention Commands** - Full mention-based command system with video generation
- **🛠️ Code Optimization** - Fixed indentation issues and improved error handling
- **🎵 Audio Generation** - Dynamic audio with fallback options for video creation
- **🎨 Multiple Video Styles** - Modern, retro, dark, bubbly, neon themes
- **📊 Smart Channel Detection** - Automatically finds the best channel for welcome messages

### 🚀 **Performance Improvements**
- **Faster AI Processing** - Optimized model loading and caching
- **Better Error Handling** - Comprehensive error recovery and fallbacks
- **Enhanced Logging** - Detailed logs for debugging and monitoring
- **Improved Stability** - Fixed import issues and module dependencies

## 🐛 Troubleshooting

### Common Issues

**Bot not responding:**
- Check bot permissions in server settings
- Ensure Message Content Intent is enabled
- Verify config.json has correct tokens

**Music not working:**
- Install FFmpeg: `pip install ffmpeg-python`
- Check voice channel permissions
- Ensure bot has Connect and Speak permissions

**AI features not working:**
- Verify Gemini API key is valid and has quota
- Check internet connection
- Ensure google-generativeai package is installed
- Check if gemini_config.py is properly configured
- Verify multimodule.py imports successfully

**Leveling not tracking:**
- Check if bot has Send Messages permission
- Verify the bot can see message content
- Ensure user isn't on cooldown (60 seconds)

### Logs
The bot provides detailed logging. Check console output for:
- ✅ Successful module loading
- 🔍 Message processing details
- ⚠️ Permission issues
- ❌ Error messages with stack traces

## 🤝 Contributing

1. Fork the repository
2. Create a feature branch (`git checkout -b feature/amazing-feature`)
3. Commit your changes (`git commit -m 'Add amazing feature'`)
4. Push to the branch (`git push origin feature/amazing-feature`)
5. Open a Pull Request

## 📝 License

This project is licensed under the MIT License - see the [LICENSE](LICENSE) file for details.

## 🙏 Acknowledgments

- **Discord.py** - Discord API wrapper
- **Google Gemini** - AI capabilities
- **yt-dlp** - YouTube audio extraction
- **FFmpeg** - Audio processing

## 📞 Support

- **Issues**: [GitHub Issues](https://github.com/yourusername/JINSX-AI-BOT/issues)
- **Discussions**: [GitHub Discussions](https://github.com/yourusername/JINSX-AI-BOT/discussions)
- **Discord**: Join our support server [here](https://discord.gg/your-server)

---

<div align="center">

**⭐ Star this repository if you found it helpful!**

Made with ❤️ by Arkaprava Das

</div>
