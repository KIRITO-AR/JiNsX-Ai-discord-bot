# 🎯 Mention Commands System

## Overview

The JiNsX AI Bot now supports mention-based command execution! Users can mention the bot (`@JiNsX-Ai`) followed by a command to quickly access various features without using slash commands.

## How It Works

### Basic Usage
```
@JiNsX-Ai <command> [arguments]
```

### Examples
- `@JiNsX Ai ping` - Check bot latency
- `@JiNsX Ai joke` - Get a random joke
- `@JiNsX Ai roll 2d6` - Roll dice
- `@JiNsX Ai help` - Show mention commands help
- `@JiNsX Ai play despacito` - Play music (with guidance)
- `@JiNsX Ai Create meme video` - Create meme video from current channel
- `@JiNsX Ai Create meme video 15 messages` - Create video with 15 messages

## Available Commands

### 🎵 Music Commands
- `play` - Play music (requires song URL or search term)
- `pause` - Pause current music
- `resume` - Resume paused music
- `skip` - Skip to next song
- `next` - Skip to next song
- `stop` - Stop music playback
- `leave` - Leave voice channel
- `queue` - Show music queue
- `nowplaying` / `np` - Show currently playing song

### 🤖 AI Commands
- `ask` - Ask a question (requires question text)
- `summarize` - Summarize text (requires text to summarize)
- `translate` - Translate text (requires text and target language)
- `say` - Text-to-speech (requires text to say)
- `image` / `generate` - Generate image (requires description)
- `edit` - Edit image (requires image attachment and instructions)
- `meme` - Create meme (requires text for meme)
- `logo` - Design logo (requires company name and description)

### 🎮 Fun Commands
- `joke` - Get a random joke
- `quote` - Get a random quote
- `fact` - Get a random fact
- `roll` - Roll dice (requires dice notation like "2d6")
- `flip` - Flip a coin
- `8ball` - Magic 8-ball

### 🔧 Utility Commands
- `ping` - Check bot latency
- `serverinfo` - Show server information
- `userinfo` - Show user information
- `avatar` - Show user avatar
- `help` - Show mention commands help

### 🎬 Video Commands
- `video` / `memevideo` / `Create meme video` / `meme video` - Create meme video from recent messages
  - **Arguments:** Optional parameters like "15 messages", "30 seconds", "from #channel", "with AI", "no audio"
  - **Audio Styles:** Auto-detection based on content, or specify: default, epic, funny, dramatic, retro
  - **Examples:** 
    - `@JiNsX Ai Create meme video` - Default settings (10 messages, 21 seconds, with meme audio)
    - `@JiNsX Ai Create meme video 15 messages` - 15 messages, default duration
    - `@JiNsX Ai Create meme video 20 messages 30 seconds` - Custom count and duration
    - `@JiNsX Ai Create meme video from #general 15 messages` - From specific channel
    - `@JiNsX Ai Create meme video with AI` - Enable AI enhancements (captions, styling, auto-audio)
    - `@JiNsX Ai Create meme video no audio` - Create video without background audio

### 🎲 Games
- `tictactoe` - Start tic-tac-toe game
- `hangman` - Start hangman game
- `rps` - Rock, paper, scissors

## Implementation Details

### Files Modified/Created

1. **`mention_commands.py`** - Main mention command handler
   - `MentionCommandHandler` class
   - Command parsing and execution logic
   - Command aliases and parameter validation

2. **`main.py`** - Bot initialization
   - Added import for mention commands
   - Added setup call in `setup_hook()`

3. **`eventhandler.py`** - Message processing
   - Integrated mention command detection
   - Added fallback to AI processing if mention command fails

4. **`utility.py`** - Help system
   - Enhanced `botinfo` command to include mention commands
   - Added `mentions` command for dedicated mention help

### Command Processing Flow

