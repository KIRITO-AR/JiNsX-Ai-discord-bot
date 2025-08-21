"""
Multimodal Handler Module
Optimized handler for processing text, images, videos, and audio using Gemini AI.
"""

import os
import logging
import asyncio
import tempfile
import subprocess
from typing import Optional, Dict, Any, List
from pathlib import Path

import discord
import aiohttp
from PIL import Image
import io

# Import optimized Gemini configuration
from gemini_config import get_model, get_model_info, get_available_models, DEFAULT_MODEL, FAST_MODEL, VISION_MODEL

# Import rate limiting handler
from rate_limit_handler import safe_edit_message, safe_reply_message, safe_delete_message, safe_send_message

# Configure logging
logger = logging.getLogger(__name__)

# Constants
MAX_FILE_SIZE = 20 * 1024 * 1024  # 20MB
MAX_DURATION = 300  # 5 minutes
SUPPORTED_TYPES = ['image/', 'video/', 'audio/']
DISCORD_CHUNK_SIZE = 1900
PROCESSING_TIMEOUT = 30  # seconds

# File type handlers
FILE_HANDLERS = {
    'image/': 'handle_image',
    'video/': 'handle_video',
    'audio/': 'handle_audio'
}

class MultimodalProcessor:
    """Optimized processor for multimodal content."""
    
    def __init__(self, bot):
        self.bot = bot
        self.session: Optional[aiohttp.ClientSession] = None
        self._processing_tasks: Dict[str, asyncio.Task] = {}
        
        # Validate bot configuration
        if bot and not hasattr(bot, 'user'):
            logger.warning("Bot object missing 'user' attribute")
        
    async def __aenter__(self):
        """Async context manager entry."""
        self.session = aiohttp.ClientSession()
        return self
        
    async def __aexit__(self, exc_type, exc_val, exc_tb):
        """Async context manager exit."""
        if self.session:
            await self.session.close()
    
    async def process_message_with_attachment(self, message: discord.Message) -> None:
        """
        Main entry point to process a message with attachments.
        
        Args:
            message: Discord message with attachment
        """
        if not message.attachments:
            return
            
        attachment = message.attachments[0]
        
        # Validate attachment
        if not self._validate_attachment(attachment):
            return
                    
        # Create unique task ID
        task_id = f"{message.id}_{attachment.id}"
        
                    # Check if already processing
        if task_id in self._processing_tasks:
            await safe_reply_message(message, content="⚠️ This file is already being processed.")
            return
            
        # Start processing task
        task = asyncio.create_task(self._handle_attachment(message, attachment))
        self._processing_tasks[task_id] = task
        
        try:
            await task
        except Exception as e:
            logger.error(f"Processing failed for {task_id}: {e}")
            await safe_reply_message(message, content=f"❌ Processing failed: {str(e)}")
        finally:
            # Clean up task
            self._processing_tasks.pop(task_id, None)
    
    def _validate_attachment(self, attachment: discord.Attachment) -> bool:
        """Validate attachment size and type."""
        if attachment.size > MAX_FILE_SIZE:
            logger.warning(f"File too large: {attachment.size} bytes")
            return False
            
        if not any(attachment.content_type.startswith(st) for st in SUPPORTED_TYPES):
            logger.warning(f"Unsupported file type: {attachment.content_type}")
            return False
            
        return True
    
    async def _handle_attachment(self, message: discord.Message, attachment: discord.Attachment) -> None:
        """Handle attachment processing with improved error handling."""
        file_path = None
        processing_msg = None
        
        try:
            # Create processing message
            processing_msg = await safe_reply_message(message, content=f"🔄 Processing `{attachment.filename}`...")
            
            # Download file
            file_path = await self._download_file(attachment)
            if not file_path:
                if processing_msg:
                    await safe_edit_message(processing_msg, content="❌ Failed to download file.")
                return
            
            # Process based on content type
            if attachment.content_type.startswith('image/'):
                await self._handle_image(message, file_path, processing_msg)
            elif attachment.content_type.startswith(('video/', 'audio/')):
                await self._handle_media(message, file_path, attachment, processing_msg)
            else:
                if processing_msg:
                    await safe_edit_message(processing_msg, content="❌ Unsupported file type.")
                
        except asyncio.TimeoutError:
            if processing_msg:
                await safe_edit_message(processing_msg, content="⏰ Processing timed out. Please try again.")
        except Exception as e:
            logger.error(f"Error processing attachment: {e}")
            if processing_msg:
                await safe_edit_message(processing_msg, content=f"❌ Processing failed: {str(e)}")
            else:
                await safe_reply_message(message, content=f"❌ Processing failed: {str(e)}")
        finally:
            # Clean up file
            await self._cleanup_file(file_path)
    
    async def _download_file(self, attachment: discord.Attachment) -> Optional[str]:
        """Download attachment to temporary file."""
        try:
            temp_dir = tempfile.gettempdir()
            file_path = os.path.join(temp_dir, f"{attachment.id}_{attachment.filename}")
            
            await attachment.save(file_path)
            logger.info(f"Downloaded file: {file_path}")
            return file_path
            
        except Exception as e:
            logger.error(f"Failed to download file: {e}")
            return None
    
    async def _handle_image(self, message: discord.Message, file_path: str, processing_msg: discord.Message) -> None:
        """Handle image processing with optimized model selection."""
        try:
            # Extract prompt from message
            prompt = self._extract_prompt(message)
            
            # Load image
            pil_image = Image.open(file_path)
            
            # Use vision model with fallback
            model = None
            try:
                model = VISION_MODEL or get_model('gemini_pro_vision')
            except Exception as e:
                logger.warning(f"Vision model failed, trying fallback: {e}")
                model = get_model('flash15normal')  # Fallback to fast model
            
            if not model:
                if processing_msg:
                    await safe_edit_message(processing_msg, content="❌ No suitable model available for image processing.")
                return
            
            # Process with timeout
            async with asyncio.timeout(PROCESSING_TIMEOUT):
                response = await model.generate_content_async([prompt, pil_image])
            
            # Send response
            if processing_msg:
                await safe_delete_message(processing_msg)
            await self._send_response(message, response.text)
            
        except Exception as e:
            logger.error(f"Image processing failed: {e}")
            if processing_msg:
                await safe_edit_message(processing_msg, content=f"❌ Image processing failed: {str(e)}")
    
    async def _handle_media(self, message: discord.Message, file_path: str, 
                          attachment: discord.Attachment, processing_msg: discord.Message) -> None:
        """Handle video/audio processing."""
        try:
            # Check duration
            duration = await self._get_media_duration(file_path)
            if duration > MAX_DURATION:
                if processing_msg:
                    await safe_edit_message(processing_msg, content=f"⏰ Media too long ({duration:.1f}s). Max duration is {MAX_DURATION}s.")
                return
            
            if processing_msg:
                await safe_edit_message(processing_msg, content=f"🔄 Processing {duration:.1f}s media file...")
            
            # Upload file to Gemini
            sample_file = await self._upload_file(file_path, attachment.filename)
            if not sample_file:
                if processing_msg:
                    await safe_edit_message(processing_msg, content="❌ Failed to upload file to Gemini.")
                return

            # Extract content
            prompt = self._extract_prompt(message)
            extracted_content = await self._extract_content_from_file(sample_file, prompt)
            
            if extracted_content:
                if processing_msg:
                    await safe_delete_message(processing_msg)
                await self._send_response(message, extracted_content)
            else:
                if processing_msg:
                    await safe_edit_message(processing_msg, content="❌ Failed to extract content from file.")
                
        except Exception as e:
            logger.error(f"Media processing failed: {e}")
            if processing_msg:
                await safe_edit_message(processing_msg, content=f"❌ Media processing failed: {str(e)}")
    
    async def _get_media_duration(self, file_path: str) -> float:
        """Get media duration using ffprobe."""
        try:
            cmd = [
                'ffprobe', '-v', 'error', 
                '-show_entries', 'format=duration', 
                '-of', 'default=noprint_wrappers=1:nokey=1', 
                file_path
            ]
            
            result = await asyncio.create_subprocess_exec(
                *cmd,
                stdout=asyncio.subprocess.PIPE,
                stderr=asyncio.subprocess.PIPE
            )
            
            stdout, stderr = await result.communicate()
            
            if result.returncode == 0:
                return float(stdout.decode().strip())
            else:
                logger.warning(f"ffprobe failed: {stderr.decode()}")
                return 5.0
                
        except Exception as e:
            logger.error(f"Error getting media duration: {e}")
            return 5.0

    async def _upload_file(self, file_path: str, display_name: str):
        """Upload file to Gemini with error handling."""
        try:
            import google.generativeai as genai
            sample_file = genai.upload_file(path=file_path, display_name=display_name)
            logger.info(f"Uploaded file: {sample_file.display_name}")
            return sample_file
        except Exception as e:
            logger.error(f"Failed to upload file: {e}")
            return None
    
    async def _extract_content_from_file(self, sample_file, prompt: str) -> Optional[str]:
        """Extract content from uploaded file."""
        try:
            # Use fast model for processing with fallback
            model = None
            try:
                model = FAST_MODEL or get_model('flash15normal')
            except Exception as e:
                logger.warning(f"Fast model failed, trying fallback: {e}")
                model = get_model('pro15normal')  # Fallback to default model
            
            if not model:
                logger.error("No suitable model available for content extraction")
                return None
            
            # Wait for file processing
            while sample_file.state.name == 'PROCESSING':
                logger.info(f"Waiting for file processing: {sample_file.name}")
                await asyncio.sleep(2)
                
                # Refresh file status
                import google.generativeai as genai
                sample_file = genai.get_file(sample_file.name)

            if sample_file.state.name == 'FAILED':
                logger.error(f"File processing failed: {sample_file.name}")
                return None

            # Generate content with timeout
            async with asyncio.timeout(PROCESSING_TIMEOUT):
                response = await model.generate_content_async([sample_file, prompt])
            
            return response.text

        except Exception as e:
            logger.error(f"Content extraction failed: {e}")
            return None
    
    def _extract_prompt(self, message: discord.Message) -> str:
        """Extract prompt from message content."""
        content = message.content.strip()
        
        # Safely get bot mention
        bot_mention = ""
        if self.bot and hasattr(self.bot, 'user') and self.bot.user:
            bot_mention = f"<@{self.bot.user.id}>"
        
        # Remove bot mention and clean up
        prompt = content.replace(bot_mention, "").strip()
        
        # Default prompts based on content type
        if not prompt:
            if any(att.content_type.startswith('image/') for att in message.attachments):
                prompt = "Analyze and describe this image in detail."
            else:
                prompt = "Summarize the content of this file."
        
        return prompt
    
    async def _send_response(self, message: discord.Message, content: str) -> None:
        """Send response with proper chunking and mentions."""
        try:
            # Split content into chunks
            chunks = [content[i:i+DISCORD_CHUNK_SIZE] 
                     for i in range(0, len(content), DISCORD_CHUNK_SIZE)]
            
            # Send first chunk with mentions
            allowed_mentions = discord.AllowedMentions(users=True)
            await safe_reply_message(message, content=chunks[0], allowed_mentions=allowed_mentions)
            
            # Send remaining chunks
            for chunk in chunks[1:]:
                await safe_send_message(message.channel, content=chunk)
                
        except Exception as e:
            logger.error(f"Failed to send response: {e}")
            await safe_reply_message(message, content="❌ Failed to send response.")
    
    async def _cleanup_file(self, file_path: Optional[str]) -> None:
        """Clean up temporary file with retry logic."""
        if not file_path or not os.path.exists(file_path):
            return

        for attempt in range(3):
            try:
                await asyncio.sleep(0.5 * (attempt + 1))  # Increasing delay
                os.remove(file_path)
                logger.info(f"Cleaned up file: {file_path}")
                break
            except PermissionError as e:
                if attempt == 2:  # Last attempt
                    logger.warning(f"Could not delete file {file_path}: {e}")
                continue
            except Exception as e:
                logger.warning(f"Error deleting file {file_path}: {e}")
                break

