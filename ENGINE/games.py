import discord
from discord import app_commands
import json
import asyncio
import aiohttp
import random
import re
from typing import Optional, Dict, List, Tuple
import logging
from datetime import datetime, timedelta

logger = logging.getLogger(__name__)

class TriviaGame:
    def __init__(self, channel_id: int, category: str, difficulty: str):
        self.channel_id = channel_id
        self.category = category
        self.difficulty = difficulty
        self.questions = []
        self.current_question = 0
        self.scores = {}
        self.active = False
        self.start_time = None
        self.question_timer = None

class GamesManager:
    def __init__(self, bot):
        self.bot = bot
        self.active_games = {}
        self.trivia_categories = {
            "general": "General Knowledge",
            "science": "Science & Nature", 
            "history": "History",
            "geography": "Geography",
            "sports": "Sports",
            "entertainment": "Entertainment",
            "animals": "Animals",
            "vehicles": "Vehicles",
            "mythology": "Mythology",
            "politics": "Politics"
        }
        self.difficulty_levels = ["easy", "medium", "hard"]
        self.load_games_data()
    
    def load_games_data(self):
        """Load games data from JSON file"""
        try:
            with open('games_data.json', 'r') as f:
                self.games_data = json.load(f)
        except FileNotFoundError:
            self.games_data = {
                'trivia_scores': {},
                'urban_dict_cache': {},
                'search_history': {}
            }
            self.save_games_data()
    
    def save_games_data(self):
        """Save games data to JSON file"""
        try:
            with open('games_data.json', 'w') as f:
                json.dump(self.games_data, f, indent=2, default=str)
        except Exception as e:
            logger.error(f"Error saving games data: {e}")
    
    async def fetch_trivia_questions(self, category: str, difficulty: str, count: int = 10) -> List[Dict]:
        """Fetch trivia questions from Open Trivia Database"""
        try:
            category_id = self.get_category_id(category)
            url = f"https://opentdb.com/api.php"
            params = {
                'amount': count,
                'category': category_id,
                'difficulty': difficulty,
                'type': 'multiple'
            }
            
            async with aiohttp.ClientSession() as session:
                async with session.get(url, params=params) as response:
                    if response.status == 200:
                        data = await response.json()
                        if data['response_code'] == 0:
                            return data['results']
            
            return []
        except Exception as e:
            logger.error(f"Error fetching trivia questions: {e}")
            return []
    
    def get_category_id(self, category: str) -> int:
        """Get category ID for Open Trivia Database"""
        category_ids = {
            "general": 9,
            "science": 17,
            "history": 23,
            "geography": 22,
            "sports": 21,
            "entertainment": 10,
            "animals": 27,
            "vehicles": 28,
            "mythology": 20,
            "politics": 24
        }
        return category_ids.get(category, 9)  # Default to general knowledge
    
    async def urban_dictionary_lookup(self, term: str) -> Optional[Dict]:
        """Look up a term on Urban Dictionary"""
        try:
            logger.info(f"Looking up Urban Dictionary term: '{term}'")
            
            # Check cache first
            if term.lower() in self.games_data['urban_dict_cache']:
                cached = self.games_data['urban_dict_cache'][term.lower()]
                if datetime.now() - datetime.fromisoformat(cached['timestamp']) < timedelta(hours=24):
                    logger.info(f"Using cached result for '{term}'")
                    return cached['data']
            
            logger.info(f"Fetching from API for '{term}'...")
            url = "https://api.urbandictionary.com/v0/define"
            params = {'term': term}
            
            async with aiohttp.ClientSession() as session:
                async with session.get(url, params=params) as response:
                    logger.info(f"API Response Status: {response.status}")
                    if response.status == 200:
                        data = await response.json()
                        logger.info(f"API Response received for '{term}'")
                        if data.get('list'):
                            # Cache the result
                            self.games_data['urban_dict_cache'][term.lower()] = {
                                'data': data['list'][0],
                                'timestamp': datetime.now().isoformat()
                            }
                            self.save_games_data()
                            logger.info(f"Cached result for '{term}'")
                            return data['list'][0]
                        else:
                            logger.info(f"No definitions found for '{term}'")
                    else:
                        logger.error(f"API Error for '{term}': {response.status}")
            
            return None
        except Exception as e:
            logger.error(f"Error looking up Urban Dictionary term '{term}': {e}", exc_info=True)
            return None
    
    def extract_term_from_question(self, text: str) -> str:
        """Extract the actual term from a question or phrase"""
        text = text.strip().lower()
        
        # Common question patterns
        question_patterns = [
            r"what is the meaning of (.+)",
            r"what does (.+) mean",
            r"define (.+)",
            r"what is (.+)",
            r"tell me about (.+)",
            r"explain (.+)",
            r"what's (.+)",
            r"what is (.+)\?",
            r"what does (.+)\?",
            r"define (.+)\?",
            r"what is (.+)\?",
            r"tell me about (.+)\?",
            r"explain (.+)\?"
        ]
        
        for pattern in question_patterns:
            match = re.search(pattern, text)
            if match:
                return match.group(1).strip()
        
        # If no pattern matches, return the original text
        return text
    
    async def get_gemini_definition(self, term: str) -> Optional[Dict]:
        """Get definition using Gemini when Urban Dictionary fails"""
        try:
            logger.info(f"Getting Gemini definition for: '{term}'")
            
            # Import Gemini
            import google.generativeai as genai
            from gemini_config import get_model
            
            # Get the model
            model = get_model('flash15normal')  # Fast processing for definitions
            
            # Create a prompt for definition
            prompt = f"""Please provide a definition for the term "{term}" in a style similar to Urban Dictionary. 
            Include:
            1. A clear, concise definition
            2. An example of how it's used in a sentence
            3. Any relevant context or background
            
            Format your response as:
            Definition: [definition here]
            Example: [example here]
            Context: [context here]"""
            
            response = await model.generate_content_async(prompt)
            
            if response and response.text:
                # Parse the response
                lines = response.text.strip().split('\n')
                definition = ""
                example = ""
                context = ""
                
                for line in lines:
                    if line.startswith('Definition:'):
                        definition = line.replace('Definition:', '').strip()
                    elif line.startswith('Example:'):
                        example = line.replace('Example:', '').strip()
                    elif line.startswith('Context:'):
                        context = line.replace('Context:', '').strip()
                
                # If no structured response, use the whole text as definition
                if not definition:
                    definition = response.text.strip()
                
                return {
                    'definition': definition,
                    'example': example,
                    'context': context,
                    'author': 'Gemini AI',
                    'thumbs_up': 0,
                    'thumbs_down': 0,
                    'written_on': datetime.now().strftime('%Y-%m-%d'),
                    'permalink': f"https://www.urbandictionary.com/define.php?term={term}",
                    'source': 'gemini'
                }
            
            return None
        except Exception as e:
            logger.error(f"Error getting Gemini definition for '{term}': {e}", exc_info=True)
            return None
    
    async def search_messages(self, guild_id: int, query: str, limit: int = 10) -> List[Dict]:
        """Search through recent messages in the guild"""
        results = []
        try:
            guild = self.bot.get_guild(guild_id)
            if not guild:
                return results
            
            # Search through text channels
            for channel in guild.text_channels:
                if not channel.permissions_for(guild.me).read_message_history:
                    continue
                
                try:
                    async for message in channel.history(limit=100, search=query):
                        if len(results) >= limit:
                            break
                        
                        results.append({
                            'content': message.content[:200] + "..." if len(message.content) > 200 else message.content,
                            'author': message.author.display_name,
                            'channel': channel.name,
                            'timestamp': message.created_at.isoformat(),
                            'message_id': message.id
                        })
                except Exception as e:
                    logger.error(f"Error searching channel {channel.name}: {e}")
                    continue
            
            return results[:limit]
        except Exception as e:
            logger.error(f"Error searching messages: {e}")
            return results

