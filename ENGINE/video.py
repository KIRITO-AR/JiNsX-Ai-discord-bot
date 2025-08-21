# video_commands.py
# This module contains video generation commands for creating meme videos from Discord messages.

import discord
from discord import app_commands
import io
import os
import random
import asyncio
import logging
import tempfile
import subprocess
import requests
from PIL import Image, ImageDraw, ImageFont, ImageOps
from gemini_config import get_model, get_available_models

logging.basicConfig(level=logging.INFO)

# Meme sound configuration
MEME_SOUNDS = {
    "assets/Top 40+ Memes _ Popular Meme Clips for Video Editing _ Indian Memes _ Meme Templates _ No Copyright.mp3": {
        "name": "Popular Meme Clips",
        "duration": 180,  # 3 minutes
        "energy": "high",
        "mood": "funny",
        "themes": ["memes", "funny", "viral", "trending"],
        "best_for": ["positive", "humorous", "viral_content"]
    }
}

async def analyze_content_sentiment(messages: list, model_name: str = 'flash158bn') -> dict:
    """
    Analyze the sentiment and theme of messages to suggest video styling.
    
    Args:
        messages: List of message dictionaries
        model_name: The Gemini model to use
    
    Returns:
        dict: Analysis results with suggested styling
    """
    try:
        model = get_model(model_name)
        
        # Combine all messages for analysis
        all_text = " ".join([msg.get('message', '') for msg in messages])
        
        prompt = f"""
        Analyze these Discord messages and provide a JSON response with:
        1. overall_sentiment (positive, negative, neutral, mixed)
        2. dominant_theme (gaming, memes, casual, serious, etc.)
        3. suggested_style (modern, retro, dark, bubbly, neon)
        4. energy_level (low, medium, high)
        5. recommended_fps (0.5 to 2.0)
        
        Messages: "{all_text[:1000]}"
        
        Return only valid JSON.
        """
        
        response = model.generate_content(prompt)
        analysis = response.text.strip()
        
        # Try to parse JSON response
        import json
        try:
            result = json.loads(analysis)
            return result
        except json.JSONDecodeError:
            # Fallback to default analysis
            return {
                "overall_sentiment": "neutral",
                "dominant_theme": "casual",
                "suggested_style": "modern",
                "energy_level": "medium",
                "recommended_fps": 1.0
            }
            
    except Exception as e:
        logging.error(f"Content analysis failed: {e}")
        return {
            "overall_sentiment": "neutral",
            "dominant_theme": "casual",
            "suggested_style": "modern",
            "energy_level": "medium",
            "recommended_fps": 1.0
        }

async def generate_ai_enhanced_messages(messages: list, model_name: str = 'flash158bn') -> list:
    """
    Enhance messages with AI-generated captions and styling suggestions.
    
    Args:
        messages: List of message dictionaries
        model_name: The Gemini model to use
    
    Returns:
        list: Enhanced messages with AI-generated content
    """
    enhanced_messages = []
    
    for msg in messages:
        enhanced_msg = msg.copy()
        
        # Generate AI caption if message is short enough
        if len(msg.get('message', '')) < 100:
            enhanced_msg['ai_caption'] = await generate_ai_caption(msg.get('message', ''), model_name)
        else:
            enhanced_msg['ai_caption'] = msg.get('message', '')[:50]
        
        enhanced_messages.append(enhanced_msg)
    
    return enhanced_messages

async def analyze_content_for_meme_sound(messages: list, model_name: str = 'flash158bn') -> dict:
    """
    Analyze content to determine the best meme sound to use.
    
    Args:
        messages: List of message dictionaries
        model_name: The Gemini model to use
    
    Returns:
        dict: Analysis results with sound recommendations
    """
    try:
        model = get_model(model_name)
        
        # Combine all messages for analysis
        all_text = " ".join([msg.get('message', '') for msg in messages])
        
        prompt = f"""
        Analyze these Discord messages and provide a JSON response with:
        1. overall_sentiment (positive, negative, neutral, mixed)
        2. dominant_theme (gaming, memes, casual, serious, humor, drama, etc.)
        3. energy_level (low, medium, high)
        4. humor_level (none, mild, moderate, high)
        5. viral_potential (low, medium, high)
        6. recommended_sound_type (meme_clips, epic, funny, dramatic, retro, none)
        7. sound_intensity (subtle, moderate, intense)
        8. should_use_meme_sound (true/false)
        
        Messages: "{all_text[:1000]}"
        
        Return only valid JSON.
        """
        
        response = model.generate_content(prompt)
        analysis = response.text.strip()
        
        # Try to parse JSON response
        import json
        try:
            result = json.loads(analysis)
            return result
        except json.JSONDecodeError:
            # Fallback to default analysis
            return {
                "overall_sentiment": "neutral",
                "dominant_theme": "casual",
                "energy_level": "medium",
                "humor_level": "mild",
                "viral_potential": "medium",
                "recommended_sound_type": "meme_clips",
                "sound_intensity": "moderate",
                "should_use_meme_sound": True
            }
            
    except Exception as e:
        logging.error(f"Content analysis for meme sound failed: {e}")
        return {
            "overall_sentiment": "neutral",
            "dominant_theme": "casual",
            "energy_level": "medium",
            "humor_level": "mild",
            "viral_potential": "medium",
            "recommended_sound_type": "meme_clips",
            "sound_intensity": "moderate",
            "should_use_meme_sound": True
        }

def get_meme_sound_path(analysis: dict = None) -> tuple:
    """
    Get the appropriate meme sound file path based on analysis.
    
    Args:
        analysis: Content analysis results
    
    Returns:
        tuple: (sound_path, should_use, reason)
    """
    if not analysis:
        # Default to using meme sound
        return list(MEME_SOUNDS.keys())[0], True, "Default meme sound"
    
    # Check if we should use meme sound
    if not analysis.get('should_use_meme_sound', True):
        return None, False, "Content not suitable for meme sounds"
    
    # Get available meme sounds
    available_sounds = list(MEME_SOUNDS.keys())
    if not available_sounds:
        return None, False, "No meme sounds available"
    
    # For now, use the first available sound
    # In the future, this could be enhanced to select based on analysis
    sound_path = available_sounds[0]
    sound_info = MEME_SOUNDS[sound_path]
    
    # Check if the sound matches the content theme
    recommended_type = analysis.get('recommended_sound_type', 'meme_clips')
    if recommended_type in sound_info['themes'] or 'meme_clips' in recommended_type:
        return sound_path, True, f"Matches {recommended_type} theme"
    
    # Check energy level compatibility
    content_energy = analysis.get('energy_level', 'medium')
    if content_energy == sound_info['energy']:
        return sound_path, True, f"Energy level match: {content_energy}"
    
    # Check humor level
    humor_level = analysis.get('humor_level', 'mild')
    if humor_level in ['moderate', 'high'] and sound_info['mood'] == 'funny':
        return sound_path, True, f"Humor level match: {humor_level}"
    
    # Default fallback
    return sound_path, True, "Default selection"