# Legacy function for backward compatibility
async def process_message_with_attachment(bot, message: discord.Message):
    """Legacy entry point for backward compatibility."""
    try:
        async with MultimodalProcessor(bot) as processor:
            await processor.process_message_with_attachment(message)
    except Exception as e:
        logger.error(f"Legacy process_message_with_attachment failed: {e}")
        await safe_reply_message(message, content="❌ Processing failed. Please try again.")

# Additional utility functions
async def get_media_duration(file_path: str) -> float:
    """Get media duration (legacy function)."""
    try:
        processor = MultimodalProcessor(None)
        return await processor._get_media_duration(file_path)
    except Exception as e:
        logger.error(f"get_media_duration failed: {e}")
        return 5.0

def prep_file(file_path: str, display_name: str):
    """Prepare file for upload (legacy function)."""
    try:
        import google.generativeai as genai
        return genai.upload_file(path=file_path, display_name=display_name)
    except Exception as e:
        logger.error(f"prep_file failed: {e}")
        return None

async def extract_content_from_file(sample_file, prompt: str) -> Optional[str]:
    """Extract content from file (legacy function)."""
    try:
        processor = MultimodalProcessor(None)
        return await processor._extract_content_from_file(sample_file, prompt)
    except Exception as e:
        logger.error(f"extract_content_from_file failed: {e}")
        return None

async def handle_attachment(bot, message: discord.Message, attachment: discord.Attachment):
    """Handle attachment (legacy function)."""
    try:
        async with MultimodalProcessor(bot) as processor:
            await processor._handle_attachment(message, attachment)
    except Exception as e:
        logger.error(f"Legacy handle_attachment failed: {e}")
        await safe_reply_message(message, content="❌ Processing failed. Please try again.")
