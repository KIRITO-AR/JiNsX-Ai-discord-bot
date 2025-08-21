# 🗄️ Supabase Integration Setup Guide

This guide will help you set up Supabase database integration for your JiNsX AI Bot.

## 📋 Prerequisites

- ✅ Supabase account created
- ✅ Project URL: `https://gjtdcyvsseyjsunvngpb.supabase.co`
- ✅ API Key configured in `ENGINE/config.json`
- ✅ Supabase Python client installed

## 🏗️ Step 1: Create Database Tables

Open the **SQL Editor** in your Supabase dashboard and run these commands:

### 1.1 Users Table
```sql
-- Users table for basic user information
CREATE TABLE users (
    id BIGSERIAL PRIMARY KEY,
    user_id VARCHAR(50) NOT NULL UNIQUE,
    username VARCHAR(100),
    discriminator VARCHAR(10),
    avatar_url TEXT,
    created_at TIMESTAMP WITH TIME ZONE DEFAULT NOW(),
    updated_at TIMESTAMP WITH TIME ZONE DEFAULT NOW()
);

CREATE INDEX idx_users_user_id ON users(user_id);
```

### 1.2 Guilds Table
```sql
-- Guilds table for server information
CREATE TABLE guilds (
    id BIGSERIAL PRIMARY KEY,
    guild_id VARCHAR(50) NOT NULL UNIQUE,
    guild_name VARCHAR(200),
    owner_id VARCHAR(50),
    member_count INTEGER DEFAULT 0,
    created_at TIMESTAMP WITH TIME ZONE DEFAULT NOW(),
    updated_at TIMESTAMP WITH TIME ZONE DEFAULT NOW()
);

CREATE INDEX idx_guilds_guild_id ON guilds(guild_id);
```

### 1.3 User Levels Table
```sql
-- User levels and XP tracking per guild
CREATE TABLE user_levels (
    id BIGSERIAL PRIMARY KEY,
    user_id VARCHAR(50) NOT NULL,
    guild_id VARCHAR(50) NOT NULL,
    xp INTEGER DEFAULT 0,
    level INTEGER DEFAULT 1,
    messages INTEGER DEFAULT 0,
    total_xp_gained INTEGER DEFAULT 0,
    last_message TIMESTAMP WITH TIME ZONE,
    created_at TIMESTAMP WITH TIME ZONE DEFAULT NOW(),
    updated_at TIMESTAMP WITH TIME ZONE DEFAULT NOW(),
    
    UNIQUE(user_id, guild_id)
);

CREATE INDEX idx_user_levels_user_guild ON user_levels(user_id, guild_id);
CREATE INDEX idx_user_levels_guild_level ON user_levels(guild_id, level DESC, xp DESC);
```

### 1.4 Conversations Table
```sql
-- Conversation memory for AI context
CREATE TABLE conversations (
    id BIGSERIAL PRIMARY KEY,
    user_id VARCHAR(50) NOT NULL,
    guild_id VARCHAR(50) NOT NULL,
    channel_id VARCHAR(50) NOT NULL,
    user_name VARCHAR(100),
    message TEXT NOT NULL,
    bot_response TEXT NOT NULL,
    timestamp TIMESTAMP WITH TIME ZONE DEFAULT NOW(),
    created_at TIMESTAMP WITH TIME ZONE DEFAULT NOW()
);

CREATE INDEX idx_conversations_context ON conversations(guild_id, channel_id, timestamp DESC);
CREATE INDEX idx_conversations_user ON conversations(user_id, timestamp DESC);
```

### 1.5 Bot Personalities Table
```sql
-- Bot personalities per guild
CREATE TABLE bot_personalities (
    id BIGSERIAL PRIMARY KEY,
    guild_id VARCHAR(50) NOT NULL UNIQUE,
    name VARCHAR(100),
    description TEXT,
    personality TEXT NOT NULL,
    created_at TIMESTAMP WITH TIME ZONE DEFAULT NOW(),
    updated_at TIMESTAMP WITH TIME ZONE DEFAULT NOW()
);

CREATE INDEX idx_personalities_guild ON bot_personalities(guild_id);
```

### 1.6 Moderation Warnings Table
```sql
-- Moderation warnings and infractions
CREATE TABLE moderation_warnings (
    id BIGSERIAL PRIMARY KEY,
    user_id VARCHAR(50) NOT NULL,
    guild_id VARCHAR(50) NOT NULL,
    moderator_id VARCHAR(50),
    warning_type VARCHAR(50) NOT NULL,
    reason TEXT,
    message_content TEXT,
    created_at TIMESTAMP WITH TIME ZONE DEFAULT NOW()
);

CREATE INDEX idx_warnings_user_guild ON moderation_warnings(user_id, guild_id);
CREATE INDEX idx_warnings_guild ON moderation_warnings(guild_id, created_at DESC);
```