def process_meme_audio_for_video(meme_sound_path: str, video_duration: float, 
                                analysis: dict = None, temp_dir: str = None) -> str:
    """
    Process meme audio file to fit video duration and content.
    
    Args:
        meme_sound_path: Path to the meme sound file
        video_duration: Duration of the video in seconds
        analysis: Content analysis results
        temp_dir: Temporary directory for processing
    
    Returns:
        str: Path to processed audio file
    """
    if not os.path.exists(meme_sound_path):
        logging.error(f"Meme sound file not found: {meme_sound_path}")
        return None
    
    try:
        # Create processed audio path
        processed_audio = os.path.join(temp_dir, "processed_meme_audio.wav")
        
        # Get sound info
        sound_info = MEME_SOUNDS.get(meme_sound_path, {})
        sound_duration = sound_info.get('duration', 180)
        
        # Determine audio processing parameters based on analysis
        volume = 0.3  # Default volume
        speed_factor = 1.0  # Default speed
        
        if analysis:
            intensity = analysis.get('sound_intensity', 'moderate')
            if intensity == 'subtle':
                volume = 0.15
            elif intensity == 'intense':
                volume = 0.5
                speed_factor = 1.2
            elif intensity == 'moderate':
                volume = 0.3
        
        # Calculate start time for audio (random start point for variety)
        max_start_time = max(0, sound_duration - video_duration)
        start_time = random.uniform(0, max_start_time) if max_start_time > 0 else 0
        
        # Process the audio with FFmpeg
        cmd = [
            "ffmpeg", "-y",
            "-i", meme_sound_path,
            "-ss", str(start_time),  # Start at random position
            "-t", str(video_duration),  # Duration to match video
            "-af", f"volume={volume},atempo={speed_factor}",  # Adjust volume and speed
            "-ar", "44100",  # Sample rate
            "-ac", "2",      # Stereo
            processed_audio
        ]
        
        logging.info(f"Processing meme audio: start={start_time}s, duration={video_duration}s, volume={volume}")
        result = subprocess.run(cmd, capture_output=True, text=True)
        
        if result.returncode != 0:
            logging.error(f"Audio processing failed: {result.stderr}")
            return None
        
        if not os.path.exists(processed_audio):
            logging.error(f"Processed audio file not created: {processed_audio}")
            return None
        
        logging.info(f"✅ Meme audio processed successfully: {processed_audio}")
        return processed_audio
        
    except Exception as e:
        logging.error(f"Error processing meme audio: {e}")
        return None

async def generate_fallback_audio(output_video: str, video_duration: float, temp_dir: str, audio_style: str = "default") -> str:
    """
    Generate fallback audio when meme sounds are not available or suitable.
    
    Args:
        output_video: Path to the video file
        video_duration: Duration of the video
        temp_dir: Temporary directory
    
    Returns:
        str: Path to final video with audio
    """
    try:
        # Try to use meme sounds first if available
        if MEME_SOUNDS:
            sound_path = list(MEME_SOUNDS.keys())[0]
            processed_audio_path = process_meme_audio_for_video(sound_path, video_duration, None, temp_dir)
            if processed_audio_path:
                # Add audio to video
                final_video = os.path.join(temp_dir, "final.mp4")
                cmd_audio = [
                    "ffmpeg", "-y",
                    "-i", output_video,
                    "-i", processed_audio_path,
                    "-c:v", "copy",
                    "-c:a", "aac",
                    "-shortest",
                    final_video
                ]
                
                logging.info("Adding meme audio to video...")
                result = subprocess.run(cmd_audio, capture_output=True, text=True)
                
                if result.returncode == 0:
                    logging.info("✅ Meme audio successfully added to video!")
                    return final_video
        
        # If meme sounds fail, use simple generated audio
        fallback_filter = generate_simple_audio_filter(video_duration, audio_style)
        fallback_audio_cmd = [
            "ffmpeg", "-y",
            "-f", "lavfi",
            "-i", fallback_filter,
            "-af", "volume=0.2,highpass=f=100,lowpass=f=2000",
            "-ar", "44100",
            "-ac", "2",
            os.path.join(temp_dir, "fallback_audio.wav")
        ]
        
        logging.info("Generating fallback audio...")
        fallback_result = subprocess.run(fallback_audio_cmd, capture_output=True, text=True)
        
        if fallback_result.returncode != 0 or not os.path.exists(os.path.join(temp_dir, "fallback_audio.wav")):
            logging.error(f"Fallback audio generation failed: {fallback_result.stderr}")
            return output_video  # Use video without audio
        
        # Add audio to video
        final_video = os.path.join(temp_dir, "final.mp4")
        cmd_audio = [
            "ffmpeg", "-y",
            "-i", output_video,
            "-i", os.path.join(temp_dir, "fallback_audio.wav"),
            "-c:v", "copy",
            "-c:a", "aac",
            "-shortest",
            final_video
        ]
        
        logging.info("Adding fallback audio to video...")
        result = subprocess.run(cmd_audio, capture_output=True, text=True)
        
        if result.returncode != 0:
            logging.warning(f"Failed to add fallback audio: {result.stderr}")
            return output_video  # Use video without audio
        
        logging.info("✅ Fallback audio successfully added to video!")
        return final_video
        
    except Exception as e:
        logging.error(f"Error generating fallback audio: {e}")
        return output_video

def generate_simple_audio_filter(video_duration: float, style: str = "default") -> str:
    """
    Generate simple audio filter without timeline options.
    
    Args:
        video_duration: Duration of the video in seconds
        style: Audio style ("default", "epic", "funny", "dramatic", "retro")
    
    Returns:
        str: FFmpeg audio filter string
    """
    if style == "epic":
        # Epic meme music with dramatic bass
        return f"sine=frequency=60:duration={video_duration},sine=frequency=120:duration={video_duration}"
    elif style == "funny":
        # Funny meme music with quirky sounds
        return f"sine=frequency=200:duration={video_duration},sine=frequency=400:duration={video_duration}"
    elif style == "dramatic":
        # Dramatic meme music with tension
        return f"sine=frequency=100:duration={video_duration},sine=frequency=150:duration={video_duration}"
    elif style == "retro":
        # Retro meme music with 8-bit style
        return f"sine=frequency=220:duration={video_duration},sine=frequency=440:duration={video_duration}"
    else:
        # Default meme music with good balance
        return f"sine=frequency=80:duration={video_duration},sine=frequency=160:duration={video_duration}"

