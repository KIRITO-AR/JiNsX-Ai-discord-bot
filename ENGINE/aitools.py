
# This file contains advanced AI-powered utility commands.

import discord
from discord import app_commands
import asyncio
import aiohttp
from bs4 import BeautifulSoup
import io
import logging
from PIL import Image
from io import BytesIO
import google.generativeai as genai
from google import genai as genai_v2
from google.genai import types
from gtts import gTTS
import os
import json
import pandas as pd
from discord.ext import tasks
from datetime import datetime, timezone, timedelta
import re
import tempfile
import PyPDF2
import docx
import openpyxl
from openpyxl import load_workbook
import csv
import zipfile

# Initialize logging
logger = logging.getLogger(__name__)

# Document processing helper functions
async def process_pdf_file(file_bytes: bytes) -> str:
    """Extract text from PDF file"""
    temp_file_path = None
    try:
        # Create temp file
        with tempfile.NamedTemporaryFile(delete=False, suffix='.pdf') as temp_file:
            temp_file.write(file_bytes)
            temp_file.flush()
            temp_file_path = temp_file.name
        
        # Process the PDF file
        text = ""
        try:
            # Use BytesIO to avoid file locking issues
            pdf_reader = PyPDF2.PdfReader(io.BytesIO(file_bytes))
            for page_num, page in enumerate(pdf_reader.pages):
                try:
                    page_text = page.extract_text()
                    if page_text.strip():  # Only add non-empty pages
                        text += f"\n--- Page {page_num + 1} ---\n{page_text}\n"
                except Exception as page_error:
                    logger.warning(f"Could not extract text from page {page_num + 1}: {page_error}")
                    text += f"\n--- Page {page_num + 1} ---\n[Could not extract text from this page]\n"
        except Exception as pdf_error:
            logger.error(f"Error reading PDF structure: {pdf_error}")
            return f"Error reading PDF file: {str(pdf_error)}"
        
        if not text.strip():
            return "PDF file appears to be empty or contains no extractable text."
        
        return text[:15000]  # Limit text length for API
    except Exception as e:
        logger.error(f"Error processing PDF: {e}")
        return f"Error reading PDF file: {str(e)}"
    finally:
        # Clean up temp file safely
        if temp_file_path and os.path.exists(temp_file_path):
            try:
                os.unlink(temp_file_path)
            except Exception as cleanup_error:
                logger.warning(f"Could not clean up temp file {temp_file_path}: {cleanup_error}")

async def process_word_file(file_bytes: bytes) -> str:
    """Extract text from Word document"""
    temp_file_path = None
    try:
        # Create temp file
        with tempfile.NamedTemporaryFile(delete=False, suffix='.docx') as temp_file:
            temp_file.write(file_bytes)
            temp_file.flush()
            temp_file_path = temp_file.name
        
        # Process the Word document
        try:
            doc = docx.Document(temp_file_path)
            text = ""
            
            # Extract paragraphs
            for paragraph in doc.paragraphs:
                if paragraph.text.strip():  # Only add non-empty paragraphs
                    text += paragraph.text + "\n"
            
            # Extract text from tables
            for table_num, table in enumerate(doc.tables):
                text += f"\n--- Table {table_num + 1} ---\n"
                for row in table.rows:
                    row_text = []
                    for cell in row.cells:
                        cell_text = cell.text.strip()
                        if cell_text:
                            row_text.append(cell_text)
                    if row_text:  # Only add non-empty rows
                        text += " | ".join(row_text) + "\n"
            
            if not text.strip():
                return "Word document appears to be empty or contains no extractable text."
            
            return text[:15000]  # Limit text length for API
        except Exception as docx_error:
            logger.error(f"Error reading Word document structure: {docx_error}")
            return f"Error reading Word document: {str(docx_error)}"
    except Exception as e:
        logger.error(f"Error processing Word document: {e}")
        return f"Error reading Word document: {str(e)}"
    finally:
        # Clean up temp file safely
        if temp_file_path and os.path.exists(temp_file_path):
            try:
                os.unlink(temp_file_path)
            except Exception as cleanup_error:
                logger.warning(f"Could not clean up temp file {temp_file_path}: {cleanup_error}")

async def process_excel_file(file_bytes: bytes, filename: str) -> str:
    """Extract data from Excel file"""
    temp_file_path = None
    workbook = None
    try:
        # Create temp file
        with tempfile.NamedTemporaryFile(delete=False, suffix='.xlsx') as temp_file:
            temp_file.write(file_bytes)
            temp_file.flush()
            temp_file_path = temp_file.name
        
        # Process the Excel file
        try:
            workbook = load_workbook(temp_file_path, read_only=True)
            text = f"Excel file: {filename}\n"
            text += f"Sheets: {', '.join(workbook.sheetnames)}\n\n"
            
            for sheet_name in workbook.sheetnames[:5]:  # Limit to first 5 sheets
                try:
                    sheet = workbook[sheet_name]
                    text += f"--- Sheet: {sheet_name} ---\n"
                    
                    # Get first 10 rows of data
                    rows = []
                    for i, row in enumerate(sheet.iter_rows(values_only=True)):
                        if i >= 10:  # Limit to first 10 rows
                            break
                        if any(cell is not None for cell in row):  # Skip empty rows
                            rows.append([str(cell) if cell is not None else "" for cell in row])
                    
                    if rows:
                        try:
                            # Convert to DataFrame for better formatting
                            if len(rows) > 1:
                                df = pd.DataFrame(rows[1:], columns=rows[0])
                                text += df.head().to_string() + "\n\n"
                            else:
                                text += " | ".join(rows[0]) + "\n\n"
                        except Exception as df_error:
                            # Fallback to simple text representation
                            for row in rows[:5]:
                                text += " | ".join(row) + "\n"
                            text += "\n"
                    else:
                        text += "No data found in this sheet.\n\n"
                        
                except Exception as sheet_error:
                    logger.warning(f"Could not process sheet {sheet_name}: {sheet_error}")
                    text += f"Could not process sheet {sheet_name}\n\n"
            
            if not text.strip() or text == f"Excel file: {filename}\nSheets: {', '.join(workbook.sheetnames)}\n\n":
                return "Excel file appears to be empty or contains no extractable data."
            
            return text[:15000]  # Limit text length for API
        except Exception as excel_error:
            logger.error(f"Error reading Excel file structure: {excel_error}")
            return f"Error reading Excel file: {str(excel_error)}"
    except Exception as e:
        logger.error(f"Error processing Excel file: {e}")
        return f"Error reading Excel file: {str(e)}"
    finally:
        # Close workbook safely
        if workbook:
            try:
                workbook.close()
            except Exception as close_error:
                logger.warning(f"Could not close Excel workbook: {close_error}")
        
        # Clean up temp file safely
        if temp_file_path and os.path.exists(temp_file_path):
            try:
                os.unlink(temp_file_path)
            except Exception as cleanup_error:
                logger.warning(f"Could not clean up temp file {temp_file_path}: {cleanup_error}")

async def process_csv_file(file_bytes: bytes) -> str:
    """Extract data from CSV file"""
    try:
        df = pd.read_csv(io.BytesIO(file_bytes))
        
        # Get basic info
        info_buffer = io.StringIO()
        df.info(buf=info_buffer)
        data_info = info_buffer.getvalue()
        
        # Get first few rows
        data_head = df.head().to_string()
        
        text = f"CSV Analysis:\n{data_info}\n\nFirst 5 rows:\n{data_head}"
        return text[:15000]  # Limit text length for API
    except Exception as e:
        logger.error(f"Error processing CSV file: {e}")
        return f"Error reading CSV file: {str(e)}"

async def process_text_file(file_bytes: bytes) -> str:
    """Extract text from plain text file"""
    try:
        # Try different encodings
        for encoding in ['utf-8', 'latin-1', 'cp1252']:
            try:
                text = file_bytes.decode(encoding)
                return text[:15000]  # Limit text length for API
            except UnicodeDecodeError:
                continue
        return "Error: Could not decode text file with common encodings"
    except Exception as e:
        logger.error(f"Error processing text file: {e}")
        return f"Error reading text file: {str(e)}"

def get_file_type(filename: str) -> str:
    """Determine file type from filename"""
    filename_lower = filename.lower()
    
    if filename_lower.endswith(('.pdf',)):
        return 'pdf'
    elif filename_lower.endswith(('.docx', '.doc')):
        return 'word'
    elif filename_lower.endswith(('.xlsx', '.xls')):
        return 'excel'
    elif filename_lower.endswith(('.csv',)):
        return 'csv'
    elif filename_lower.endswith(('.txt', '.md', '.log')):
        return 'text'
    elif filename_lower.endswith(('.json',)):
        return 'json'
    else:
        return 'unknown'

# --- Configure the Google AI Client ---
# It's better to load the key from an environment variable for security,
# but this will respect your config.json setup.
try:
    with open('config.json', 'r') as f:
        config = json.load(f)
    gemini_api_key = config.get('gemini_api_key')
    gemini_api_key_2 = config.get('gemini_api_key_2')
    
    if gemini_api_key:
        # Use the modern way to configure the API key
        genai.configure(api_key=gemini_api_key)
        logger.info("✓ Google AI API key configured successfully.")
    elif gemini_api_key_2:
        # Fallback to second API key
        genai.configure(api_key=gemini_api_key_2)
        logger.info("✓ Google AI API key 2 configured successfully.")
    else:
        logger.error("No Gemini API keys found in config.json. AI commands will fail.")
except FileNotFoundError:
    logger.error("config.json not found. Please create it with your 'gemini_api_key'.")
except Exception as e:
    logger.error(f"Error loading config.json: {e}")




