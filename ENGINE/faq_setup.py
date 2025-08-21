#!/usr/bin/env python3
"""
FAQ Setup Helper Script for JiNsX AI Bot

This script helps you configure FAQ channels and manage FAQ entries.
"""

import discord
import json
import os

def get_channel_id_from_message():
    """Helper to get channel ID when a user types a message"""
    print("\n🔧 FAQ Channel Setup Helper")
    print("=" * 40)
    print("To set up FAQ channels:")
    print("1. Go to your Discord server")
    print("2. Right-click on the channel where you want FAQ to work")
    print("3. Click 'Copy Channel ID' (you need Developer Mode enabled)")
    print("4. Paste the channel ID below")
    print("\n💡 To enable Developer Mode:")
    print("   Discord Settings > Advanced > Developer Mode = ON")
    print("\nChannels where FAQ should work (press Enter when done):")
    
    channels = []
    while True:
        channel_id = input(f"Channel #{len(channels) + 1} ID (or press Enter to finish): ").strip()
        if not channel_id:
            break
        try:
            channel_id = int(channel_id)
            channels.append(channel_id)
            print(f"✅ Added channel ID: {channel_id}")
        except ValueError:
            print("❌ Invalid channel ID. Please enter numbers only.")
    
    return channels

def update_faq_config(channel_ids):
    """Update the FAQ configuration in eventhandler.py"""
    try:
        # Read the current eventhandler.py
        with open('eventhandler.py', 'r') as f:
            content = f.read()
        
        # Find and replace the FAQ_CHANNELS configuration
        start_marker = "FAQ_CHANNELS = ["
        end_marker = "]"
        
        start_idx = content.find(start_marker)
        if start_idx == -1:
            print("❌ Could not find FAQ_CHANNELS in eventhandler.py")
            return False
        
        end_idx = content.find(end_marker, start_idx) + 1
        
        # Create new configuration
        new_config = "FAQ_CHANNELS = [\n"
        for channel_id in channel_ids:
            new_config += f"    {channel_id},  # FAQ Channel\n"
        new_config += "]"
        
        # Replace the configuration
        new_content = content[:start_idx] + new_config + content[end_idx:]
        
        # Write back to file
        with open('eventhandler.py', 'w') as f:
            f.write(new_content)
        
        print(f"✅ Updated eventhandler.py with {len(channel_ids)} FAQ channels")
        return True
        
    except Exception as e:
        print(f"❌ Error updating configuration: {e}")
        return False

def show_current_faqs():
    """Show current FAQ entries"""
    try:
        if not os.path.exists('faq.json'):
            print("📋 No FAQ entries found. Use '/ai add_faq' command to add some!")
            return
        
        with open('faq.json', 'r') as f:
            faqs = json.load(f)
        
        if not faqs:
            print("📋 FAQ file is empty. Use '/ai add_faq' command to add entries!")
            return
        
        print(f"\n📋 Current FAQ Entries ({len(faqs)} total):")
        print("=" * 50)
        for i, faq in enumerate(faqs, 1):
            print(f"\n{i}. Q: {faq['question']}")
            print(f"   A: {faq['answer'][:100]}{'...' if len(faq['answer']) > 100 else ''}")
        
    except Exception as e:
        print(f"❌ Error reading FAQ file: {e}")

if __name__ == "__main__":
    print("🤖 JiNsX AI Bot - FAQ Setup Helper")
    print("=" * 40)
    
    while True:
        print("\nWhat would you like to do?")
        print("1. Set up FAQ channels")
        print("2. View current FAQ entries")
        print("3. Exit")
        
        choice = input("\nEnter your choice (1-3): ").strip()
        
        if choice == "1":
            channel_ids = get_channel_id_from_message()
            if channel_ids:
                if update_faq_config(channel_ids):
                    print("\n🎉 FAQ channels configured successfully!")
                    print("🔄 Restart your bot to apply changes.")
                    print("💡 Use '/ai add_faq' command in Discord to add FAQ entries.")
                else:
                    print("\n❌ Failed to update configuration.")
            else:
                print("No channels specified.")
        
        elif choice == "2":
            show_current_faqs()
        
        elif choice == "3":
            print("👋 Goodbye!")
            break
        
        else:
            print("❌ Invalid choice. Please enter 1, 2, or 3.")