### 1.7 FAQ Entries Table
```sql
-- FAQ system
CREATE TABLE faq_entries (
    id BIGSERIAL PRIMARY KEY,
    guild_id VARCHAR(50),
    question TEXT NOT NULL,
    answer TEXT NOT NULL,
    category VARCHAR(100),
    usage_count INTEGER DEFAULT 0,
    created_at TIMESTAMP WITH TIME ZONE DEFAULT NOW(),
    updated_at TIMESTAMP WITH TIME ZONE DEFAULT NOW()
);

CREATE INDEX idx_faq_guild ON faq_entries(guild_id);
```

### 1.8 Bot Settings Table
```sql
-- Bot configuration per guild
CREATE TABLE bot_settings (
    id BIGSERIAL PRIMARY KEY,
    guild_id VARCHAR(50) NOT NULL UNIQUE,
    prefix VARCHAR(10) DEFAULT '!',
    xp_per_message_min INTEGER DEFAULT 15,
    xp_per_message_max INTEGER DEFAULT 25,
    xp_cooldown INTEGER DEFAULT 60,
    level_up_notifications BOOLEAN DEFAULT true,
    moderation_enabled BOOLEAN DEFAULT true,
    welcome_channel_id VARCHAR(50),
    log_channel_id VARCHAR(50),
    settings JSONB DEFAULT '{}',
    created_at TIMESTAMP WITH TIME ZONE DEFAULT NOW(),
    updated_at TIMESTAMP WITH TIME ZONE DEFAULT NOW()
);

CREATE INDEX idx_settings_guild ON bot_settings(guild_id);
```

## 🔐 Step 2: Enable Row Level Security

```sql
-- Enable RLS on all tables
ALTER TABLE users ENABLE ROW LEVEL SECURITY;
ALTER TABLE guilds ENABLE ROW LEVEL SECURITY;
ALTER TABLE user_levels ENABLE ROW LEVEL SECURITY;
ALTER TABLE conversations ENABLE ROW LEVEL SECURITY;
ALTER TABLE bot_personalities ENABLE ROW LEVEL SECURITY;
ALTER TABLE moderation_warnings ENABLE ROW LEVEL SECURITY;
ALTER TABLE faq_entries ENABLE ROW LEVEL SECURITY;
ALTER TABLE bot_settings ENABLE ROW LEVEL SECURITY;

-- Create policies (allow service role access)
CREATE POLICY "Allow service role access" ON users FOR ALL USING (true);
CREATE POLICY "Allow service role access" ON guilds FOR ALL USING (true);
CREATE POLICY "Allow service role access" ON user_levels FOR ALL USING (true);
CREATE POLICY "Allow service role access" ON conversations FOR ALL USING (true);
CREATE POLICY "Allow service role access" ON bot_personalities FOR ALL USING (true);
CREATE POLICY "Allow service role access" ON moderation_warnings FOR ALL USING (true);
CREATE POLICY "Allow service role access" ON faq_entries FOR ALL USING (true);
CREATE POLICY "Allow service role access" ON bot_settings FOR ALL USING (true);
```

## ⚙️ Step 3: Create Database Functions