# --- Helper Functions for Image Processing ---

# --- Helper Function for Image Editing using google.genai Client ---
async def edit_image_async(original_image: Image.Image, edit_prompt: str) -> Image.Image | None:
    """
    Edits an image using a prompt with the google.genai client.
    This runs the synchronous SDK call in a separate thread to avoid blocking.
    """
    logger.info(f"Editing image with prompt: '{edit_prompt}'")
    try:
        # This synchronous function will be run in a separate thread
        def generate_edit():
            # Get both API keys from config
            gemini_api_key = config.get('gemini_api_key')
            gemini_api_key_2 = config.get('gemini_api_key_2')
            
            if not gemini_api_key and not gemini_api_key_2:
                logger.error("No Gemini API keys found in config.json.")
                return None

            # Try both API keys
            api_keys = []
            if gemini_api_key:
                api_keys.append(("Primary", gemini_api_key))
            if gemini_api_key_2:
                api_keys.append(("Secondary", gemini_api_key_2))

            for key_name, api_key in api_keys:
                try:
                    logger.info(f"Attempting to edit image with {key_name} API key using v2 client...")
                    
                    client = genai_v2.Client(api_key=api_key)
                    
                    # This is the exact API call from your test scripts with safety settings set to block none
                    response = client.models.generate_content(
                        model="gemini-2.0-flash-preview-image-generation",
                        contents=[edit_prompt, original_image],
                        config=types.GenerateContentConfig(
                            response_modalities=['TEXT', 'IMAGE'],
                                                    safety_settings=[
                            {"category": "HARM_CATEGORY_HARASSMENT", "threshold": "BLOCK_NONE"},
                            {"category": "HARM_CATEGORY_HATE_SPEECH", "threshold": "BLOCK_NONE"},
                            {"category": "HARM_CATEGORY_SEXUALLY_EXPLICIT", "threshold": "BLOCK_NONE"},
                            {"category": "HARM_CATEGORY_DANGEROUS_CONTENT", "threshold": "BLOCK_NONE"}
                        ]
                        )
                    )

                    # Find and return the edited image from the response
                    if response.candidates and len(response.candidates) > 0:
                        for part in response.candidates[0].content.parts:
                            if part.inline_data:
                                logger.info(f"✅ Edited image data found with {key_name} API key!")
                                return Image.open(BytesIO(part.inline_data.data))
                    return None
                    
                except Exception as e:
                    logger.error(f"Error with {key_name} API key: {e}")
                    continue
            
            return None

        # Run the blocking function in a non-blocking way
        edited_image = await asyncio.to_thread(generate_edit)
        return edited_image

    except Exception as e:
        logger.error(f"Error in edit_image_async: {e}", exc_info=True)
        return None

# --- NEW WORKING IMAGE GENERATION FUNCTION ---
async def generate_with_v2_client(prompt: str) -> Image.Image | None:
    """
    Generates an image using the confirmed working google.genai client.
    This runs the synchronous library call in a separate thread to avoid blocking the bot.
    """
    logger.info("Using google.genai client for image generation...")
    
    # Get both API keys from config
    gemini_api_key = config.get('gemini_api_key')
    gemini_api_key_2 = config.get('gemini_api_key_2')
    
    if not gemini_api_key and not gemini_api_key_2:
        logger.error("No Gemini API keys found in config.json.")
        return None

    # Try both API keys
    api_keys = []
    if gemini_api_key:
        api_keys.append(("Primary", gemini_api_key))
    if gemini_api_key_2:
        api_keys.append(("Secondary", gemini_api_key_2))

    for key_name, api_key in api_keys:
        try:
            logger.info(f"Attempting to generate image with {key_name} API key using v2 client...")
            
            # This function will run in a separate thread
            def generate():
                client = genai_v2.Client(api_key=api_key)
                
                response = client.models.generate_content(
                    model="gemini-2.0-flash-preview-image-generation",
                    contents=prompt,
                    config=types.GenerateContentConfig(
                        response_modalities=['TEXT', 'IMAGE'],
                        safety_settings=[
                            {"category": "HARM_CATEGORY_HARASSMENT", "threshold": "BLOCK_NONE"},
                            {"category": "HARM_CATEGORY_HATE_SPEECH", "threshold": "BLOCK_NONE"},
                            {"category": "HARM_CATEGORY_SEXUALLY_EXPLICIT", "threshold": "BLOCK_NONE"},
                            {"category": "HARM_CATEGORY_DANGEROUS_CONTENT", "threshold": "BLOCK_NONE"}
                        ]
                    )
                )

                # Find the image part in the response
                if response.candidates and len(response.candidates) > 0:
                    for part in response.candidates[0].content.parts:
                        if part.inline_data:
                            logger.info(f"✅ Image data found with {key_name} API key!")
                            return Image.open(BytesIO(part.inline_data.data))
                return None

            # Run the blocking 'generate' function in a non-blocking way
            image = await asyncio.to_thread(generate)
            if image:
                return image
            else:
                logger.warning(f"No image generated with {key_name} API key, trying next...")
                continue

        except Exception as e:
            logger.error(f"Error in generate_with_v2_client using {key_name} API key: {e}", exc_info=True)
            if key_name == "Primary" and len(api_keys) > 1:
                logger.info("Trying secondary API key...")
                continue
            else:
                return None
    
    logger.error("All API keys failed to generate image with v2 client.")
    return None

async def process_image_upload(attachment: discord.Attachment) -> tuple[bool, str, Image.Image]:
    """
    Helper function to process image uploads and validate them.
    Returns: (is_valid, error_message, pil_image)
    """
    try:
        # Check if it's an image file
        if not attachment.content_type or not attachment.content_type.startswith("image/"):
            return False, "❌ Please upload a valid image file (PNG, JPG, JPEG, GIF, etc.)", None
        
        # Check file size (Discord limit is 25MB, but let's be conservative)
        if attachment.size > 20 * 1024 * 1024:  # 20MB limit
            return False, "❌ Image file is too large. Please upload an image smaller than 20MB.", None
        
        # Read the image
        image_bytes = await attachment.read()
        pil_image = Image.open(io.BytesIO(image_bytes))
        
        # Validate image dimensions
        if pil_image.width > 4096 or pil_image.height > 4096:
            return False, "❌ Image dimensions are too large. Please upload an image smaller than 4096x4096 pixels.", None
        
        return True, "", pil_image
        
    except Exception as e:
        logger.error(f"Error processing image upload: {e}")
        return False, "❌ Error processing the image. Please try again.", None




# --- Daily Summary Task ---

def create_daily_summary_task(bot):
    """Create a daily summary task with access to the bot instance."""
    
    @tasks.loop(hours=24)
    async def daily_summary():
        try:
            # Replace with your actual channel IDs
            source_channel_id = 123456789012345678  # Channel to read from
            summary_channel_id = 987654321098765432 # Channel to post to
            
            source_channel = bot.get_channel(source_channel_id)
            summary_channel = bot.get_channel(summary_channel_id)

            if not source_channel or not summary_channel:
                # Skip silently if channels are not configured
                return

            logger.info(f"Starting daily summary for channel #{source_channel.name}")
            
            # Fetch messages from the last 24 hours
            history = [msg async for msg in source_channel.history(after=datetime.now(timezone.utc) - timedelta(hours=24))]
            
            # Filter out bot messages and format the log
            chat_log = "\n".join([f"{msg.author.display_name}: {msg.clean_content}" for msg in history if not msg.author.bot])

            if len(chat_log) < 100: # Don't summarize if there's very little activity
                logger.info("Not enough activity for a summary.")
                return

            # Use Gemini to summarize the chat log
            from gemini_config import get_model
            model = get_model('flash158bn')  # Fast 8B model for summarization
            prompt = (
                "You are a helpful assistant who summarizes Discord channel discussions. "
                "Analyze the following chat log and provide a concise summary of the key topics, "
                "important questions, and any major decisions made.\n\n"
                f"--- CHAT LOG ---\n{chat_log[:30000]}\n\n" # Truncate to be safe
                "--- SUMMARY ---"
            )
            response = await model.generate_content_async(prompt)

            embed = discord.Embed(
                title=f"Daily Summary for {datetime.now(timezone.utc).strftime('%B %d, %Y')}",
                description=response.text,
                color=discord.Color.light_grey()
            )
            await summary_channel.send(embed=embed)
            logger.info("Successfully posted daily summary.")

        except Exception as e:
            logger.error(f"Failed to generate daily summary: {e}", exc_info=True)
    
    return daily_summary

# --- Discord Bot Commands ---