1. **Message Received** - Bot receives a message
2. **Mention Detection** - Checks if bot is mentioned
3. **Command Parsing** - Parses the command and arguments
4. **Command Execution** - Executes the appropriate command
5. **Fallback** - If mention command fails, falls back to AI processing

### Command Types

- **Alias Commands** - Short commands that map to full slash commands
- **Direct Commands** - Commands that can be executed directly
- **Slash Commands** - Commands that redirect to slash command usage

## Features

### ✅ Implemented
- Command parsing and validation
- Basic command execution (ping, joke, flip, roll, help)
- **Full music system** (play, pause, resume, skip, stop, leave, queue, nowplaying)
- **Full video system** (Create meme video with parameters and AI enhancements)
- **AI-enhanced video generation** (captions, styling, sentiment analysis)
- **Meme audio generation** (multiple styles: default, epic, funny, dramatic, retro)
- **Auto-audio detection** (AI analyzes content to choose best audio style)
- Help system integration
- Fallback to AI processing
- Parameter validation
- Error handling
- **Universal welcome system** (works regardless of verification settings)

### 🔄 Partial Implementation
- AI commands (guidance only)
- Utility commands (ping and help implemented)
- Games (guidance only)

### 📋 Future Enhancements
- Full command execution for all commands
- Slash command simulation
- Advanced parameter parsing
- Command history
- Custom aliases per server

## Usage Examples

### Basic Commands
```
@JiNsX-Ai ping
@JiNsX-Ai joke
@JiNsX-Ai flip
@JiNsX-Ai help
```

### Commands with Parameters
```
@JiNsX Ai roll 2d6
@JiNsX Ai play despacito
@JiNsX Ai ask what is artificial intelligence?
@JiNsX Ai image a beautiful sunset
```

### Music Commands (Full Functionality)
```
@JiNsX Ai play despacito
@JiNsX Ai pause
@JiNsX Ai resume
@JiNsX Ai skip
@JiNsX Ai stop
@JiNsX Ai leave
@JiNsX Ai queue
@JiNsX Ai nowplaying
```

### Video Commands (Full Functionality)
```
@JiNsX Ai Create meme video
@JiNsX Ai Create meme video 15 messages
@JiNsX Ai Create meme video with AI
@JiNsX Ai Create meme video no audio
@JiNsX Ai Create meme video 20 messages 30 seconds with AI
@JiNsX Ai Create meme video epic audio
@JiNsX Ai Create meme video funny audio
```

### Getting Help
```
@JiNsX-Ai help
/util mentions
/util botinfo
```

## Error Handling

The system includes comprehensive error handling:
- Invalid commands return helpful error messages
- Missing parameters provide usage examples
- Failed executions fall back to AI processing
- All errors are logged for debugging

## Integration with Existing Systems

- **AI Processing** - Falls back to AI if mention command fails
- **Leveling System** - Still awards XP for mention commands
- **Moderation** - Still applies moderation checks
- **FAQ System** - Still works for non-command mentions

## Technical Notes

- Mention commands are processed before AI processing
- Commands are case-insensitive
- Supports both `<@bot_id>` and `<@!bot_id>` mention formats
- Integrates seamlessly with existing slash command system
- Maintains backward compatibility
- **Optimized Gemini AI configuration** with proper error handling
- **Enhanced multimodal processing** for images, videos, and audio
- **Universal welcome system** with smart channel detection

## Troubleshooting

### Common Issues
1. **Command not recognized** - Check spelling and use `/util mentions` for help
2. **Missing parameters** - Follow the usage examples provided
3. **No response** - Check bot permissions in the channel
4. **Falls back to AI** - Mention command failed, AI processing took over

### Debug Information
- All mention command processing is logged
- Check bot logs for detailed error information
- Use `/util botinfo` to verify system status
- **Video generation logs** show audio processing and AI enhancement status
- **Welcome system logs** show channel detection and message delivery
- **AI configuration logs** show model initialization and fallback status