def setup_games_commands(bot):
    """Setup games commands"""
    
    # Create games manager instance
    games_manager = GamesManager(bot)
    bot.games_manager = games_manager
    
    @bot.tree.command(name="trivia", description="🎮 Start a trivia game")
    @app_commands.describe(
        category="Trivia category",
        difficulty="Game difficulty",
        questions="Number of questions (5-20)"
    )
    @app_commands.choices(category=[
        app_commands.Choice(name="General Knowledge", value="general"),
        app_commands.Choice(name="Science & Nature", value="science"),
        app_commands.Choice(name="History", value="history"),
        app_commands.Choice(name="Geography", value="geography"),
        app_commands.Choice(name="Sports", value="sports"),
        app_commands.Choice(name="Entertainment", value="entertainment"),
        app_commands.Choice(name="Animals", value="animals"),
        app_commands.Choice(name="Vehicles", value="vehicles"),
        app_commands.Choice(name="Mythology", value="mythology"),
        app_commands.Choice(name="Politics", value="politics")
    ])
    @app_commands.choices(difficulty=[
        app_commands.Choice(name="Easy", value="easy"),
        app_commands.Choice(name="Medium", value="medium"),
        app_commands.Choice(name="Hard", value="hard")
    ])
    async def trivia(interaction: discord.Interaction, category: str = "general", difficulty: str = "medium", questions: int = 10):
        """Start a trivia game"""
        if not interaction.guild:
            await interaction.response.send_message("This command can only be used in a server!", ephemeral=True)
            return
        
        if questions < 5 or questions > 20:
            await interaction.response.send_message("Number of questions must be between 5 and 20!", ephemeral=True)
            return
        
        await interaction.response.defer()
        
        try:
            channel_id = interaction.channel.id
            
            # Check if there's already an active game
            if channel_id in games_manager.active_games:
                await interaction.followup.send("❌ There's already an active trivia game in this channel!", ephemeral=True)
                return
            
            # Fetch questions
            trivia_questions = await games_manager.fetch_trivia_questions(category, difficulty, questions)
            if not trivia_questions:
                await interaction.followup.send("❌ Failed to fetch trivia questions. Please try again.", ephemeral=True)
                return
            
            # Create game
            game = TriviaGame(channel_id, category, difficulty)
            game.questions = trivia_questions
            game.active = True
            game.start_time = datetime.now()
            games_manager.active_games[channel_id] = game
            
            # Start the game
            await games_manager.start_trivia_game(interaction.channel, game)
            
        except Exception as e:
            logger.error(f"Error starting trivia game: {e}")
            await interaction.followup.send("❌ Error starting trivia game.", ephemeral=True)
    
    @bot.tree.command(name="urban", description="📚 Look up a term on Urban Dictionary")
    @app_commands.describe(term="Term to look up")
    async def urban(interaction: discord.Interaction, term: str):
        """Look up a term on Urban Dictionary"""
        if not term.strip():
            await interaction.response.send_message("Please provide a term to look up!", ephemeral=True)
            return
        
        try:
            await interaction.response.defer(thinking=True)
        except discord.errors.NotFound:
            return
        
        try:
            logger.info(f"Urban command called by {interaction.user.name} for term: '{term}'")
            
            # Extract the actual term from questions
            extracted_term = games_manager.extract_term_from_question(term)
            if extracted_term != term:
                logger.info(f"Extracted term '{extracted_term}' from question '{term}'")
            
            # First try Urban Dictionary with extracted term
            result = await games_manager.urban_dictionary_lookup(extracted_term)
            
            # If Urban Dictionary fails, try Gemini with original term (for better context)
            if not result:
                logger.info(f"Urban Dictionary failed for '{extracted_term}', trying Gemini...")
                result = await games_manager.get_gemini_definition(term)
            
            if result:
                # Determine source for title and color
                source = result.get('source', 'urban')
                display_term = extracted_term if extracted_term != term else term
                
                if source == 'gemini':
                    title = f"🤖 AI Definition: {display_term}"
                    color = discord.Color.blue()
                    footer_text = f"Generated by Gemini AI • {result.get('author', 'Unknown')}"
                else:
                    title = f"📚 Urban Dictionary: {display_term}"
                    color = discord.Color.green()
                    footer_text = f"Author: {result.get('author', 'Unknown')}"
                
                embed = discord.Embed(
                    title=title,
                    description=result['definition'][:2000] + "..." if len(result['definition']) > 2000 else result['definition'],
                    color=color,
                    url=result['permalink']
                )
                
                if result.get('example'):
                    embed.add_field(
                        name="💡 Example",
                        value=result['example'][:1000] + "..." if len(result['example']) > 1000 else result['example'],
                        inline=False
                    )
                
                if result.get('context'):
                    embed.add_field(
                        name="📖 Context",
                        value=result['context'][:1000] + "..." if len(result['context']) > 1000 else result['context'],
                        inline=False
                    )
                
                # Only show votes for Urban Dictionary results
                if source != 'gemini':
                    embed.add_field(
                        name="👍👎 Votes",
                        value=f"👍 {result.get('thumbs_up', 0)} | 👎 {result.get('thumbs_down', 0)}",
                        inline=True
                    )
                
                embed.add_field(
                    name="📅 Date",
                    value=result.get('written_on', 'Unknown'),
                    inline=True
                )
                
                embed.set_footer(text=footer_text)
                
                await interaction.followup.send(embed=embed)
                logger.info(f"Successfully sent definition result for '{term}' to {interaction.user.name}")
            else:
                await interaction.followup.send(f"❌ No definition found for '{term}' on Urban Dictionary or through AI.")
                logger.info(f"No definition found for '{term}' requested by {interaction.user.name}")
                
        except Exception as e:
            logger.error(f"Error in urban command for term '{term}': {e}", exc_info=True)
            try:
                await interaction.followup.send("❌ Error looking up term. Please try again later.", ephemeral=True)
            except Exception as reply_error:
                logger.error(f"Failed to send error reply: {reply_error}")
    
    @bot.tree.command(name="search", description="🔍 Search through server messages")
    @app_commands.describe(
        query="Search query",
        limit="Maximum number of results (1-20)"
    )
    async def search(interaction: discord.Interaction, query: str, limit: int = 10):
        """Search through server messages"""
        if not interaction.guild:
            await interaction.response.send_message("This command can only be used in a server!", ephemeral=True)
            return
        
        if not query.strip():
            await interaction.response.send_message("Please provide a search query!", ephemeral=True)
            return
        
        if limit < 1 or limit > 20:
            await interaction.response.send_message("Limit must be between 1 and 20!", ephemeral=True)
            return
        
        await interaction.response.defer()
        
        try:
            results = await games_manager.search_messages(interaction.guild.id, query, limit)
            
            if results:
                embed = discord.Embed(
                    title=f"🔍 Search Results for '{query}'",
                    description=f"Found {len(results)} results",
                    color=discord.Color.blue()
                )
                
                for i, result in enumerate(results[:10], 1):  # Limit to 10 for embed
                    embed.add_field(
                        name=f"Result {i}",
                        value=f"**{result['author']}** in #{result['channel']}\n{result['content']}\n*{result['timestamp']}*",
                        inline=False
                    )
                
                await interaction.followup.send(embed=embed)
            else:
                await interaction.followup.send(f"❌ No messages found matching '{query}'.")
                
        except Exception as e:
            logger.error(f"Error searching messages: {e}")
            await interaction.followup.send("❌ Error searching messages.", ephemeral=True)
    
    @bot.tree.command(name="voice_stats", description="📊 Voice channel statistics")
    async def voice_stats(interaction: discord.Interaction):
        """Show voice channel statistics"""
        if not interaction.guild:
            await interaction.response.send_message("This command can only be used in a server!", ephemeral=True)
            return
        
        await interaction.response.defer()
        
        try:
            embed = discord.Embed(
                title="📊 Voice Channel Statistics",
                color=discord.Color.blue()
            )
            
            # Count voice channels
            voice_channels = [c for c in interaction.guild.channels if isinstance(c, discord.VoiceChannel)]
            total_voice_channels = len(voice_channels)
            
            # Count members in voice channels
            members_in_voice = 0
            voice_channel_details = []
            
            for channel in voice_channels:
                member_count = len(channel.members)
                members_in_voice += member_count
                if member_count > 0:
                    voice_channel_details.append(f"#{channel.name}: {member_count} members")
            
            embed.add_field(
                name="🎤 Voice Channels",
                value=f"**Total Channels:** {total_voice_channels}\n**Members in Voice:** {members_in_voice}",
                inline=True
            )
            
            if voice_channel_details:
                embed.add_field(
                    name="📋 Active Channels",
                    value="\n".join(voice_channel_details[:5]),  # Show first 5
                    inline=True
                )
            
            # Server member stats
            total_members = interaction.guild.member_count
            voice_percentage = (members_in_voice / total_members * 100) if total_members > 0 else 0
            
            embed.add_field(
                name="👥 Member Activity",
                value=f"**Total Members:** {total_members:,}\n**Voice Activity:** {voice_percentage:.1f}%",
                inline=True
            )
            
            await interaction.followup.send(embed=embed)
            
        except Exception as e:
            logger.error(f"Error getting voice stats: {e}")
            await interaction.followup.send("❌ Error getting voice statistics.", ephemeral=True)
    

    
    # Add trivia game methods to GamesManager
    async def start_trivia_game(self, channel, game):
        """Start a trivia game"""
        embed = discord.Embed(
            title="🎮 Trivia Game Starting!",
            description=f"**Category:** {self.trivia_categories.get(game.category, game.category).title()}\n"
                       f"**Difficulty:** {game.difficulty.title()}\n"
                       f"**Questions:** {len(game.questions)}\n\n"
                       "React with 🎯 to join the game!\n"
                       "Game will start in 30 seconds.",
            color=discord.Color.green()
        )
        
        message = await channel.send(embed=embed)
        await message.add_reaction("🎯")
        
        # Wait 30 seconds for players to join
        await asyncio.sleep(30)
        
        # Start asking questions
        await self.ask_trivia_question(channel, game, 0)
    
    async def ask_trivia_question(self, channel, game, question_index):
        """Ask a trivia question"""
        if question_index >= len(game.questions) or not game.active:
            await self.end_trivia_game(channel, game)
            return
        
        question_data = game.questions[question_index]
        game.current_question = question_index
        
        # Create question embed
        embed = discord.Embed(
            title=f"❓ Question {question_index + 1}/{len(game.questions)}",
            description=question_data['question'],
            color=discord.Color.blue()
        )
        
        # Add answer choices
        answers = question_data['incorrect_answers'] + [question_data['correct_answer']]
        random.shuffle(answers)
        
        answer_emojis = ["🇦", "🇧", "🇨", "🇩"]
        for i, answer in enumerate(answers):
            embed.add_field(
                name=f"{answer_emojis[i]} {answer}",
                value="",
                inline=True
            )
        
        embed.set_footer(text=f"Category: {question_data['category']} | Difficulty: {question_data['difficulty']}")
        
        message = await channel.send(embed=embed)
        
        # Add reaction options
        for emoji in answer_emojis:
            await message.add_reaction(emoji)
        
        # Set timer for 30 seconds
        game.question_timer = asyncio.create_task(self.question_timer(channel, game, question_index, answers, answer_emojis))
    
    async def question_timer(self, channel, game, question_index, answers, answer_emojis):
        """Timer for trivia questions"""
        await asyncio.sleep(30)
        
        if not game.active:
            return
        
        # Show correct answer
        correct_answer = game.questions[question_index]['correct_answer']
        correct_index = answers.index(correct_answer)
        correct_emoji = answer_emojis[correct_index]
        
        embed = discord.Embed(
            title="⏰ Time's Up!",
            description=f"The correct answer was: **{correct_emoji} {correct_answer}**",
            color=discord.Color.red()
        )
        
        await channel.send(embed=embed)
        
        # Wait 5 seconds before next question
        await asyncio.sleep(5)
        await self.ask_trivia_question(channel, game, question_index + 1)
    
    async def end_trivia_game(self, channel, game):
        """End the trivia game and show results"""
        game.active = False
        
        if not game.scores:
            embed = discord.Embed(
                title="🎮 Trivia Game Ended",
                description="No one participated in the game.",
                color=discord.Color.orange()
            )
        else:
            # Sort scores
            sorted_scores = sorted(game.scores.items(), key=lambda x: x[1], reverse=True)
            
            embed = discord.Embed(
                title="🏆 Trivia Game Results",
                description=f"**Category:** {self.trivia_categories.get(game.category, game.category).title()}\n"
                           f"**Difficulty:** {game.difficulty.title()}\n"
                           f"**Questions:** {len(game.questions)}",
                color=discord.Color.gold()
            )
            
            for i, (user_id, score) in enumerate(sorted_scores[:5], 1):
                user = channel.guild.get_member(user_id)
                username = user.display_name if user else f"User {user_id}"
                
                medal = "🥇" if i == 1 else "🥈" if i == 2 else "🥉" if i == 3 else f"{i}."
                embed.add_field(
                    name=f"{medal} {username}",
                    value=f"Score: {score}/{len(game.questions)}",
                    inline=True
                )
        
        await channel.send(embed=embed)
        
        # Remove game from active games
        if game.channel_id in self.active_games:
            del self.active_games[game.channel_id]
    
    # Add the methods to GamesManager
    GamesManager.start_trivia_game = start_trivia_game
    GamesManager.ask_trivia_question = ask_trivia_question
    GamesManager.question_timer = question_timer
    GamesManager.end_trivia_game = end_trivia_game