def setup_ai_tools_commands(bot):
    """Setup AI tools commands for the Discord bot."""
    ai_group = app_commands.Group(name="ai", description="AI-powered tools and utilities")
    
    # Create additional groups to avoid the 25 command limit
    meme_group = app_commands.Group(name="mememaker", description="🎭 Meme creation tools")
    bot.tree.add_command(meme_group)
    
    admin_group = app_commands.Group(name="serveradmin", description="⚙️ Server management tools")
    bot.tree.add_command(admin_group)
    
    utility_group = app_commands.Group(name="utility", description="🔧 Utility and helper tools")
    bot.tree.add_command(utility_group)



    @ai_group.command(name="summarize", description="Summarizes the content of a webpage.")
    @app_commands.describe(url="The URL of the webpage to summarize.")
    async def summarize(interaction: discord.Interaction, url: str):
        """Summarize the content of a webpage."""
        await interaction.response.defer(thinking=True)
        try:
            async with aiohttp.ClientSession() as session:
                async with session.get(url) as response:
                    if response.status != 200:
                        await interaction.followup.send(f"❌ Failed to fetch webpage. Status code: {response.status}")
                        return
                    html = await response.text()

            soup = BeautifulSoup(html, 'html.parser')
            text_content = ' '.join(soup.stripped_strings)
            if not text_content:
                await interaction.followup.send("❌ Could not extract any text from the webpage.")
                return
            
            # Use the modern GenerativeModel for summarization
            from gemini_config import get_model
            model = get_model('flash15normal')  # Fast processing for web summarization
            prompt = f"Please provide a concise summary of the following webpage content:\n\n{text_content[:20000]}"
            
            response = await model.generate_content_async(prompt)
            summary_text = response.text

            embed = discord.Embed(
                title="📄 Webpage Summary",
                description=summary_text,
                color=discord.Color.blue()
            )
            embed.add_field(name="Source", value=url, inline=False)
            await interaction.followup.send(embed=embed)

        except Exception as e:
            logger.error(f"Error in summarize command: {e}", exc_info=True)
            await interaction.followup.send(f"❌ An error occurred while summarizing the webpage.")

    @ai_group.command(name="translate", description="Translates text to another language.")
    @app_commands.describe(language="The language to translate to.", text="The text to translate.")
    async def translate(interaction: discord.Interaction, language: str, text: str):
        """Translate text to another language."""
        await interaction.response.defer(thinking=True)
        try:
            from gemini_config import get_model
            model = get_model('flash15normal')  # Fast processing for translation
            prompt = f"Translate the following text to {language}:\n\n---\n{text}\n---"
            
            response = await model.generate_content_async(prompt)
            translated_text = response.text

            embed = discord.Embed(title="🌐 Translation", color=discord.Color.green())
            embed.add_field(name="Original Text", value=text, inline=False)
            embed.add_field(name="Translated Text", value=translated_text, inline=False)
            await interaction.followup.send(embed=embed)
        except Exception as e:
            logger.error(f"Error in translate command: {e}", exc_info=True)
            await interaction.followup.send(f"❌ An error occurred while translating.")

    @ai_group.command(name="say", description="Converts text into speech in your voice channel.")
    @app_commands.describe(text="The text you want the bot to say.")
    async def say(interaction: discord.Interaction, text: str):
        if not interaction.user.voice:
            await interaction.response.send_message("❌ You need to be in a voice channel to use this command!", ephemeral=True)
            return

        await interaction.response.defer(thinking=True)
        voice_client = interaction.guild.voice_client

        try:
            # Connect or move to the user's channel
            if not voice_client:
                voice_client = await interaction.user.voice.channel.connect()
            elif voice_client.channel != interaction.user.voice.channel:
                await voice_client.move_to(interaction.user.voice.channel)

            # Generate speech in-memory to avoid saving files
            tts = gTTS(text=text, lang='en')
            fp = BytesIO()
            tts.write_to_fp(fp)
            fp.seek(0)
            
            # Play the audio from the in-memory buffer
            voice_client.play(discord.FFmpegPCMAudio(fp, pipe=True))

            await interaction.followup.send(f"🎤 Now saying: \"{text}\"")

        except Exception as e:
            logger.error(f"Error in say command: {e}", exc_info=True)
            await interaction.followup.send(f"❌ An error occurred while generating speech.")

    @ai_group.command(name="proofread", description="Proofreads and corrects a block of text.")
    @app_commands.describe(text="The text you want to have proofread.")
    async def proofread(interaction: discord.Interaction, text: str):
        """Proofreads and improves user-provided text."""
        await interaction.response.defer(thinking=True)
        try:
            from gemini_config import get_model
            model = get_model('flash15normal')  # Fast processing for proofreading
            
            prompt = (f"Please proofread and correct the following text for grammar, spelling, and clarity. "
                      f"Only return the improved text, without any introductory phrases.\n\n"
                      f"---\n{text}\n---")

            response = await model.generate_content_async(prompt)

            embed = discord.Embed(
                title="✍️ Proofread Text",
                color=discord.Color.green()
            )
            embed.add_field(name="Original Text", value=f"```{text}```", inline=False)
            embed.add_field(name="Corrected Text", value=f"```{response.text}```", inline=False)
            
            await interaction.followup.send(embed=embed)

        except Exception as e:
            logger.error(f"Error in /ai proofread command: {e}", exc_info=True)
            await interaction.followup.send("❌ An error occurred while proofreading the text.")

    @ai_group.command(name="ask", description="Ask the AI a question.")
    @app_commands.describe(question="The question you want to ask the AI.")
    async def ask(interaction: discord.Interaction, question: str):
        """Handles a general question to the AI."""
        await interaction.response.defer(thinking=True)
        try:
            from gemini_config import get_model
            model = get_model('flash15normal')  # Fast processing for general questions
            response = await model.generate_content_async(question)
            
            # Create an embed for better formatting and to handle longer responses
            embed = discord.Embed(
                title="🤖 AI Response",
                color=discord.Color.blue()
            )
            embed.add_field(name="Question", value=question, inline=False)
            
            # Handle long responses by splitting them
            response_text = response.text
            if len(response_text) > 1024:  # Discord embed field limit
                # Split into multiple fields or use description
                embed.description = f"**Answer:** {response_text[:4096]}"  # Embed description limit
                if len(response_text) > 4096:
                    # Send additional chunks if needed
                    chunks = [response_text[i:i+1900] for i in range(0, len(response_text), 1900)]
                    await interaction.followup.send(embed=embed)
                    
                    # Send remaining chunks
                    for i, chunk in enumerate(chunks[1:], 1):
                        await interaction.followup.send(f"**Answer (Part {i+1}):** {chunk}")
                else:
                    await interaction.followup.send(embed=embed)
            else:
                embed.add_field(name="Answer", value=response_text, inline=False)
                await interaction.followup.send(embed=embed)
                
        except Exception as e:
            logger.error(f"Error in /ai ask command: {e}", exc_info=True)
            await interaction.followup.send("❌ An error occurred while processing your question.")

    @ai_group.command(name="describe_image", description="Describes the content of an uploaded image.")
    @app_commands.describe(image="The image you want the AI to describe.")
    async def describe_image(interaction: discord.Interaction, image: discord.Attachment):
        """Describes an uploaded image using AI vision."""
        await interaction.response.defer(thinking=True)
        
        # Process the image upload
        is_valid, error_msg, pil_image = await process_image_upload(image)
        if not is_valid:
            await interaction.followup.send(error_msg, ephemeral=True)
            return

        try:
            # Use a model specifically for vision tasks
            from gemini_config import get_model
            model = get_model('flash158bn')  # Fast 8B model for image description

            # Send both the image and a text prompt
            response = await model.generate_content_async(["Describe this image in detail.", pil_image])

            embed = discord.Embed(
                title="🖼️ Image Description",
                description=response.text,
                color=discord.Color.blue()
            )
            embed.set_image(url=image.url)
            await interaction.followup.send(embed=embed)

        except Exception as e:
            logger.error(f"Error in /ai describe_image command: {e}", exc_info=True)
            await interaction.followup.send("❌ An error occurred while analyzing the image.")

    @ai_group.command(name="analyze_image", description="Analyzes an image with a custom prompt.")
    @app_commands.describe(
        image="The image you want to analyze.",
        prompt="What you want the AI to analyze in the image (e.g., 'What objects are in this image?', 'Describe the emotions in this image')"
    )
    async def analyze_image(interaction: discord.Interaction, image: discord.Attachment, prompt: str):
        """Analyzes an uploaded image with a custom prompt using AI vision."""
        await interaction.response.defer(thinking=True)
        
        # Process the image upload
        is_valid, error_msg, pil_image = await process_image_upload(image)
        if not is_valid:
            await interaction.followup.send(error_msg, ephemeral=True)
            return

        try:
            # Use a model specifically for vision tasks
            from gemini_config import get_model
            model = get_model('flash158bn')  # Fast 8B model for image analysis

            # Send both the image and the custom prompt
            response = await model.generate_content_async([prompt, pil_image])

            embed = discord.Embed(
                title="🔍 Image Analysis",
                description=response.text,
                color=discord.Color.purple()
            )
            embed.add_field(name="Analysis Prompt", value=prompt, inline=False)
            embed.set_image(url=image.url)
            await interaction.followup.send(embed=embed)

        except Exception as e:
            logger.error(f"Error in /ai analyze_image command: {e}", exc_info=True)
            await interaction.followup.send("❌ An error occurred while analyzing the image.")

    @ai_group.command(name="code", description="Generates a code snippet based on an instruction.")
    @app_commands.describe(
        language="The programming language for the snippet (e.g., python, javascript).",
        instruction="A description of what you want the code to do."
    )
    async def code(interaction: discord.Interaction, language: str, instruction: str):
        """Generates a code snippet."""
        await interaction.response.defer(thinking=True)
        try:
            # Use a more powerful model for better code generation
            from gemini_config import get_model
            model = get_model('flash158bn')  # Fast 8B model for code generation

            prompt = (f"Generate a code snippet in the language '{language}' that does the following: {instruction}. "
                      f"Only return the raw code, without any explanation or introductory text.")

            response = await model.generate_content_async(prompt)
            
            # Clean up the response to ensure it's just code
            cleaned_code = response.text.strip().replace("`", "")

            # Handle long code snippets by splitting them
            if len(cleaned_code) > 1900:
                # Split into multiple messages
                chunks = [cleaned_code[i:i+1900] for i in range(0, len(cleaned_code), 1900)]
                
                # Send first chunk with header
                await interaction.followup.send(f"Here is your `{language}` code snippet:\n```{language}\n{chunks[0]}\n```")
                
                # Send remaining chunks
                for i, chunk in enumerate(chunks[1:], 1):
                    await interaction.followup.send(f"```{language}\n{chunk}\n```")
            else:
                await interaction.followup.send(f"Here is your `{language}` code snippet:\n```{language}\n{cleaned_code}\n```")

        except Exception as e:
            logger.error(f"Error in /ai code command: {e}", exc_info=True)
            await interaction.followup.send("❌ An error occurred while generating the code.")

    @ai_group.command(name="analyze_data", description="Analyzes documents (PDF, Excel, Word, CSV, TXT) and answers questions about them.")
    @app_commands.describe(
        document="The document to analyze (supports PDF, Excel, Word, CSV, TXT files).",
        query="The question you have about the data/content in the document."
    )
    async def analyze_data(interaction: discord.Interaction, document: discord.Attachment, query: str):
        """Analyzes an uploaded document of various formats."""
        
        # Check file size (limit to 25MB)
        if document.size > 25 * 1024 * 1024:
            await interaction.response.send_message("❌ File too large. Maximum size is 25MB.", ephemeral=True)
            return
        
        file_type = get_file_type(document.filename)
        
        # Check supported file types
        supported_types = ['pdf', 'word', 'excel', 'csv', 'text', 'json']
        if file_type not in supported_types:
            supported_extensions = "PDF, DOCX, XLSX, CSV, TXT, MD, LOG, JSON"
            await interaction.response.send_message(
                f"❌ Unsupported file type. Supported formats: {supported_extensions}", 
                ephemeral=True
            )
            return

        await interaction.response.defer(thinking=True)
        
        try:
            # Read the file
            file_bytes = await document.read()
            
            # Process based on file type
            if file_type == 'pdf':
                content = await process_pdf_file(file_bytes)
                file_icon = "📄"
            elif file_type == 'word':
                content = await process_word_file(file_bytes)
                file_icon = "📝"
            elif file_type == 'excel':
                content = await process_excel_file(file_bytes, document.filename)
                file_icon = "📊"
            elif file_type == 'csv':
                content = await process_csv_file(file_bytes)
                file_icon = "📈"
            elif file_type == 'text':
                content = await process_text_file(file_bytes)
                file_icon = "📋"
            elif file_type == 'json':
                content = await process_text_file(file_bytes)
                file_icon = "🔧"
            else:
                content = "Unsupported file type"
                file_icon = "❓"

            if content.startswith("Error"):
                await interaction.followup.send(f"❌ {content}")
                return

            # Use Gemini to analyze the content
            from gemini_config import get_model
            model = get_model('flash15normal')  # Fast processing for document analysis
            
            prompt = (
                f"You are an expert document analyst. I will provide you with content from a {file_type.upper()} file "
                "and a user's question. Analyze the content thoroughly and provide a comprehensive answer.\n\n"
                f"--- DOCUMENT CONTENT ---\n{content}\n\n"
                f"--- USER'S QUESTION ---\n{query}\n\n"
                "--- YOUR ANALYSIS AND ANSWER ---\n"
                "Please provide a detailed analysis addressing the user's question. Include relevant data points, "
                "insights, patterns, or specific information from the document that answers their question."
            )
            
            response = await model.generate_content_async(prompt)

            # Create response embed
            embed = discord.Embed(
                title=f"{file_icon} Document Analysis Result",
                color=discord.Color.teal()
            )
            
            # Add file info
            file_size_mb = document.size / (1024 * 1024)
            embed.add_field(
                name="📁 Document Info", 
                value=f"**File:** {document.filename}\n**Type:** {file_type.upper()}\n**Size:** {file_size_mb:.1f} MB", 
                inline=True
            )
            
            # Add query
            embed.add_field(name="❓ Your Question", value=query, inline=False)
            
            # Add analysis (split if too long)
            analysis_text = response.text
            if len(analysis_text) > 1024:
                # Split into multiple fields if too long
                embed.add_field(name="🤖 AI Analysis (Part 1)", value=analysis_text[:1024], inline=False)
                remaining = analysis_text[1024:]
                if len(remaining) > 1024:
                    embed.add_field(name="🤖 AI Analysis (Part 2)", value=remaining[:1024], inline=False)
                    if len(remaining) > 1024:
                        embed.add_field(name="🤖 AI Analysis (Part 3)", value=remaining[1024:2048], inline=False)
                else:
                    embed.add_field(name="🤖 AI Analysis (Part 2)", value=remaining, inline=False)
            else:
                embed.add_field(name="🤖 AI Analysis", value=analysis_text, inline=False)
            
            embed.set_footer(text=f"Analyzed by Gemini AI • Processing time: {file_type} format")
            
            await interaction.followup.send(embed=embed)

        except Exception as e:
            logger.error(f"Error in /ai analyze_data command: {e}", exc_info=True)
            await interaction.followup.send(
                f"❌ An error occurred while processing the {file_type} file. "
                "The file might be corrupted, password-protected, or the query too complex."
            )

    @ai_group.command(name="adventure", description="Starts a text-based adventure story.")
    @app_commands.describe(
        theme="The theme of your adventure (e.g., 'a haunted spaceship', 'a mystical forest').",
        template="Choose a predefined adventure template (optional)."
    )
    async def adventure(interaction: discord.Interaction, theme: str, template: str = "custom"):
        """Starts a text-based adventure game."""
        await interaction.response.defer(thinking=True)
        try:
            from gemini_config import get_model
            model = get_model('flash158bn')  # Fast 8B model for adventure games
            
            # Adventure templates
            templates = {
                "custom": {
                    "prompt": (
                        "Act as an expert storyteller and text-adventure guide. Start a brand new, engaging story for the user "
                        f"based on the theme: '{theme}'.\n\n"
                        "Your task is to:\n"
                        "1. Describe the opening scene in a vivid, immersive paragraph.\n"
                        "2. End your response by giving the user three distinct, actionable choices for what to do next. "
                        "Label them clearly as A, B, and C."
                    ),
                    "color": 0x8B4513,
                    "title": f"The Adventure of {theme.title()} Begins..."
                },
                "fantasy": {
                    "prompt": (
                        f"You are a master fantasy storyteller. Create an epic fantasy adventure based on the theme: '{theme}'.\n\n"
                        "Include these elements:\n"
                        "- A magical world with mystical creatures\n"
                        "- A hero's journey beginning\n"
                        "- Ancient prophecies or legends\n"
                        "- Three choices: A) Brave the unknown, B) Seek wisdom, C) Gather allies\n"
                        "Make it feel like an epic fantasy novel opening."
                    ),
                    "color": 0x4B0082,
                    "title": f"🏰 Fantasy Quest: {theme.title()}"
                },
                "scifi": {
                    "prompt": (
                        f"You are a sci-fi adventure writer. Create a futuristic adventure based on the theme: '{theme}'.\n\n"
                        "Include these elements:\n"
                        "- Advanced technology and space exploration\n"
                        "- AI companions or robots\n"
                        "- Galactic mysteries or alien encounters\n"
                        "- Three choices: A) Use technology, B) Trust instincts, C) Seek allies\n"
                        "Make it feel like a space opera beginning."
                    ),
                    "color": 0x00CED1,
                    "title": f"🚀 Sci-Fi Mission: {theme.title()}"
                },
                "horror": {
                    "prompt": (
                        f"You are a master of horror storytelling. Create a spine-chilling adventure based on the theme: '{theme}'.\n\n"
                        "Include these elements:\n"
                        "- Atmospheric dread and suspense\n"
                        "- Supernatural elements or psychological horror\n"
                        "- Hidden dangers and mysterious clues\n"
                        "- Three choices: A) Investigate further, B) Run and hide, C) Fight back\n"
                        "Make it genuinely scary and suspenseful."
                    ),
                    "color": 0x8B0000,
                    "title": f"👻 Horror Tale: {theme.title()}"
                },
                "mystery": {
                    "prompt": (
                        f"You are a detective story writer. Create a mystery adventure based on the theme: '{theme}'.\n\n"
                        "Include these elements:\n"
                        "- A puzzling mystery to solve\n"
                        "- Clues and evidence to discover\n"
                        "- Suspicious characters or situations\n"
                        "- Three choices: A) Investigate clues, B) Question witnesses, C) Follow hunches\n"
                        "Make it feel like a detective novel opening."
                    ),
                    "color": 0x2F4F4F,
                    "title": f"🔍 Mystery Case: {theme.title()}"
                },
                "western": {
                    "prompt": (
                        f"You are a western adventure writer. Create a wild west adventure based on the theme: '{theme}'.\n\n"
                        "Include these elements:\n"
                        "- Frontier towns and vast landscapes\n"
                        "- Outlaws, sheriffs, or cowboys\n"
                        "- Gold rushes or land disputes\n"
                        "- Three choices: A) Draw your gun, B) Negotiate peace, C) Ride away\n"
                        "Make it feel like a classic western movie."
                    ),
                    "color": 0xD2691E,
                    "title": f"🤠 Western Frontier: {theme.title()}"
                },
                "cyberpunk": {
                    "prompt": (
                        f"You are a cyberpunk storyteller. Create a neon-lit adventure based on the theme: '{theme}'.\n\n"
                        "Include these elements:\n"
                        "- High-tech, low-life atmosphere\n"
                        "- Corporate intrigue or street gangs\n"
                        "- Cybernetic enhancements and hacking\n"
                        "- Three choices: A) Hack the system, B) Street fight, C) Corporate deal\n"
                        "Make it feel like a cyberpunk novel opening."
                    ),
                    "color": 0xFF1493,
                    "title": f"💻 Cyberpunk Night: {theme.title()}"
                }
            }
            
            # Get template or use custom
            template_data = templates.get(template.lower(), templates["custom"])
            
            response = await model.generate_content_async(template_data["prompt"])
            
            embed = discord.Embed(
                title=template_data["title"],
                description=response.text,
                color=template_data["color"]
            )
            embed.set_footer(text="Read the story and type your choice (A, B, or C) in the chat!")

            await interaction.followup.send(embed=embed)

        except Exception as e:
            logger.error(f"Error in /ai adventure command: {e}", exc_info=True)
            await interaction.followup.send("❌ The ancient scrolls are blank... The AI could not begin an adventure.")

    @ai_group.command(name="remindme", description="Sets a reminder for you.")
    @app_commands.describe(
        when="How long to wait before reminding you (e.g., 10).",
        time_unit="The unit of time (minutes, hours, or days).",
        reminder="The text of the reminder."
    )
    @app_commands.choices(time_unit=[
        discord.app_commands.Choice(name="Minutes", value="minutes"),
        discord.app_commands.Choice(name="Hours", value="hours"),
        discord.app_commands.Choice(name="Days", value="days"),
    ])
    async def remindme(interaction: discord.Interaction, when: int, time_unit: str, reminder: str):
        """Sets a reminder for a user."""
        seconds = 0
        if time_unit == "minutes":
            seconds = when * 60
        elif time_unit == "hours":
            seconds = when * 3600
        elif time_unit == "days":
            seconds = when * 86400

        if seconds <= 0:
            await interaction.response.send_message("❌ Please provide a valid positive time.", ephemeral=True)
            return

        # Acknowledge the command immediately
        await interaction.response.send_message(f"✅ Got it! I will remind you about `{reminder}` in {when} {time_unit}.")

        # Wait for the specified duration
        await asyncio.sleep(seconds)

        # Send the reminder, trying to DM the user first
        try:
            await interaction.user.send(f"⏰ **Reminder:** {reminder}")
        except discord.Forbidden:
            # If DMs are blocked, send it in the channel where the command was used
            try:
                await interaction.channel.send(f"⏰ {interaction.user.mention}, here is your reminder: {reminder}")
            except Exception as e:
                logger.error(f"Failed to send reminder in channel: {e}")

    @ai_group.command(name="research", description="Answers a specific question based on the content of a URL.")
    @app_commands.describe(
        url="The URL of the webpage to research.",
        question="The specific question you want to ask about the content."
    )
    async def research(interaction: discord.Interaction, url: str, question: str):
        """Answers a question based on a webpage's content."""
        await interaction.response.defer(thinking=True)
        try:
            async with aiohttp.ClientSession() as session:
                async with session.get(url) as response:
                    if response.status != 200:
                        await interaction.followup.send(f"❌ Failed to fetch webpage. Status code: {response.status}")
                        return
                    html = await response.text()

            soup = BeautifulSoup(html, 'html.parser')
            page_text = ' '.join(soup.stripped_strings)

            if not page_text:
                await interaction.followup.send("❌ Could not extract any text from the webpage.")
                return
                
            from gemini_config import get_model
            model = get_model('pro15creative')  # High creativity for task execution # Use a Pro model for better comprehension
            
            prompt = (
                "You are a research assistant. Based *only* on the following text from a webpage, "
                f"answer the user's question. If the answer is not contained within the text, "
                "state that the information could not be found.\n\n"
                f"--- WEBPAGE TEXT ---\n{page_text[:30000]}\n\n" # Truncate for API limits
                f"--- USER QUESTION ---\n{question}\n\n"
                "--- ANSWER ---"
            )
            
            ai_response = await model.generate_content_async(prompt)

            embed = discord.Embed(
                title=f"🔎 Research Results for: {url}",
                color=discord.Color.dark_grey()
            )
            embed.add_field(name="Your Question", value=question, inline=False)
            embed.add_field(name="AI's Answer", value=ai_response.text, inline=False)
            await interaction.followup.send(embed=embed)

        except Exception as e:
            logger.error(f"Error in /ai research command: {e}", exc_info=True)
            await interaction.followup.send("❌ An error occurred while researching the webpage.")

    @utility_group.command(name="user_info", description="Displays detailed information about a user.")
    @app_commands.describe(member="The user to get info about (defaults to yourself).")
    async def user_info(interaction: discord.Interaction, member: discord.Member = None):
        """Provides detailed information about a server member."""

        # If no member is specified, the target is the person who ran the command
        target = member or interaction.user

        # Ensure we have the full member object, which includes server-specific info
        if not isinstance(target, discord.Member):
            target = interaction.guild.get_member(target.id)
            if not target:
                await interaction.response.send_message("Could not find that member in this server.", ephemeral=True)
                return
                
        await interaction.response.defer(thinking=True)

        try:
            # Create a beautiful embed to display the information
            embed = discord.Embed(
                title=f"👤 User Information",
                color=target.top_role.color if target.roles else discord.Color.default()
            )
            
            if target.avatar:
                embed.set_thumbnail(url=target.avatar.url)
                
            # --- Basic Information ---
            embed.add_field(name="Display Name", value=target.display_name, inline=True)
            # Handle the new @username system vs. the old #discriminator system
            if target.discriminator == '0':
                embed.add_field(name="Username", value=f"@{target.name}", inline=True)
            else:
                embed.add_field(name="Username", value=f"{target.name}#{target.discriminator}", inline=True)
            
            embed.add_field(name="User ID", value=f"`{target.id}`", inline=False)
            
            # --- Dates ---
            # Using Discord's built-in timestamp formatting for automatic localization
            embed.add_field(name="Account Created", value=f"<t:{int(target.created_at.timestamp())}:F>", inline=False)
            embed.add_field(name="Joined Server", value=f"<t:{int(target.joined_at.timestamp())}:F>", inline=False)
            
            # --- Roles ---
            # Exclude the @everyone role and list the others
            roles = [role.mention for role in reversed(target.roles) if role.name != "@everyone"]
            if roles:
                role_str = ", ".join(roles)
                # Ensure the role string doesn't exceed the field limit
                if len(role_str) > 1024:
                    role_str = role_str[:1020] + "..."
                embed.add_field(name=f"Roles [{len(roles)}]", value=role_str, inline=False)
            else:
                embed.add_field(name="Roles", value="No roles", inline=False)

            await interaction.followup.send(embed=embed)

        except Exception as e:
            logger.error(f"Error in /ai user_info command: {e}", exc_info=True)
            await interaction.followup.send("❌ An error occurred while fetching user information.")

    @utility_group.command(name="avatar", description="Displays a user's avatar in high resolution.")
    @app_commands.describe(member="The user whose avatar you want to see (defaults to yourself).")
    async def avatar(interaction: discord.Interaction, member: discord.Member = None):
        """Displays a user's avatar."""

        # If no member is specified, the target is the person who ran the command
        target = member or interaction.user

        await interaction.response.defer(thinking=True)

        try:
            # Create an embed to display the avatar
            # The title is a direct link to the image file
            embed = discord.Embed(
                title=f"Avatar for {target.display_name}",
                color=target.top_role.color if isinstance(target, discord.Member) else discord.Color.default(),
                url=target.display_avatar.url
            )

            # The display_avatar property smartly gets the server-specific avatar if available,
            # otherwise falls back to the user's global avatar.
            embed.set_image(url=target.display_avatar.url)
            embed.set_footer(text=f"Requested by {interaction.user.display_name}")

            await interaction.followup.send(embed=embed)

        except Exception as e:
            logger.error(f"Error in /ai avatar command: {e}", exc_info=True)
            await interaction.followup.send("❌ An error occurred while fetching the avatar.")

    @ai_group.command(name="image_generator", description="Generates an image using Google Gemini AI from a text description.")
    @app_commands.describe(prompt="A description of the image you want to create.")
    async def image_generator(interaction: discord.Interaction, prompt: str):
        """Generates an image using the confirmed working google.genai client method."""
        await interaction.response.defer(thinking=True)
        try:
            # Call the new working helper function
            pil_image = await generate_with_v2_client(prompt)

            if pil_image:
                # Convert the PIL Image object to bytes to send in Discord
                with io.BytesIO() as image_binary:
                    pil_image.save(image_binary, 'PNG')
                    image_binary.seek(0)
                    image_file = discord.File(fp=image_binary, filename='gemini_generated_image.png')
                    
                    embed = discord.Embed(
                        title="🖼️ Google Gemini Generated Image",
                        description=f"**Prompt:** {prompt}",
                        color=discord.Color.dark_magenta()
                    )
                    embed.set_image(url="attachment://gemini_generated_image.png")
                    embed.set_footer(text="Generated with Google Gemini 2.0 Flash Image Generation")
                    
                    await interaction.followup.send(embed=embed, file=image_file)
            else:
                await interaction.followup.send("❌ Could not generate an image. The model may have refused the prompt or all API keys failed.")

        except Exception as e:
            logger.error(f"Error in /ai image_generator command: {e}", exc_info=True)
            await interaction.followup.send("❌ An unexpected error occurred while generating your image.")

    @ai_group.command(name="design_logo", description="Generates a professional logo design using AI.")
    @app_commands.describe(
        company_name="The name of the company or brand for the logo.",
        industry="The industry or business type (e.g., tech, food, fitness, gaming).",
        style="The design style you prefer (e.g., modern, vintage, minimalist, colorful).",
        colors="Preferred colors for the logo (e.g., blue and white, red and gold)."
    )
    async def design_logo(interaction: discord.Interaction, company_name: str, industry: str, style: str = "modern", colors: str = "professional colors"):
        """Generates a professional logo design using AI."""
        await interaction.response.defer(thinking=True)
        try:
            # Create a detailed prompt for logo generation
            logo_prompt = (
                f"Create a professional logo design for '{company_name}', a {industry} company. "
                f"Style: {style}. Colors: {colors}. "
                f"The logo should be clean, scalable, and suitable for business use. "
                f"Make it a simple, iconic design that works well at different sizes. "
                f"Include only the logo design without any background text or additional elements. "
                f"The design should be centered and have good contrast."
            )
            
            # Generate the logo using the AI
            pil_image = await generate_with_v2_client(logo_prompt)

            if pil_image:
                # Convert the PIL Image object to bytes to send in Discord
                with io.BytesIO() as image_binary:
                    pil_image.save(image_binary, 'PNG')
                    image_binary.seek(0)
                    image_file = discord.File(fp=image_binary, filename=f'{company_name}_logo.png')
                    
                    embed = discord.Embed(
                        title="🎨 AI-Generated Logo Design",
                        description=f"**Company:** {company_name}\n**Industry:** {industry}\n**Style:** {style}\n**Colors:** {colors}",
                        color=discord.Color.blue()
                    )
                    embed.set_image(url=f"attachment://{company_name}_logo.png")
                    embed.add_field(
                        name="📋 Logo Specifications", 
                        value=f"• **Company Name:** {company_name}\n• **Industry:** {industry}\n• **Design Style:** {style}\n• **Color Scheme:** {colors}",
                        inline=False
                    )
                    embed.add_field(
                        name="💡 Usage Tips", 
                        value="• This logo is ready for business use\n• Works well on websites, business cards, and merchandise\n• Consider getting a vector version for scaling\n• Test on different backgrounds for visibility",
                        inline=False
                    )
                    embed.set_footer(text="Generated with JiNsX AI Bot • Professional Logo Design")
                    
                    await interaction.followup.send(embed=embed, file=image_file)
            else:
                await interaction.followup.send("❌ Could not generate a logo. Please try adjusting your specifications or try again later.")

        except Exception as e:
            logger.error(f"Error in /ai design_logo command: {e}", exc_info=True)
            await interaction.followup.send("❌ An unexpected error occurred while generating your logo design.")

    @ai_group.command(name="edit_image", description="Edits an image using an instruction.")
    @app_commands.describe(
        image="The image you want to edit.",
        instruction="The edit to perform (e.g., 'add a hat on the cat')."
    )
    async def edit_image(interaction: discord.Interaction, image: discord.Attachment, instruction: str):
        """Handles image uploads and calls the AI editing function."""
        if not image.content_type or not image.content_type.startswith("image/"):
            await interaction.response.send_message("❌ Please upload a valid image file.", ephemeral=True)
            return

        await interaction.response.defer(thinking=True)
        try:
            # Read the uploaded image and convert it to a PIL Image object
            image_bytes = await image.read()
            original_pil_image = Image.open(io.BytesIO(image_bytes))

            # Call our new async helper to get the edited image
            edited_pil_image = await edit_image_async(original_pil_image, instruction)

            if edited_pil_image:
                # Convert the edited PIL image back to bytes to send in Discord
                with io.BytesIO() as image_binary:
                    edited_pil_image.save(image_binary, 'PNG')
                    image_binary.seek(0)
                    edited_file = discord.File(fp=image_binary, filename='edited_image.png')

                    embed = discord.Embed(
                        title="🎨 Image Edited Successfully!",
                        description=f"**Instruction:** `{instruction}`",
                        color=discord.Color.orange()
                    )
                    # Set the main image to the new, edited version
                    embed.set_image(url="attachment://edited_image.png")
                    # Set the thumbnail to the original image for a "before & after" effect
                    embed.set_thumbnail(url=image.url)
                    
                    await interaction.followup.send(embed=embed, file=edited_file)
            else:
                await interaction.followup.send("❌ Could not edit the image. The model may have refused the prompt.")

        except Exception as e:
            logger.error(f"Error in /ai edit_image command: {e}", exc_info=True)
            await interaction.followup.send("❌ An unexpected error occurred while editing your image.")

    async def fetch_image_from_url(url: str):
        """Fetch image from URL and return PIL Image"""
        try:
            import aiohttp
            async with aiohttp.ClientSession() as session:
                async with session.get(url) as response:
                    if response.status == 200:
                        image_data = await response.read()
                        from PIL import Image
                        import io
                        image = Image.open(io.BytesIO(image_data))
                        return image
                    else:
                        logger.error(f"Failed to fetch image from URL: {response.status}")
                        return None
        except Exception as e:
            logger.error(f"Error fetching image from URL: {e}")
            return None

    def get_image_from_attachment(attachment):
        """Convert Discord attachment to PIL Image"""
        try:
            import io
            from PIL import Image
            
            # Download the attachment
            image_data = attachment.read()
            image = Image.open(io.BytesIO(image_data))
            return image
        except Exception as e:
            logger.error(f"Error processing attachment: {e}")
            return None

    def add_text_to_image(image, top_text: str, bottom_text: str):
        """Add text overlay to an image to create a meme"""
        try:
            from PIL import Image, ImageDraw, ImageFont
            import os
            
            # Create a copy of the image to work with
            img = image.copy()
            draw = ImageDraw.Draw(img)
            
            # Get image dimensions
            width, height = img.size
            
            # Try to load a font, fall back to default if not available
            font_size = max(width // 15, 20)  # Responsive font size
            
            # Try different font paths for different operating systems
            font_paths = [
                "arial.ttf",  # Windows
                "C:/Windows/Fonts/arial.ttf",  # Windows full path
                "C:/Windows/Fonts/Arial.ttf",  # Windows full path
                "/System/Library/Fonts/Arial.ttf",  # macOS
                "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf",  # Linux
                "/usr/share/fonts/TTF/Arial.ttf",  # Linux alternative
            ]
            
            font = None
            for font_path in font_paths:
                try:
                    font = ImageFont.truetype(font_path, font_size)
                    break
                except:
                    continue
            
            if font is None:
                # Fall back to default font
                font = ImageFont.load_default()
            
            # Function to wrap text
            def wrap_text(text, max_width):
                words = text.split()
                lines = []
                current_line = []
                
                for word in words:
                    test_line = ' '.join(current_line + [word])
                    bbox = draw.textbbox((0, 0), test_line, font=font)
                    text_width = bbox[2] - bbox[0]
                    
                    if text_width <= max_width:
                        current_line.append(word)
                    else:
                        if current_line:
                            lines.append(' '.join(current_line))
                            current_line = [word]
                        else:
                            lines.append(word)
                
                if current_line:
                    lines.append(' '.join(current_line))
                
                return lines
            
            # Wrap text for top and bottom
            top_lines = wrap_text(top_text.upper(), width * 0.9)
            bottom_lines = wrap_text(bottom_text.upper(), width * 0.9)
            
            # Draw top text with black outline and white fill
            y_offset = 10
            for line in top_lines:
                bbox = draw.textbbox((0, 0), line, font=font)
                text_width = bbox[2] - bbox[0]
                text_height = bbox[3] - bbox[1]
                x = (width - text_width) // 2
                y = y_offset
                
                # Draw dark background rectangle for better readability
                padding = 5
                bg_bbox = [
                    x - padding,
                    y - padding,
                    x + text_width + padding,
                    y + text_height + padding
                ]
                draw.rectangle(bg_bbox, fill=(0, 0, 0))  # Solid black background
                
                # Draw black outline (thicker for better visibility)
                for dx in [-3, -2, -1, 0, 1, 2, 3]:
                    for dy in [-3, -2, -1, 0, 1, 2, 3]:
                        draw.text((x + dx, y + dy), line, fill='black', font=font)
                
                # Draw white text
                draw.text((x, y), line, fill='white', font=font)
                y_offset += text_height + 10
            
            # Draw bottom text with black outline and white fill
            y_offset = height - 10
            for line in reversed(bottom_lines):
                bbox = draw.textbbox((0, 0), line, font=font)
                text_width = bbox[2] - bbox[0]
                text_height = bbox[3] - bbox[1]
                x = (width - text_width) // 2
                y = y_offset - text_height
                
                # Draw dark background rectangle for better readability
                padding = 5
                bg_bbox = [
                    x - padding,
                    y - padding,
                    x + text_width + padding,
                    y + text_height + padding
                ]
                draw.rectangle(bg_bbox, fill=(0, 0, 0))  # Solid black background
                
                # Draw black outline (thicker for better visibility)
                for dx in [-3, -2, -1, 0, 1, 2, 3]:
                    for dy in [-3, -2, -1, 0, 1, 2, 3]:
                        draw.text((x + dx, y + dy), line, fill='black', font=font)
                
                # Draw white text
                draw.text((x, y), line, fill='white', font=font)
                y_offset -= text_height + 10
            
            return img
            
        except Exception as e:
            logger.error(f"Error adding text to image: {e}")
            return image  # Return original image if text overlay fails

    @meme_group.command(name="create", description="Creates a meme by generating an image and adding text.")
    @app_commands.describe(
        image_prompt="A description of the image for the meme (e.g., 'a confused cat looking at math'). Leave empty if using image_url.",
        top_text="Text to place at the top of the meme.",
        bottom_text="Text to place at the bottom of the meme.",
        image_url="URL of an image to use for the meme (optional)."
    )
    async def create_meme(interaction: discord.Interaction, top_text: str, bottom_text: str, image_prompt: str = None, image_url: str = None):
        """Creates a meme using AI-generated image or URL image with text overlay."""
        
        await interaction.response.defer(thinking=True)
        
        try:
            pil_image = None
            image_source = ""
            
            # Try URL first if provided
            if image_url:
                pil_image = await fetch_image_from_url(image_url)
                image_source = f"Image from URL: {image_url}"
            
            # If no URL or URL failed, try AI generation
            elif image_prompt:
                pil_image = await generate_with_v2_client(image_prompt)
                image_source = f"AI Generated: {image_prompt}"
            
            # If no image source provided, show error
            else:
                await interaction.followup.send("❌ **Please provide either:**\n• An image URL\n• An image prompt for AI generation")
                return
            
            if not pil_image:
                await interaction.followup.send(f"❌ **Failed to get image for meme.**\n\n**Debug Info:**\n- Source: {image_source}\n- Please try a different image or prompt.")
                return
            
            # Add text overlay to create the meme
            meme_image = add_text_to_image(pil_image, top_text, bottom_text)
            
            # Convert PIL image to Discord file
            with io.BytesIO() as image_binary:
                meme_image.save(image_binary, 'PNG')
                image_binary.seek(0)
                image_file = discord.File(fp=image_binary, filename='gemini_generated_meme.png')
            
            # Create embed with the meme
            embed = discord.Embed(
                title="🎭 Generated Meme",
                description=f"**Top:** {top_text}\n**Bottom:** {bottom_text}",
                color=discord.Color.orange()
            )
            embed.set_image(url="attachment://gemini_generated_meme.png")
            embed.add_field(name="Image Source", value=image_source, inline=False)
            embed.set_footer(text="Generated with JiNsX AI Bot")
            
            await interaction.followup.send(embed=embed, file=image_file)
            
        except Exception as e:
            logger.error(f"Error in create_meme command: {e}", exc_info=True)
            await interaction.followup.send("❌ An error occurred while creating your meme. Please try again.")





    @admin_group.command(name="add_faq", description="[Admin] Adds a question and answer to the FAQ bot.")
    @app_commands.checks.has_permissions(manage_guild=True)
    @app_commands.describe(question="The question users might ask.", answer="The official answer to the question.")
    async def add_faq(interaction: discord.Interaction, question: str, answer: str):
        """Adds a new FAQ to the knowledge base using Supabase."""
        try:
            # Get Supabase instance
            from supabase_client import get_supabase
            supabase = get_supabase()
            
            if not supabase:
                await interaction.response.send_message("❌ Database not available. Please check configuration.", ephemeral=True)
                return
            
            # Add FAQ to Supabase
            success = await supabase.add_faq_entry(
                question=question,
                answer=answer,
                guild_id=str(interaction.guild.id)
            )
            
            if success:
                # Get total FAQs for this guild
                faqs = await supabase.get_faq_entries(guild_id=str(interaction.guild.id))
                
                embed = discord.Embed(
                    title="✅ FAQ Added Successfully",
                    description=f"**Question:** {question}\n**Answer:** {answer}",
                    color=discord.Color.green()
                )
                embed.set_footer(text=f"Total FAQs: {len(faqs)}")
                
                await interaction.response.send_message(embed=embed, ephemeral=True)
            else:
                await interaction.response.send_message("❌ Failed to add FAQ to database.", ephemeral=True)
            
        except Exception as e:
            logger.error(f"Error in /ai add_faq command: {e}", exc_info=True)
            await interaction.response.send_message("❌ An error occurred while adding the FAQ.", ephemeral=True)

    @admin_group.command(name="list_faq", description="[Admin] Lists all FAQ entries for this server.")
    @app_commands.checks.has_permissions(manage_guild=True)
    async def list_faq(interaction: discord.Interaction):
        """Lists all FAQ entries for the guild."""
        try:
            from supabase_client import get_supabase
            supabase = get_supabase()
            
            if not supabase:
                await interaction.response.send_message("❌ Database not available.", ephemeral=True)
                return
            
            faqs = await supabase.get_faq_entries(guild_id=str(interaction.guild.id))
            
            if not faqs:
                embed = discord.Embed(
                    title="📋 FAQ Entries",
                    description="No FAQ entries found for this server.\nUse `/ai add_faq` to add some!",
                    color=discord.Color.blue()
                )
                await interaction.response.send_message(embed=embed, ephemeral=True)
                return
            
            embed = discord.Embed(
                title=f"📋 FAQ Entries ({len(faqs)} total)",
                color=discord.Color.blue()
            )
            
            for i, faq in enumerate(faqs, 1):
                usage_count = faq.get('usage_count', 0)
                embed.add_field(
                    name=f"{i}. {faq['question']}",
                    value=f"**Answer:** {faq['answer'][:100]}{'...' if len(faq['answer']) > 100 else ''}\n**Usage:** {usage_count} times",
                    inline=False
                )
            
            await interaction.response.send_message(embed=embed, ephemeral=True)
            
        except Exception as e:
            logger.error(f"Error in /ai list_faq command: {e}", exc_info=True)
            await interaction.response.send_message("❌ An error occurred while listing FAQs.", ephemeral=True)

    @admin_group.command(name="search_faq", description="Search FAQ entries for this server.")
    @app_commands.describe(query="Search term to look for in questions and answers.")
    async def search_faq(interaction: discord.Interaction, query: str):
        """Search FAQ entries for the guild."""
        try:
            from supabase_client import get_supabase
            supabase = get_supabase()
            
            if not supabase:
                await interaction.response.send_message("❌ Database not available.", ephemeral=True)
                return
            
            faqs = await supabase.get_faq_entries(guild_id=str(interaction.guild.id))
            
            if not faqs:
                await interaction.response.send_message("📋 No FAQ entries found for this server.", ephemeral=True)
                return
            
            # Simple search (case-insensitive)
            query_lower = query.lower()
            matching_faqs = []
            
            for faq in faqs:
                if (query_lower in faq['question'].lower() or 
                    query_lower in faq['answer'].lower()):
                    matching_faqs.append(faq)
            
            if not matching_faqs:
                embed = discord.Embed(
                    title="🔍 FAQ Search Results",
                    description=f"No FAQ entries found matching '{query}'",
                    color=discord.Color.orange()
                )
                await interaction.response.send_message(embed=embed, ephemeral=True)
                return
            
            embed = discord.Embed(
                title=f"🔍 FAQ Search Results ({len(matching_faqs)} found)",
                description=f"Search term: '{query}'",
                color=discord.Color.green()
            )
            
            for i, faq in enumerate(matching_faqs, 1):
                usage_count = faq.get('usage_count', 0)
                embed.add_field(
                    name=f"{i}. {faq['question']}",
                    value=f"**Answer:** {faq['answer']}\n**Usage:** {usage_count} times",
                    inline=False
                )
            
            await interaction.response.send_message(embed=embed, ephemeral=True)
            
        except Exception as e:
            logger.error(f"Error in /ai search_faq command: {e}", exc_info=True)
            await interaction.response.send_message("❌ An error occurred while searching FAQs.", ephemeral=True)

    @admin_group.command(name="emoji_stats", description="[Admin] Shows a leaderboard of the most used custom emojis.")
    @app_commands.checks.has_permissions(manage_guild=True)
    async def emoji_stats(interaction: discord.Interaction):
        """Scans messages to find the most used custom emojis."""
        await interaction.response.defer(thinking=True, ephemeral=True) # Ephemeral so only the admin sees it
        
        # Regex to find custom emojis in messages: <:name:id> or <a:name:id>
        emoji_regex = re.compile(r'<a?:\w+:\d+>')
        emoji_counter = Counter()
        
        message_count = 0
        try:
            for channel in interaction.guild.text_channels:
                if channel.permissions_for(interaction.guild.me).read_message_history:
                    async for message in channel.history(limit=2000):
                        message_count += 1
                        found_emojis = emoji_regex.findall(message.content)
                        emoji_counter.update(found_emojis)

            if not emoji_counter:
                return await interaction.followup.send("No custom emojis found in recent messages.", ephemeral=True)
            
            # Format the leaderboard
            leaderboard = ""
            for i, (emoji, count) in enumerate(emoji_counter.most_common(10), 1):
                leaderboard += f"{i}. {emoji} - Used {count} times\n"
                
            embed = discord.Embed(
                title="🏆 Top 10 Custom Emojis",
                description=leaderboard,
                color=discord.Color.yellow()
            )
            embed.set_footer(text=f"Scanned {message_count} recent messages.")
            
            await interaction.followup.send(embed=embed, ephemeral=True)

        except Exception as e:
            logger.error(f"Error in /ai emoji_stats command: {e}", exc_info=True)
            await interaction.followup.send("❌ An error occurred while scanning for emojis.", ephemeral=True)

    @admin_group.command(name="setup_verification", description="[Admin] Sets up the verification system for the server.")
    @app_commands.checks.has_permissions(manage_guild=True)
    async def setup_verification(interaction: discord.Interaction):
        """Helps server admins set up the verification system"""
        await interaction.response.defer(thinking=True, ephemeral=True)
        
        try:
            guild = interaction.guild
            
            # Check if roles exist
            unverified_role = discord.utils.get(guild.roles, name="Unverified")
            verified_role = discord.utils.get(guild.roles, name="Verified")
            
            embed = discord.Embed(
                title="🔧 Verification System Setup Guide",
                description="Here's what you need to do to set up the verification system:",
                color=discord.Color.blue()
            )
            
            # Role status
            if unverified_role and verified_role:
                embed.add_field(
                    name="✅ Roles Status", 
                    value="Both 'Unverified' and 'Verified' roles exist!", 
                    inline=False
                )
            else:
                missing_roles = []
                if not unverified_role:
                    missing_roles.append("Unverified")
                if not verified_role:
                    missing_roles.append("Verified")
                
                embed.add_field(
                    name="❌ Missing Roles", 
                    value=f"Please create these roles: {', '.join(missing_roles)}", 
                    inline=False
                )
            
            # Channel status
            verify_channel = discord.utils.get(guild.text_channels, name="verify")
            if verify_channel:
                embed.add_field(
                    name="✅ Verification Channel", 
                    value=f"Found: #{verify_channel.name}", 
                    inline=False
                )
            else:
                embed.add_field(
                    name="❌ Verification Channel", 
                    value="Please create a channel named 'verify'", 
                    inline=False
                )
            
            # Bot permissions
            bot_member = guild.me
            required_permissions = ["manage_roles", "send_messages", "embed_links"]
            missing_permissions = []
            
            for permission in required_permissions:
                if not getattr(bot_member.guild_permissions, permission):
                    missing_permissions.append(permission)
            
            if missing_permissions:
                embed.add_field(
                    name="❌ Missing Bot Permissions", 
                    value=f"The bot needs these permissions: {', '.join(missing_permissions)}", 
                    inline=False
                )
            else:
                embed.add_field(
                    name="✅ Bot Permissions", 
                    value="Bot has all required permissions!", 
                    inline=False
                )
            
            # Setup instructions
            if unverified_role and verified_role and verify_channel and not missing_permissions:
                embed.add_field(
                    name="🎉 Setup Complete!", 
                    value="Your verification system is ready! New members will automatically get the Unverified role and be directed to the verification channel.", 
                    inline=False
                )
            else:
                embed.add_field(
                    name="📋 Setup Instructions", 
                    value=(
                        "1. Create 'Unverified' and 'Verified' roles\n"
                        "2. Create a channel named 'verify'\n"
                        "3. Ensure the bot has 'Manage Roles' permission\n"
                        "4. Set up channel permissions to restrict access\n"
                        "5. Run this command again to verify setup"
                    ), 
                    inline=False
                )
            
            await interaction.followup.send(embed=embed, ephemeral=True)
            
        except Exception as e:
            logger.error(f"Error in /ai setup_verification command: {e}", exc_info=True)
            await interaction.followup.send("❌ An error occurred while checking the verification setup.", ephemeral=True)

    from collections import Counter
    from datetime import datetime, timedelta

    @admin_group.command(name="server_report", description="[Admin] Generates an AI-powered report of server activity.")
    @app_commands.checks.has_permissions(manage_guild=True)
    async def server_report(interaction: discord.Interaction):
        """Generates an AI-powered analysis of recent server activity."""
        await interaction.response.defer(thinking=True, ephemeral=True) # Ephemeral so only the admin sees it
        try:
            message_content = []
            member_activity = Counter()
            
            # Iterate through text channels the bot can see
            for channel in interaction.guild.text_channels:
                if channel.permissions_for(interaction.guild.me).read_message_history:
                    async for message in channel.history(limit=500, after=datetime.now() - timedelta(days=7)):
                        if not message.author.bot:
                            message_content.append(message.content)
                            member_activity[message.author.display_name] += 1
            
            if not message_content:
                return await interaction.followup.send("Not enough recent activity to generate a report.", ephemeral=True)

            chat_log = "\n".join(message_content)
            top_5_members = "\n".join([f"- {name}: {count} messages" for name, count in member_activity.most_common(5)])

            from gemini_config import get_model
            model = get_model('flash158bn')  # Fast 8B model for server reports
            prompt = (
                "You are a server analyst. Based on the following chat logs and activity data from the last 7 days, "
                "provide a server health report. Your report should include:\n"
                "1. The top 3-5 most discussed topics or themes.\n"
                "2. An overall sentiment analysis of the server (e.g., positive, neutral, argumentative).\n\n"
                f"--- TOP 5 ACTIVE MEMBERS ---\n{top_5_members}\n\n"
                f"--- RECENT CHAT LOGS (sample) ---\n{chat_log[:25000]}"
            )

            response = await model.generate_content_async(prompt)

            embed = discord.Embed(
                title="📊 Weekly Server Activity Report",
                description=response.text,
                color=discord.Color.green()
            )
            embed.add_field(name="Top 5 Active Members", value=top_5_members, inline=False)
            await interaction.followup.send(embed=embed, ephemeral=True)

        except Exception as e:
            logger.error(f"Error in /ai server_report command: {e}", exc_info=True)
            await interaction.followup.send("❌ An error occurred while generating the server report.", ephemeral=True)

    # This example requires a web search function. We can simulate it
    # for the purpose of this command structure.
    async def perform_web_search(query: str) -> str:
        # In a real implementation, this would use aiohttp to call a search API (e.g., Google, Tavily)
        # For this example, we'll just return some placeholder text.
        logger.info(f"Simulating web search for: {query}")
        return f"Placeholder search results for '{query}'. Research indicates that this is a complex topic with many viewpoints."

    @ai_group.command(name="execute_task", description="Give the AI a complex goal to achieve using its tools.")
    @app_commands.describe(goal="The high-level goal for the AI to accomplish.")
    async def execute_task(interaction: discord.Interaction, goal: str):
        """Executes a multi-step task using an AI agentic loop."""
        await interaction.response.defer(thinking=True)
        try:
            from gemini_config import get_model
            model = get_model('pro15creative')  # High creativity for complex analysis
            
            # --- The Agentic Prompt ---
            prompt = (
                "You are an autonomous agent. Your goal is to accomplish the user's request by creating a step-by-step plan "
                "and then executing it. You have access to one tool: `perform_web_search(query)`.\n\n"
                f"**User's Goal:** '{goal}'\n\n"
                "First, create your plan as a numbered list. Then, execute the plan. "
                "Finally, provide the final, synthesized answer to the user based on your research."
            )

            # In a true agent, this would be a loop of thought->action->observation.
            # Here, we simulate it in one powerful prompt.
            response = await model.generate_content_async(prompt)

            embed = discord.Embed(
                title="✅ Task Execution Complete",
                description=response.text,
                color=discord.Color.green()
            )
            embed.add_field(name="Original Goal", value=goal, inline=False)
            await interaction.followup.send(embed=embed)

        except Exception as e:
            logger.error(f"Error in /ai execute_task command: {e}", exc_info=True)
            await interaction.followup.send("❌ The AI failed to execute the task.")

    # FAQ and welcome functionality moved to separate handlers to avoid conflicts

    # Context menu command for creating memes from uploaded images
    @bot.tree.context_menu(name="Create Meme from Image")
    async def create_meme_context_menu(interaction: discord.Interaction, message: discord.Message):
        """Create a meme from an uploaded image using context menu."""
        
        # Check if the message has an image attachment
        if not message.attachments:
            await interaction.response.send_message("❌ **No image found in this message.**\n\nPlease right-click on a message that contains an image.", ephemeral=True)
            return
        
        # Find the first image attachment
        image_attachment = None
        for attachment in message.attachments:
            if attachment.content_type and attachment.content_type.startswith('image/'):
                image_attachment = attachment
                break
        
        if not image_attachment:
            await interaction.response.send_message("❌ **No valid image found in this message.**\n\nPlease right-click on a message that contains an image file.", ephemeral=True)
            return
        
        # Create a modal for text input
        class MemeTextModal(discord.ui.Modal, title="Create Meme"):
            top_text = discord.ui.TextInput(
                label="Top Text",
                placeholder="Enter text for the top of the meme...",
                max_length=100,
                required=False
            )
            bottom_text = discord.ui.TextInput(
                label="Bottom Text", 
                placeholder="Enter text for the bottom of the meme...",
                max_length=100,
                required=False
            )
            
            async def on_submit(self, modal_interaction: discord.Interaction):
                await modal_interaction.response.defer(thinking=True)
                
                try:
                    # Get image from attachment
                    pil_image = get_image_from_attachment(image_attachment)
                    if not pil_image:
                        await modal_interaction.followup.send("❌ **Failed to process the image.**", ephemeral=True)
                        return
                    
                    # Add text overlay to create the meme
                    meme_image = add_text_to_image(pil_image, self.top_text.value or "", self.bottom_text.value or "")
                    
                    # Convert PIL image to Discord file
                    with io.BytesIO() as image_binary:
                        meme_image.save(image_binary, 'PNG')
                        image_binary.seek(0)
                        image_file = discord.File(fp=image_binary, filename='gemini_generated_meme.png')
                    
                    # Create embed with the meme
                    embed = discord.Embed(
                        title="🎭 Generated Meme",
                        description=f"**Top:** {self.top_text.value or 'None'}\n**Bottom:** {self.bottom_text.value or 'None'}",
                        color=discord.Color.orange()
                    )
                    embed.set_image(url="attachment://gemini_generated_meme.png")
                    embed.add_field(name="Image Source", value=f"Image from message by {message.author.display_name}", inline=False)
                    embed.set_footer(text="Generated with JiNsX AI Bot")
                    
                    await modal_interaction.followup.send(embed=embed, file=image_file)
                    
                except Exception as e:
                    logger.error(f"Error in meme context menu: {e}", exc_info=True)
                    await modal_interaction.followup.send("❌ An error occurred while creating your meme.", ephemeral=True)
        
        # Show the modal
        modal = MemeTextModal()
        await interaction.response.send_modal(modal)
    # These event handlers are commented out to prevent conflicts with main event handler
    # FAQ functionality can be integrated into the main eventhandler.py if needed

    # Add the command group to the bot
    bot.tree.add_command(ai_group)
    logger.info("✅ AI tools commands loaded successfully")
    
    # Create and start the daily summary task
    daily_summary_task = create_daily_summary_task(bot)
    daily_summary_task.start()
    logger.info("✅ Daily summary task started")