def format_mentions(content, guild=None):
    """Convert Discord mention format to readable names."""
    # Match user mentions: <@123456789> or <@!123456789>
    import re
    
    # Format user mentions
    user_mentions = re.findall(r'<@!?(\d+)>', content)
    for user_id in user_mentions:
        if guild:
            member = guild.get_member(int(user_id))
            if member:
                display_name = member.display_name
                content = content.replace(f'<@{user_id}>', f'@{display_name}')
                content = content.replace(f'<@!{user_id}>', f'@{display_name}')
            else:
                content = content.replace(f'<@{user_id}>', f'@user')
                content = content.replace(f'<@!{user_id}>', f'@user')
        else:
            content = content.replace(f'<@{user_id}>', f'@user')
            content = content.replace(f'<@!{user_id}>', f'@user')
    
    # Format channel mentions: <#123456789>
    channel_mentions = re.findall(r'<#(\d+)>', content)
    for channel_id in channel_mentions:
        if guild:
            channel = guild.get_channel(int(channel_id))
            if channel:
                content = content.replace(f'<#{channel_id}>', f'#{channel.name}')
            else:
                content = content.replace(f'<#{channel_id}>', f'#channel')
        else:
            content = content.replace(f'<#{channel_id}>', f'#channel')
    
    # Format role mentions: <@&123456789>
    role_mentions = re.findall(r'<@&(\d+)>', content)
    for role_id in role_mentions:
        if guild:
            role = guild.get_role(int(role_id))
            if role:
                content = content.replace(f'<@&{role_id}>', f'@{role.name}')
            else:
                content = content.replace(f'<@&{role_id}>', f'@role')
        else:
            content = content.replace(f'<@&{role_id}>', f'@role')
            
    return content

def get_text_size(draw, text, font):
    """
    Return the (width, height) of the given text using the provided font.
    Uses textsize if available; otherwise falls back to textbbox.
    """
    try:
        return draw.textsize(text, font=font)
    except AttributeError:
        bbox = draw.textbbox((0, 0), text, font=font)
        return (bbox[2] - bbox[0], bbox[3] - bbox[1])

def fetch_avatar(avatar_url, size=(80,80)):
    """
    Download an avatar image from the given URL, resize it, and crop it to a circle.
    Returns a PIL Image with transparency.
    """
    try:
        response = requests.get(avatar_url)
        response.raise_for_status()
        avatar_img = Image.open(io.BytesIO(response.content)).convert("RGBA")
        avatar_img = avatar_img.resize(size)
        # Create a circular mask.
        mask = Image.new("L", size, 0)
        mask_draw = ImageDraw.Draw(mask)
        mask_draw.ellipse((0, 0, size[0], size[1]), fill=255)
        avatar_img.putalpha(mask)
        return avatar_img
    except Exception as e:
        logging.error(f"Error fetching avatar: {e}")
        return None

