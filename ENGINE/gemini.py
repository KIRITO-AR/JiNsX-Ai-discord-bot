import discord
from discord import app_commands
import google.generativeai as genai
import asyncio

def setup_gemini_commands(bot):
    try:
        api_key = bot.config['gemini_api_key']
        genai.configure(api_key=api_key)
        from gemini_config import get_model
        model = get_model('flash158bn')  # Fast 8B model for general chat
    except Exception as e:
        print(f"Error configuring Gemini: {e}")
        model = None

    @bot.tree.command(name="ask", description="Ask a question to the Gemini AI.")
    @app_commands.describe(prompt="The question or prompt for the AI.")
    async def ask(interaction: discord.Interaction, prompt: str):
        if not model:
            await interaction.response.send_message("Gemini AI is not configured.", ephemeral=True)
            return
        
        await interaction.response.defer(thinking=True)
        
        # Track AI request usage
        if hasattr(bot, 'stats_manager') and bot.stats_manager:
            await bot.stats_manager.increment_counter('ai_requests')
        
        try:
            # --- FIX ---
            # Do not pass model_name or safety_settings here.
            # They are already configured on the 'model' object itself.
            response = await model.generate_content_async(prompt)

            embed = discord.Embed(title="Gemini's Response", description=response.text, color=discord.Color.purple())
            embed.set_footer(text=f"Prompt by {interaction.user.display_name}")
            await interaction.followup.send(embed=embed)
        except Exception as e:
            await interaction.followup.send(f"An error occurred: {e}")
        else:
            print(f"Gemini response sent to {interaction.user.display_name}: {response.text}")