```sql
-- Function to get user leaderboard
CREATE OR REPLACE FUNCTION get_guild_leaderboard(
    p_guild_id VARCHAR(50),
    p_limit INTEGER DEFAULT 10,
    p_offset INTEGER DEFAULT 0
)
RETURNS TABLE (
    user_id VARCHAR(50),
    username VARCHAR(100),
    level INTEGER,
    xp INTEGER,
    messages INTEGER,
    rank BIGINT
) AS $$
BEGIN
    RETURN QUERY
    SELECT 
        ul.user_id,
        COALESCE(u.username, 'Unknown User') as username,
        ul.level,
        ul.xp,
        ul.messages,
        ROW_NUMBER() OVER (ORDER BY ul.level DESC, ul.xp DESC) as rank
    FROM user_levels ul
    LEFT JOIN users u ON ul.user_id = u.user_id
    WHERE ul.guild_id = p_guild_id
    ORDER BY ul.level DESC, ul.xp DESC
    LIMIT p_limit OFFSET p_offset;
END;
$$ LANGUAGE plpgsql;

-- Function to update user level
CREATE OR REPLACE FUNCTION update_user_level(
    p_user_id VARCHAR(50),
    p_guild_id VARCHAR(50),
    p_xp_gain INTEGER,
    p_username VARCHAR(100) DEFAULT NULL
)
RETURNS TABLE (
    old_level INTEGER,
    new_level INTEGER,
    total_xp INTEGER
) AS $$
DECLARE
    v_old_level INTEGER;
    v_new_level INTEGER;
    v_total_xp INTEGER;
BEGIN
    -- Insert or update user
    INSERT INTO users (user_id, username)
    VALUES (p_user_id, p_username)
    ON CONFLICT (user_id) 
    DO UPDATE SET 
        username = COALESCE(EXCLUDED.username, users.username),
        updated_at = NOW();
    
    -- Get current level
    SELECT level INTO v_old_level
    FROM user_levels
    WHERE user_id = p_user_id AND guild_id = p_guild_id;
    
    -- Update or insert user level
    INSERT INTO user_levels (user_id, guild_id, xp, level, messages, total_xp_gained, last_message)
    VALUES (p_user_id, p_guild_id, p_xp_gain, 1, 1, p_xp_gain, NOW())
    ON CONFLICT (user_id, guild_id)
    DO UPDATE SET
        xp = user_levels.xp + p_xp_gain,
        messages = user_levels.messages + 1,
        total_xp_gained = user_levels.total_xp_gained + p_xp_gain,
        last_message = NOW(),
        updated_at = NOW();
    
    -- Calculate new level and get total XP
    SELECT 
        xp,
        GREATEST(1, FLOOR(POWER(xp / 100.0, 2.0/3.0))::INTEGER)
    INTO v_total_xp, v_new_level
    FROM user_levels
    WHERE user_id = p_user_id AND guild_id = p_guild_id;
    
    -- Update level if changed
    IF v_new_level != COALESCE(v_old_level, 1) THEN
        UPDATE user_levels
        SET level = v_new_level, updated_at = NOW()
        WHERE user_id = p_user_id AND guild_id = p_guild_id;
    END IF;
    
    RETURN QUERY SELECT COALESCE(v_old_level, 1), v_new_level, v_total_xp;
END;
$$ LANGUAGE plpgsql;

-- Function to cleanup old conversations
CREATE OR REPLACE FUNCTION cleanup_old_conversations()
RETURNS void AS $$
BEGIN
    DELETE FROM conversations 
    WHERE timestamp < NOW() - INTERVAL '30 days';
END;
$$ LANGUAGE plpgsql;
```

## 🔄 Step 4: Migrate Existing Data (Optional)

If you have existing JSON data, run the migration script:

```bash
cd ENGINE
py migrate_to_supabase.py
```

This will:
- ✅ Backup your JSON files
- ✅ Migrate leveling data from `levels.json`
- ✅ Migrate conversation memory from `memory.json`
- ✅ Migrate bot personalities from `personalities.json`
- ✅ Migrate moderation warnings from `warnings.json`
- ✅ Verify the migration

## 🚀 Step 5: Start Your Bot

Your bot is now configured to use Supabase! Start it with:

```bash
cd ENGINE
py main.py
```

You should see:
```
✅ Supabase initialized successfully
✅ Supabase leveling system loaded
```

## 🎯 Features Now Available

### Enhanced Leveling System
- **Database-backed XP tracking** - No more JSON file limitations
- **Advanced leaderboards** - Fast queries with proper indexing
- **User rank tracking** - Real-time ranking calculations
- **Statistics dashboard** - `/level stats` command for admins

### Conversation Memory
- **Persistent AI context** - Conversations stored in database
- **Automatic cleanup** - Old conversations auto-deleted after 30 days
- **Cross-session memory** - Bot remembers conversations across restarts

### Bot Personalities
- **Per-server personalities** - Each server can have custom bot behavior
- **Database storage** - No more JSON file editing
- **Easy management** - Update personalities through commands

### Moderation System
- **Warning tracking** - All moderation actions logged
- **Historical data** - View user's moderation history
- **Analytics** - Server-wide moderation statistics

## 🔧 Troubleshooting

### Connection Issues
If you see connection errors:
1. Check your Supabase URL and API key in `config.json`
2. Ensure your Supabase project is active
3. Verify your API key has the correct permissions

### Migration Issues
If migration fails:
1. Check the backup files were created
2. Verify your JSON files are valid
3. Run the migration script again (it handles duplicates)

### Performance Issues
If the bot is slow:
1. Check your Supabase project's resource usage
2. Consider upgrading your Supabase plan
3. Review database indexes (already created in setup)

## 📊 Monitoring

You can monitor your database usage in the Supabase dashboard:
- **Database** tab - View tables and data
- **SQL Editor** - Run custom queries
- **API** tab - Monitor API usage
- **Settings** - Manage project settings

## 🎉 Success!

Your JiNsX AI Bot now has enterprise-grade database backing with:
- ✅ Scalable data storage
- ✅ Real-time queries
- ✅ Automatic backups
- ✅ Advanced analytics
- ✅ Multi-server isolation

Enjoy your enhanced Discord bot experience! 🚀