def render_message_image(username: str, message: str, avatar_url: str = None, width: int = 640, 
                       height: int = 480, style: str = "modern", image_url: str = None, 
                       is_video: bool = False, ai_caption: str = None) -> Image.Image:
    """
    Render an image for a chat message with enhanced visual styling.
    
    Args:
        username: The username to display
        message: The message text
        avatar_url: URL to the user's avatar image
        width: Image width
        height: Image height
        style: Visual style ("modern", "retro", "dark", "bubbly", "neon")
        image_url: URL to an attached image/video (if any)
        is_video: Whether the attachment is a video/GIF
    """
    # Style presets
    styles = {
        "modern": {
            "bg": (245, 245, 250),
            "username_color": (59, 89, 152),
            "text_color": (33, 33, 33),
            "accent": (66, 133, 244),
            "shadow": True
        },
        "retro": {
            "bg": (255, 248, 231),
            "username_color": (217, 72, 15),
            "text_color": (94, 65, 47),
            "accent": (217, 72, 15),
            "shadow": False
        },
        "dark": {
            "bg": (33, 33, 33),
            "username_color": (250, 250, 250),
            "text_color": (220, 220, 220),
            "accent": (86, 156, 214),
            "shadow": True
        },
        "bubbly": {
            "bg": (255, 255, 255),
            "username_color": (77, 144, 254),
            "text_color": (40, 40, 40),
            "accent": (77, 144, 254),
            "bubble": True
        },
        "neon": {
            "bg": (20, 20, 35),
            "username_color": (255, 41, 117),
            "text_color": (240, 240, 255),
            "accent": (41, 240, 255),
            "glow": True
        }
    }
    
    # Use the selected style or default to modern
    style_config = styles.get(style, styles["modern"])
    
    # Create the base image
    img = Image.new("RGB", (width, height), color=style_config["bg"])
    draw = ImageDraw.Draw(img)
    
    # Load fonts (fallback to default if not available)
    try:
        font_username = ImageFont.truetype("assets/fonts/arialbd.ttf", 38)
        font_message = ImageFont.truetype("assets/fonts/arial.ttf", 30)
    except Exception:
        font_username = ImageFont.load_default()
        font_message = ImageFont.load_default()
    
    # Initial positioning
    x_offset = 20
    y_offset = 20
    
    # If an avatar URL is provided, fetch and paste the avatar
    avatar_size = (100, 100)
    avatar_padding = 20
    if avatar_url:
        avatar_img = fetch_avatar(avatar_url, size=avatar_size)
        if avatar_img:
            if style_config.get("glow"):
                # Add glow effect to avatar for neon style
                glow = Image.new("RGBA", (avatar_size[0]+10, avatar_size[1]+10), (0, 0, 0, 0))
                glow_draw = ImageDraw.Draw(glow)
                glow_draw.ellipse((0, 0, avatar_size[0]+10, avatar_size[1]+10), 
                                 fill=style_config["accent"])
                img.paste(glow, (avatar_padding-5, avatar_padding-5), mask=glow)
                
            img.paste(avatar_img, (avatar_padding, avatar_padding), mask=avatar_img)
            x_offset += avatar_img.width + avatar_padding
    
    # Draw username with style
    if style_config.get("shadow") and not style_config.get("glow"):
        # Add shadow effect
        draw.text((x_offset+2, y_offset+2), username, fill=(0, 0, 0, 128), font=font_username)
    
    if style_config.get("glow"):
        # Add glow effect for neon style
        for offset in range(3, 0, -1):
            alpha = 90 - (offset * 30)
            draw.text((x_offset-offset, y_offset), username, 
                     fill=(*style_config["accent"], alpha), font=font_username)
            draw.text((x_offset+offset, y_offset), username, 
                     fill=(*style_config["accent"], alpha), font=font_username)
    
    draw.text((x_offset, y_offset), username, fill=style_config["username_color"], font=font_username)
    
    # Determine layout based on whether there's an image or not
    has_image = image_url is not None
    
    # Calculate starting y position for text content
    text_start_y = y_offset + 60
    text_width = width - x_offset - 20
    
    # Handle attached image if present
    if has_image:
        try:
            # Load the image (from URL or local path)
            if image_url.startswith(('http://', 'https://')):
                response = requests.get(image_url)
                response.raise_for_status()
                attached_img = Image.open(io.BytesIO(response.content))
            else:
                attached_img = Image.open(image_url)
            
            # Calculate image size to fit within the message area
            # Maximum dimensions while maintaining aspect ratio
            max_img_width = width - x_offset - 40
            max_img_height = 200  # Limit height to leave room for text
            
            # Calculate scaled dimensions
            img_width, img_height = attached_img.size
            scale = min(max_img_width/img_width, max_img_height/img_height)
            new_width = int(img_width * scale)
            new_height = int(img_height * scale)
            
            # Resize the image
            attached_img = attached_img.resize((new_width, new_height), Image.LANCZOS)
            
            # Draw border around image based on style
            if style_config.get("bubble"):
                # Create a rounded rectangle background for the image
                img_bg = Image.new("RGBA", (new_width + 10, new_height + 10), (240, 240, 250, 255))
                img_mask = Image.new("L", (new_width + 10, new_height + 10), 0)
                img_mask_draw = ImageDraw.Draw(img_mask)
                img_mask_draw.rounded_rectangle((0, 0, new_width + 10, new_height + 10), radius=10, fill=255)
                
                # Paste the image onto the background
                img_bg.paste(attached_img, (5, 5))
                
                # Paste the result onto the main image
                img.paste(img_bg, (x_offset, text_start_y), mask=img_mask)
            else:
                # Simple border
                border_color = style_config["accent"]
                border_width = 3
                
                # Draw border
                border = Image.new("RGBA", (new_width + 2*border_width, new_height + 2*border_width), border_color)
                border.paste(attached_img, (border_width, border_width))
                
                # Paste onto main image
                img.paste(border, (x_offset, text_start_y))
            
            # Update text starting position to be below the image
            text_start_y += new_height + 20
            
            if is_video:
                # Create a translucent play button
                overlay_size = min(new_width, new_height) // 2
                play_button = Image.new("RGBA", (overlay_size, overlay_size), (0, 0, 0, 0))
                play_draw = ImageDraw.Draw(play_button)
                
                # Draw triangle (play button)
                center_x = overlay_size // 2
                center_y = overlay_size // 2
                radius = overlay_size // 3
                
                # Create a polygon for the triangle
                triangle_pts = [
                    (center_x - radius//2, center_y - radius),
                    (center_x - radius//2, center_y + radius),
                    (center_x + radius, center_y)
                ]
                
                # Draw a translucent circle behind the triangle
                play_draw.ellipse([0, 0, overlay_size, overlay_size], fill=(0, 0, 0, 128))
                # Draw the triangle in white
                play_draw.polygon(triangle_pts, fill=(255, 255, 255, 220))
                
                # Calculate position to center the play button on the image
                play_x = x_offset + (new_width - overlay_size) // 2
                play_y = text_start_y + (new_height - overlay_size) // 2
                
                # Paste the play button onto the image
                img.paste(play_button, (play_x, play_y), mask=play_button)
            
            # Update text starting position to be below the image
            text_start_y += new_height + 20
            
        except Exception as e:
            logging.error(f"Error processing attached image: {e}")
            # If image processing fails, just continue with text
    
    # Create message bubble or render text directly
    if style_config.get("bubble"):
        # Calculate text size for bubble
        max_text_width = width - x_offset - 40
        words = message.split()
        lines = []
        current_line = ""
        for word in words:
            test_line = current_line + " " + word if current_line else word
            w, _ = get_text_size(draw, test_line, font_message)
            if w <= max_text_width:
                current_line = test_line
            else:
                lines.append(current_line)
                current_line = word
        if current_line:
            lines.append(current_line)
        
        # Calculate bubble height
        line_height = get_text_size(draw, "Tg", font_message)[1] + 5
        bubble_height = (len(lines) * line_height) + 30
        bubble_width = min(max(get_text_size(draw, line, font_message)[0] for line in lines) + 40, max_text_width)
        
        # Draw bubble
        bubble_x = x_offset
        bubble_y = text_start_y
        bubble_radius = 20
        
        # Draw rounded rectangle
        draw.rounded_rectangle(
            (bubble_x, bubble_y, bubble_x + bubble_width, bubble_y + bubble_height),
            radius=bubble_radius,
            fill=(240, 240, 250)
        )
        
        # Draw text inside bubble
        text_x = bubble_x + 20
        text_y = bubble_y + 15
        for line in lines:
            draw.text((text_x, text_y), line, fill=style_config["text_color"], font=font_message)
            text_y += line_height
    else:
        # Standard text rendering
        max_text_width = width - x_offset - 20
        words = message.split()
        lines = []
        current_line = ""
        for word in words:
            test_line = current_line + " " + word if current_line else word
            w, _ = get_text_size(draw, test_line, font_message)
            if w <= max_text_width:
                current_line = test_line
            else:
                lines.append(current_line)
                current_line = word
        if current_line:
            lines.append(current_line)
        
        y_text = text_start_y
        for line in lines:
            if style_config.get("shadow"):
                draw.text((x_offset+1, y_text+1), line, fill=(0, 0, 0, 128), font=font_message)
            
            if style_config.get("glow"):
                for offset in range(2, 0, -1):
                    alpha = 90 - (offset * 30)
                    draw.text((x_offset-offset, y_text), line, 
                             fill=(*style_config["accent"], alpha), font=font_message)
            
            draw.text((x_offset, y_text), line, fill=style_config["text_color"], font=font_message)
            y_text += get_text_size(draw, line, font_message)[1] + 5
    
    # Add AI caption if provided
    if ai_caption and ai_caption != message:
        try:
            # Create a caption overlay at the bottom
            caption_height = 60
            caption_img = Image.new("RGBA", (width, caption_height), (0, 0, 0, 180))
            caption_draw = ImageDraw.Draw(caption_img)
            
            # Use a smaller font for caption
            try:
                caption_font = ImageFont.truetype("assets/fonts/arial.ttf", 24)
            except Exception:
                caption_font = ImageFont.load_default()
            
            # Center the caption text
            caption_bbox = caption_draw.textbbox((0, 0), ai_caption, font=caption_font)
            caption_width = caption_bbox[2] - caption_bbox[0]
            caption_x = (width - caption_width) // 2
            caption_y = (caption_height - (caption_bbox[3] - caption_bbox[1])) // 2
            
            # Draw caption with glow effect
            if style_config.get("glow"):
                for offset in range(2, 0, -1):
                    alpha = 90 - (offset * 30)
                    caption_draw.text((caption_x-offset, caption_y), ai_caption, 
                                     fill=(*style_config["accent"], alpha), font=caption_font)
            
            caption_draw.text((caption_x, caption_y), ai_caption, 
                             fill=(255, 255, 255, 255), font=caption_font)
            
            # Paste caption overlay at the bottom
            img.paste(caption_img, (0, height - caption_height), mask=caption_img)
            
        except Exception as e:
            logging.error(f"Error rendering AI caption: {e}")
    
    # Add finishing touches based on style
    if style == "retro":
        # Add a vintage filter
        overlay = Image.new("RGB", img.size, (250, 220, 180))
        img = Image.blend(img, overlay, 0.1)
    
    return img

async def generate_ai_caption(message_content: str, model_name: str = 'flash158bn') -> str:
    """
    Generate an AI-powered caption for a message using Gemini.
    
    Args:
        message_content: The original message content
        model_name: The Gemini model to use
    
    Returns:
        str: Enhanced caption or original message if AI fails
    """
    try:
        model = get_model(model_name)
        prompt = f"""
        Analyze this Discord message and create a short, engaging caption (max 50 characters) 
        that captures its essence for a meme video. Keep it fun and meme-worthy:
        
        Message: "{message_content}"
        
        Return only the caption, nothing else.
        """
        
        response = model.generate_content(prompt)
        caption = response.text.strip()
        
        # Ensure caption isn't too long
        if len(caption) > 50:
            caption = caption[:47] + "..."
        
        return caption if caption else message_content[:50]
        
    except Exception as e:
        logging.error(f"AI caption generation failed: {e}")
        return message_content[:50]

async def generate_video_from_images(image_paths: list, fps: float = 1.0, add_audio: bool = True, 
                                   messages: list = None, analysis: dict = None, audio_style: str = "auto") -> io.BytesIO:
    """
    Use FFmpeg to combine a sequence of images into a video.
    
    Args:
        image_paths: List of paths to image files
        fps: Frames per second (controls video speed)
        add_audio: Whether to add audio to the video
        messages: List of messages for content analysis
        analysis: Pre-computed content analysis
    
    Returns:
        io.BytesIO: Buffer containing the video data
    """
    if not image_paths:
        raise ValueError("No image paths provided")
    
    # Check if FFmpeg is available
    try:
        subprocess.run(["ffmpeg", "-version"], check=True, capture_output=True)
    except (subprocess.CalledProcessError, FileNotFoundError):
        raise RuntimeError("FFmpeg is not installed or not available in PATH. Please install FFmpeg to use video generation features.")
    
    with tempfile.TemporaryDirectory() as temp_dir:
        try:
            output_video = os.path.join(temp_dir, "video.mp4")
            
            # Ensure all image files exist
            for img_path in image_paths:
                if not os.path.exists(img_path):
                    raise FileNotFoundError(f"Image file not found: {img_path}")
            
            # Get the directory containing the images
            img_dir = os.path.dirname(image_paths[0])
            
            cmd = [
                "ffmpeg",
                "-y",  # Overwrite output file
                "-framerate", str(fps),
                "-i", os.path.join(img_dir, "frame_%03d.png"),
                "-c:v", "libx264",
                "-preset", "fast",  # Faster encoding
                "-crf", "28",       # Slightly lower quality for smaller files
                "-pix_fmt", "yuv420p",
                "-movflags", "+faststart",  # Optimize for web playback
                output_video
            ]
            
            logging.info(f"Running FFmpeg to generate video with {len(image_paths)} images at {fps} FPS...")
            result = subprocess.run(cmd, capture_output=True, text=True)
            
            if result.returncode != 0:
                logging.error(f"FFmpeg error: {result.stderr}")
                raise RuntimeError(f"FFmpeg failed to generate video: {result.stderr}")
            
            if not os.path.exists(output_video):
                raise RuntimeError("FFmpeg did not create the output video file")
            
            final_video = output_video
            
            # Generate audio for the video if requested
            if add_audio:
                try:
                    # Calculate video duration based on number of images and FPS
                    video_duration = len(image_paths) / fps
                    
                    # Also try to get actual duration from ffprobe as backup
                    duration_cmd = [
                        "ffprobe", "-v", "error", "-show_entries", "format=duration",
                        "-of", "default=noprint_wrappers=1:nokey=1", output_video
                    ]
                    duration_result = subprocess.run(duration_cmd, capture_output=True, text=True)
                    if duration_result.returncode == 0:
                        try:
                            actual_duration = float(duration_result.stdout.strip())
                            if actual_duration > 0:
                                video_duration = actual_duration
                        except ValueError:
                            pass  # Use calculated duration if ffprobe fails
                    
                    # Always try to use meme sounds first, then fallback to simple audio
                    if MEME_SOUNDS:
                        # Use meme sounds from assets
                        if analysis:
                            sound_path, should_use_meme_sound, reason = get_meme_sound_path(analysis)
                            
                            if should_use_meme_sound:
                                processed_audio_path = process_meme_audio_for_video(sound_path, video_duration, analysis, temp_dir)
                                if processed_audio_path:
                                    # Add audio to video
                                    final_video = os.path.join(temp_dir, "final.mp4")
                                    cmd_audio = [
                                        "ffmpeg", "-y",
                                        "-i", output_video,
                                        "-i", processed_audio_path,
                                        "-c:v", "copy",
                                        "-c:a", "aac",
                                        "-shortest",
                                        final_video
                                    ]
                                    logging.info("Adding meme audio to video...")
                                    result = subprocess.run(cmd_audio, capture_output=True, text=True)
                                    
                                    if result.returncode != 0:
                                        logging.warning(f"Failed to add meme audio: {result.stderr}")
                                        final_video = await generate_fallback_audio(output_video, video_duration, temp_dir, audio_style)
                                    else:
                                        logging.info("✅ Meme audio successfully added to video!")
                                else:
                                    logging.warning("Could not process meme audio. Falling back to simple audio.")
                                    final_video = await generate_fallback_audio(output_video, video_duration, temp_dir, audio_style)
                            else:
                                logging.info(f"Using simple audio. Reason: {reason}")
                                final_video = await generate_fallback_audio(output_video, video_duration, temp_dir, audio_style)
                        else:
                            # No analysis, try to use default meme sound
                            sound_path = list(MEME_SOUNDS.keys())[0]
                            processed_audio_path = process_meme_audio_for_video(sound_path, video_duration, None, temp_dir)
                            if processed_audio_path:
                                final_video = os.path.join(temp_dir, "final.mp4")
                                cmd_audio = [
                                    "ffmpeg", "-y",
                                    "-i", output_video,
                                    "-i", processed_audio_path,
                                    "-c:v", "copy",
                                    "-c:a", "aac",
                                    "-shortest",
                                    final_video
                                ]
                                logging.info("Adding default meme audio to video...")
                                result = subprocess.run(cmd_audio, capture_output=True, text=True)
                                
                                if result.returncode != 0:
                                    logging.warning(f"Failed to add default meme audio: {result.stderr}")
                                    final_video = await generate_fallback_audio(output_video, video_duration, temp_dir, audio_style)
                                else:
                                    logging.info("✅ Default meme audio successfully added to video!")
                            else:
                                final_video = await generate_fallback_audio(output_video, video_duration, temp_dir, audio_style)
                    else:
                        # No meme sounds available, use simple generated audio
                        final_video = await generate_fallback_audio(output_video, video_duration, temp_dir, audio_style)
                        
                except Exception as e:
                    logging.warning(f"Error generating audio: {e}")
                    final_video = output_video  # Use video without audio
            
            # Read the final video file
            with open(final_video, "rb") as f:
                video_data = f.read()
            
            if len(video_data) == 0:
                raise RuntimeError("Generated video file is empty")
            
            logging.info(f"Successfully generated video: {len(video_data)} bytes")
            return io.BytesIO(video_data)
            
        except Exception as e:
            logging.error(f"Error in video generation: {e}")
            raise

async def generate_meme_video(messages: list, duration: float = 21.0, use_ai: bool = False, 
                            ai_model: str = 'flash158bn', add_audio: bool = True, 
                            audio_style: str = "auto") -> io.BytesIO:
    """
    Generate a meme video from Discord messages.
    Creates one image per message, then uses FFmpeg to stitch them into a video (MP4).
    
    Args:
        messages (list): List of dicts with message data.
        duration (float): Total duration of the video in seconds (default 21.0).
    
    Returns:
        io.BytesIO: Buffer containing the final video.
    """
    if not messages or not isinstance(messages, list):
        raise ValueError("No messages provided or messages is not a list.")
    
    # AI enhancement if enabled
    analysis = None
    if use_ai:
        try:
            logging.info("Applying AI enhancements to messages...")
            messages = await generate_ai_enhanced_messages(messages, ai_model)
            
            # Analyze content for optimal styling
            analysis = await analyze_content_sentiment(messages, ai_model)
            suggested_style = analysis.get('suggested_style', 'modern')
            recommended_fps = analysis.get('recommended_fps', 1.0)
            
            logging.info(f"AI Analysis: Style={suggested_style}, FPS={recommended_fps}, Sentiment={analysis.get('overall_sentiment')}")
            
        except Exception as e:
            logging.error(f"AI enhancement failed, continuing without AI: {e}")
            use_ai = False
    
    # Handle meme sounds audio style
    if audio_style == "meme_sounds" and add_audio:
        try:
            logging.info("Analyzing content for meme sound selection...")
            if not analysis:
                analysis = await analyze_content_for_meme_sound(messages, ai_model)
            logging.info(f"Meme sound analysis: {analysis}")
        except Exception as e:
            logging.error(f"Meme sound analysis failed: {e}")
            analysis = None
    
    # Calculate frames per second based on message count and desired duration
    message_count = len(messages)
    fps = max(0.5, message_count / duration)  # Minimum 0.5 FPS
    
    # Override with AI-recommended FPS if available
    if use_ai and 'analysis' in locals():
        fps = analysis.get('recommended_fps', fps)
    
    logging.info(f"Generating video from {message_count} messages at {fps} FPS for {duration}s duration")
    
    with tempfile.TemporaryDirectory() as temp_dir:
        image_files = []
        successful_images = 0
        
        for i, msg in enumerate(messages):
            try:
                if not isinstance(msg, dict) or "name" not in msg or "message" not in msg:
                    logging.warning(f"Skipping invalid message at index {i}")
                    continue
                
                username = msg["name"]
                text = msg["message"]
                avatar_url = msg.get("avatar")
                image_url = msg.get("image_url")
                is_video = msg.get("is_video", False)
                
                # Format mentions if guild is available
                if "guild" in msg:
                    text = format_mentions(text, msg["guild"])
                
                # Enhanced rendering with visual styles
                # Use AI-suggested style if available, otherwise random
                style_choice = suggested_style if use_ai and 'suggested_style' in locals() else random.choice(["modern", "retro", "dark", "bubbly", "neon"])
                
                # Get AI caption if available
                ai_caption = msg.get('ai_caption') if use_ai else None
                
                if is_video and image_url:
                    # For videos and GIFs, try to extract a thumbnail frame
                    try:
                        # Use FFmpeg to extract a thumbnail frame from the video
                        thumbnail_path = os.path.join(temp_dir, f"thumb_{i}.png")
                        
                        # Download the video/GIF temporarily
                        video_path = os.path.join(temp_dir, f"temp_video_{i}.mp4")
                        response = requests.get(image_url, timeout=10)
                        response.raise_for_status()
                        with open(video_path, 'wb') as f:
                            f.write(response.content)
                        
                        # Extract a frame at 0.5 seconds
                        cmd = [
                            "ffmpeg",
                            "-y",
                            "-i", video_path,
                            "-ss", "00:00:00.5",
                            "-vframes", "1",
                            thumbnail_path
                        ]
                        result = subprocess.run(cmd, capture_output=True, text=True)
                        
                        # If thumbnail extraction successful, use it
                        if result.returncode == 0 and os.path.exists(thumbnail_path):
                            img = render_message_image(
                                username, 
                                text, 
                                avatar_url,
                                style=style_choice,
                                image_url=thumbnail_path,
                                is_video=True,  # Flag to add play button overlay
                                ai_caption=ai_caption
                            )
                        else:
                            # If failed, render without thumbnail
                            img = render_message_image(
                                username, 
                                text, 
                                avatar_url,
                                style=style_choice,
                                ai_caption=ai_caption
                            )
                    except Exception as e:
                        logging.error(f"Error processing video thumbnail: {e}")
                        # Fall back to regular rendering
                        img = render_message_image(
                            username, 
                            text, 
                            avatar_url,
                            style=style_choice,
                            ai_caption=ai_caption
                        )
                else:
                    # Regular image or text-only message
                    img = render_message_image(
                        username, 
                        text, 
                        avatar_url,
                        style=style_choice,
                        image_url=image_url if msg.get("has_image") else None,
                        ai_caption=ai_caption
                    )
                
                image_path = os.path.join(temp_dir, f"frame_{i:03d}.png")
                img.save(image_path, "PNG", optimize=True)
                image_files.append(image_path)
                successful_images += 1
                
                logging.info(f"Generated image {i+1}/{len(messages)} for {username}")
                
            except Exception as e:
                logging.error(f"Error generating image for message {i}: {e}")
                continue
        
        if not image_files:
            raise ValueError("No valid images were generated from messages.")
        
        logging.info(f"Successfully generated {successful_images}/{len(messages)} images")
        
        # Pass the fps parameter to ensure correct duration
        video_buffer = await generate_video_from_images(image_files, fps=fps, add_audio=add_audio, 
                                                      messages=messages, analysis=analysis, audio_style=audio_style)
        return video_buffer

def setup_video_commands(bot):
    """Setup video generation commands."""
    
    @bot.tree.command(name="memevideo", description="Create a meme video from recent messages in a channel with local meme sounds.")
    @app_commands.describe(
        channel="The channel to get messages from (defaults to current channel).",
        message_count="Number of messages to include (1-20, default 10).",
        duration="Video duration in seconds (5-60, default 21).",
        use_ai="Enable AI-powered enhancements (captions, styling, analysis, sound selection).",
        ai_model="AI model to use for enhancements.",
        add_audio="Add background audio to the video.",
        audio_style="Audio style for the video (auto, meme_sounds, default, epic, funny, dramatic, retro).",
        force_meme_sounds="Force use of meme sounds from assets (overrides AI analysis)."
    )
    async def create_meme_video(interaction: discord.Interaction, channel: discord.TextChannel = None, 
                               message_count: int = 10, duration: float = 21.0, 
                               use_ai: bool = False, ai_model: str = 'flash158bn', add_audio: bool = True,
                               audio_style: str = "auto", force_meme_sounds: bool = False):
        """Create a meme video from recent messages."""
        
        # Validate parameters
        if message_count < 1 or message_count > 20:
            await interaction.response.send_message("❌ Message count must be between 1 and 20.", ephemeral=True)
            return
        
        if duration < 5.0 or duration > 60.0:
            await interaction.response.send_message("❌ Duration must be between 5 and 60 seconds.", ephemeral=True)
            return
        
        # Validate AI model if AI is enabled
        if use_ai:
            available_models = get_available_models()
            if ai_model not in available_models:
                await interaction.response.send_message(f"❌ Invalid AI model. Available models: {', '.join(available_models[:5])}...", ephemeral=True)
                return
        
        # Validate audio style
        valid_audio_styles = ["auto", "meme_sounds", "default", "epic", "funny", "dramatic", "retro"]
        if audio_style not in valid_audio_styles:
            await interaction.response.send_message(f"❌ Invalid audio style. Available styles: {', '.join(valid_audio_styles)}", ephemeral=True)
            return
        
        # Use current channel if none specified
        target_channel = channel or interaction.channel
        
        # Check permissions
        if not target_channel.permissions_for(interaction.user).read_message_history:
            await interaction.response.send_message("❌ You don't have permission to read message history in that channel.", ephemeral=True)
            return
        
        try:
            await interaction.response.defer(thinking=True)
        except discord.errors.NotFound:
            return
        
        try:
            # Fetch recent messages
            messages = []
            async for message in target_channel.history(limit=message_count):
                # Skip bot messages and empty messages
                if message.author.bot or not message.content.strip():
                    continue
                
                # Get avatar URL
                avatar_url = str(message.author.display_avatar.url) if message.author.display_avatar else None
                
                # Check for attachments
                image_url = None
                is_video = False
                has_image = False
                
                if message.attachments:
                    attachment = message.attachments[0]
                    if attachment.content_type and attachment.content_type.startswith('image/'):
                        image_url = attachment.url
                        has_image = True
                    elif attachment.content_type and attachment.content_type.startswith('video/'):
                        image_url = attachment.url
                        is_video = True
                        has_image = True
                
                messages.append({
                    "name": message.author.display_name,
                    "message": message.content,
                    "avatar": avatar_url,
                    "image_url": image_url,
                    "is_video": is_video,
                    "has_image": has_image,
                    "guild": interaction.guild
                })
            
            if not messages:
                await interaction.followup.send("❌ No valid messages found to create a video from.", ephemeral=True)
                return
            
            # Reverse messages to show oldest first
            messages.reverse()
            
            logging.info(f"Starting video generation for {len(messages)} messages")
            
            # Handle meme sound logic
            if force_meme_sounds:
                audio_style = "meme_sounds"
                logging.info("Forcing meme sounds usage")
            
            # Generate the video
            video_buffer = await generate_meme_video(messages, duration=duration, use_ai=use_ai, ai_model=ai_model, add_audio=add_audio, audio_style=audio_style)
            
            # Check if video was generated successfully
            if not video_buffer or video_buffer.getvalue() == b'':
                await interaction.followup.send("❌ Failed to generate video. Please try again.", ephemeral=True)
                return
            
            # Create Discord file
            video_file = discord.File(video_buffer, filename="meme_video.mp4")
            
            # Create embed
            embed = discord.Embed(
                title="🎬 Meme Video Created!",
                description=f"Generated from {len(messages)} messages in {target_channel.mention}",
                color=discord.Color.purple()
            )
            embed.add_field(name="Duration", value=f"{duration}s", inline=True)
            embed.add_field(name="Messages", value=str(len(messages)), inline=True)
            embed.add_field(name="Channel", value=target_channel.mention, inline=True)
            # Determine audio display text
            if add_audio:
                if audio_style == "meme_sounds" or force_meme_sounds:
                    audio_text = "🎵 Local Meme Sounds"
                else:
                    audio_text = f"🔊 {audio_style.title()} (Fallback)"
            else:
                audio_text = "🔇 Disabled"
            
            embed.add_field(name="Audio", value=audio_text, inline=True)
            
            if use_ai:
                embed.add_field(name="🤖 AI Enhanced", value=f"Model: {ai_model}", inline=True)
                ai_features = "Captions • Styling • Analysis"
                if audio_style == "auto" or audio_style == "meme_sounds":
                    ai_features += " • Sound Selection"
                embed.add_field(name="AI Features", value=ai_features, inline=True)
            
            embed.set_footer(text=f"Created by {interaction.user.display_name}")
            embed.timestamp = interaction.created_at
            
            await interaction.followup.send(embed=embed, file=video_file)
            
        except Exception as e:
            logging.error(f"Error creating meme video: {e}")
            try:
                await interaction.followup.send(f"❌ An error occurred while creating the video: {str(e)}", ephemeral=True)
            except:
                pass

    @bot.tree.command(name="aimodels", description="List available AI models for video enhancement.")
    async def list_ai_models(interaction: discord.Interaction):
        """List available AI models."""
        try:
            available_models = get_available_models()
            
            # Create embed with model categories
            embed = discord.Embed(
                title="🤖 Available AI Models",
                description="Use these models with the `/memevideo` command's `ai_model` parameter",
                color=discord.Color.blue()
            )
            
            # Group models by type
            pro_models = [m for m in available_models if 'pro' in m.lower()]
            flash_models = [m for m in available_models if 'flash' in m.lower()]
            other_models = [m for m in available_models if 'pro' not in m.lower() and 'flash' not in m.lower()]
            
            if pro_models:
                embed.add_field(
                    name="🚀 Pro Models (High Quality)", 
                    value="\n".join(pro_models[:8]), 
                    inline=False
                )
            
            if flash_models:
                embed.add_field(
                    name="⚡ Flash Models (Fast)", 
                    value="\n".join(flash_models[:8]), 
                    inline=False
                )
            
            if other_models:
                embed.add_field(
                    name="🔧 Other Models", 
                    value="\n".join(other_models[:6]), 
                    inline=False
                )
            
            embed.add_field(
                name="💡 Recommended", 
                value="• `flash158bn` - Fast 8B model (default)\n• `flash15normal` - Fast processing\n• `pro15creative` - High creativity", 
                inline=False
            )
            
            embed.set_footer(text=f"Total models: {len(available_models)}")
            
            await interaction.response.send_message(embed=embed, ephemeral=True)
            
        except Exception as e:
            logging.error(f"Error listing AI models: {e}")
            await interaction.response.send_message("❌ Failed to list AI models.", ephemeral=True)

    @bot.tree.command(name="audiostreams", description="List available audio styles for video generation.")
    async def list_audio_styles(interaction: discord.Interaction):
        """List available audio styles."""
        try:
            embed = discord.Embed(
                title="🎵 Available Audio Styles",
                description="Use these styles with the `/memevideo` command's `audio_style` parameter",
                color=discord.Color.green()
            )
            
            styles = {
                "auto": "🤖 AI automatically chooses based on content analysis",
                "meme_sounds": "🎵 Use local meme sounds from assets folder",
                "default": "🎵 Simple generated audio (fallback)",
                "epic": "⚡ Simple generated audio (fallback)",
                "funny": "😂 Simple generated audio (fallback)",
                "dramatic": "🎭 Simple generated audio (fallback)",
                "retro": "🕹️ Simple generated audio (fallback)"
            }
            
            for style, description in styles.items():
                embed.add_field(
                    name=f"🎵 {style.title()}", 
                    value=description, 
                    inline=False
                )
            
            embed.add_field(
                name="💡 Usage", 
                value="• `/memevideo audio_style:epic` - Use epic style\n• `/memevideo audio_style:auto` - Let AI choose (default)", 
                inline=False
            )
            
            embed.set_footer(text="Audio styles enhance your meme videos!")
            
            await interaction.response.send_message(embed=embed, ephemeral=True)
            
        except Exception as e:
            logging.error(f"Error listing audio styles: {e}")
            await interaction.response.send_message("❌ Failed to list audio styles.", ephemeral=True)

    @bot.tree.command(name="memesounds", description="List available meme sounds and their properties.")
    async def list_meme_sounds(interaction: discord.Interaction):
        """List available meme sounds."""
        try:
            embed = discord.Embed(
                title="🎵 Available Local Meme Sounds",
                description="These local sounds are automatically selected by AI based on content analysis",
                color=discord.Color.purple()
            )
            
            for sound_path, sound_info in MEME_SOUNDS.items():
                # Extract filename from path
                filename = os.path.basename(sound_path)
                
                # Create description
                description = f"**Duration:** {sound_info['duration']}s\n"
                description += f"**Energy:** {sound_info['energy'].title()}\n"
                description += f"**Mood:** {sound_info['mood'].title()}\n"
                description += f"**Themes:** {', '.join(sound_info['themes'])}\n"
                description += f"**Best for:** {', '.join(sound_info['best_for'])}"
                
                embed.add_field(
                    name=f"🎵 {sound_info['name']}", 
                    value=description, 
                    inline=False
                )
            
            embed.add_field(
                name="💡 Usage", 
                value="• `/memevideo audio_style:meme_sounds` - Use local meme sounds\n• `/memevideo force_meme_sounds:true` - Force local meme sounds\n• AI automatically selects the best sound based on content", 
                inline=False
            )
            
            embed.set_footer(text=f"Total meme sounds: {len(MEME_SOUNDS)}")
            
            await interaction.response.send_message(embed=embed, ephemeral=True)
            
        except Exception as e:
            logging.error(f"Error listing meme sounds: {e}")
            await interaction.response.send_message("❌ Failed to list meme sounds.", ephemeral=True)

    @bot.tree.command(name="testai", description="Test AI functionality with a simple prompt.")
    @app_commands.describe(
        prompt="Test prompt to send to AI",
        model="AI model to test"
    )
    async def test_ai(interaction: discord.Interaction, prompt: str = "Hello, how are you?", model: str = 'flash158bn'):
        """Test AI functionality."""
        try:
            await interaction.response.defer(thinking=True)
            
            # Validate model
            available_models = get_available_models()
            if model not in available_models:
                await interaction.followup.send(f"❌ Invalid model. Use `/aimodels` to see available models.", ephemeral=True)
                return
            
            # Test AI
            ai_model = get_model(model)
            response = ai_model.generate_content(prompt)
            
            # Create embed
            embed = discord.Embed(
                title="🤖 AI Test Results",
                description=f"**Model:** {model}\n**Prompt:** {prompt}",
                color=discord.Color.green()
            )
            embed.add_field(name="Response", value=response.text[:1000] + "..." if len(response.text) > 1000 else response.text, inline=False)
            embed.set_footer(text=f"Tested by {interaction.user.display_name}")
            
            await interaction.followup.send(embed=embed, ephemeral=True)
            
        except Exception as e:
            logging.error(f"AI test failed: {e}")
            await interaction.followup.send(f"❌ AI test failed: {str(e)}", ephemeral=True)
