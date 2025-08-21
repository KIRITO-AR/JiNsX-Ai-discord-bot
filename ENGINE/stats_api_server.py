# stats_api_server.py - Python API server for bot statistics
import asyncio
import json
import logging
import time
from datetime import datetime
from typing import Dict, Any, Set
import os

from aiohttp import web, WSMsgType, web_ws
import aiofiles
from dataclasses import dataclass, asdict

logger = logging.getLogger(__name__)

@dataclass
class BotStatsData:
    """Bot statistics data structure"""
    active_users: int = 0
    total_servers: int = 0
    uptime: float = 99.9
    commands_used: int = 0
    messages_processed: int = 0
    ai_requests: int = 0
    music_requests: int = 0
    last_updated: int = 0

    def to_dict(self) -> Dict[str, Any]:
        return asdict(self)

class BotStatsAPI:
    """Bot statistics API server"""
    
    def __init__(self, api_key: str = None, port: int = 3001):
        self.api_key = api_key or os.getenv('BOT_STATS_API_KEY', 'your-secret-api-key-here')
        self.port = port
        self.stats = BotStatsData()
        self.websocket_connections: Set[web_ws.WebSocketResponse] = set()
        self.app = web.Application()
        self.setup_routes()
        self.setup_cors()

    def setup_cors(self):
        """Setup CORS middleware"""
        async def cors_middleware(request, handler):
            # Handle preflight requests
            if request.method == 'OPTIONS':
                response = web.Response()
            else:
                response = await handler(request)
            
            # Set CORS headers
            response.headers['Access-Control-Allow-Origin'] = '*'
            response.headers['Access-Control-Allow-Methods'] = 'GET, POST, OPTIONS'
            response.headers['Access-Control-Allow-Headers'] = 'Content-Type, Authorization'
            response.headers['Access-Control-Allow-Credentials'] = 'true'
            
            return response

        self.app.middlewares.append(cors_middleware)

    def setup_routes(self):
        """Setup API routes"""
        self.app.router.add_get('/api/stats', self.get_stats)
        self.app.router.add_post('/api/stats', self.update_stats)
        self.app.router.add_post('/api/stats/increment', self.increment_stats)
        self.app.router.add_get('/ws', self.websocket_handler)
        self.app.router.add_get('/health', self.health_check)
        self.app.router.add_get('/', self.health_check)

    def authenticate_request(self, request) -> bool:
        """Authenticate API request"""
        auth_header = request.headers.get('Authorization', '')
        return auth_header == f'Bearer {self.api_key}'

    async def health_check(self, request):
        """Health check endpoint"""
        return web.json_response({'status': 'healthy', 'timestamp': time.time()})

    async def get_stats(self, request):
        """Get current bot statistics"""
        try:
            stats_dict = self.stats.to_dict()
            stats_dict['timestamp'] = time.time()
            return web.json_response(stats_dict)
        except Exception as e:
            logger.error(f"Error getting stats: {e}")
            return web.json_response({'error': 'Internal server error'}, status=500)

    async def update_stats(self, request):
        """Update bot statistics"""
        try:
            # Check authentication for POST requests
            if not self.authenticate_request(request):
                return web.json_response({'error': 'Unauthorized'}, status=401)

            data = await request.json()
            
            # Update stats
            if 'active_users' in data:
                self.stats.active_users = data['active_users']
            if 'total_servers' in data:
                self.stats.total_servers = data['total_servers']
            if 'uptime' in data:
                self.stats.uptime = data['uptime']
            if 'commands_used' in data:
                self.stats.commands_used = data['commands_used']
            if 'messages_processed' in data:
                self.stats.messages_processed = data['messages_processed']
            if 'ai_requests' in data:
                self.stats.ai_requests = data['ai_requests']
            if 'music_requests' in data:
                self.stats.music_requests = data['music_requests']
            
            self.stats.last_updated = int(time.time())
            
            # Broadcast to WebSocket clients
            await self.broadcast_stats()
            
            return web.json_response({
                'success': True,
                'stats': self.stats.to_dict()
            })
            
        except Exception as e:
            logger.error(f"Error updating stats: {e}")
            return web.json_response({'error': 'Internal server error'}, status=500)

    async def increment_stats(self, request):
        """Increment specific stat counters"""
        try:
            # Check authentication
            if not self.authenticate_request(request):
                return web.json_response({'error': 'Unauthorized'}, status=401)

            data = await request.json()
            stat_type = data.get('type')
            amount = data.get('amount', 1)
            
            if stat_type == 'users':
                self.stats.active_users += amount
            elif stat_type == 'servers':
                self.stats.total_servers += amount
            elif stat_type == 'commands':
                self.stats.commands_used += amount
            elif stat_type == 'messages':
                self.stats.messages_processed += amount
            elif stat_type == 'ai_requests':
                self.stats.ai_requests += amount
            elif stat_type == 'music_requests':
                self.stats.music_requests += amount
            else:
                return web.json_response({'error': 'Invalid type'}, status=400)
            
            self.stats.last_updated = int(time.time())
            
            # Broadcast to WebSocket clients
            await self.broadcast_stats()
            
            return web.json_response({
                'success': True,
                'stats': self.stats.to_dict()
            })
            
        except Exception as e:
            logger.error(f"Error incrementing stats: {e}")
            return web.json_response({'error': 'Internal server error'}, status=500)

    async def websocket_handler(self, request):
        """WebSocket handler for real-time updates"""
        ws = web.WebSocketResponse()
        await ws.prepare(request)
        
        # Add to connections
        self.websocket_connections.add(ws)
        logger.info("New WebSocket client connected")
        
        # Send initial stats
        await ws.send_str(json.dumps({
            'type': 'stats-update',
            'stats': self.stats.to_dict()
        }))
        
        try:
            async for msg in ws:
                if msg.type == WSMsgType.TEXT:
                    try:
                        data = json.loads(msg.data)
                        # Handle client messages if needed
                        if data.get('type') == 'ping':
                            await ws.send_str(json.dumps({'type': 'pong'}))
                    except json.JSONDecodeError:
                        pass
                elif msg.type == WSMsgType.ERROR:
                    logger.error(f'WebSocket error: {ws.exception()}')
                    break
        except Exception as e:
            logger.error(f"WebSocket error: {e}")
        finally:
            # Remove from connections
            self.websocket_connections.discard(ws)
            logger.info("WebSocket client disconnected")
        
        return ws

    async def broadcast_stats(self):
        """Broadcast stats to all WebSocket clients"""
        if not self.websocket_connections:
            return
            
        message = json.dumps({
            'type': 'stats-update',
            'stats': self.stats.to_dict()
        })
        
        # Send to all connected clients
        dead_connections = set()
        for ws in self.websocket_connections:
            try:
                await ws.send_str(message)
            except Exception as e:
                logger.warning(f"Failed to send to WebSocket client: {e}")
                dead_connections.add(ws)
        
        # Remove dead connections
        self.websocket_connections -= dead_connections

    async def save_stats_to_file(self, filename: str = 'bot_stats.json'):
        """Save current stats to file"""
        try:
            stats_data = {
                'stats': self.stats.to_dict(),
                'saved_at': datetime.now().isoformat()
            }
            
            async with aiofiles.open(filename, 'w') as f:
                await f.write(json.dumps(stats_data, indent=2))
                
            logger.info(f"Stats saved to {filename}")
        except Exception as e:
            logger.error(f"Error saving stats to file: {e}")

    async def load_stats_from_file(self, filename: str = 'bot_stats.json'):
        """Load stats from file"""
        try:
            if os.path.exists(filename):
                async with aiofiles.open(filename, 'r') as f:
                    data = json.loads(await f.read())
                    
                stats_data = data.get('stats', {})
                self.stats = BotStatsData(**stats_data)
                logger.info(f"Stats loaded from {filename}")
            else:
                logger.info("No existing stats file found, starting with default values")
        except Exception as e:
            logger.error(f"Error loading stats from file: {e}")

    async def start_auto_save(self, interval: int = 300):
        """Start automatic stats saving"""
        async def auto_save():
            while True:
                await asyncio.sleep(interval)
                await self.save_stats_to_file()
        
        asyncio.create_task(auto_save())
        logger.info(f"Started auto-save with {interval}s interval")

    async def run(self):
        """Run the API server"""
        # Load existing stats
        await self.load_stats_from_file()
        
        # Start auto-save
        await self.start_auto_save()
        
        # Start the web server
        runner = web.AppRunner(self.app)
        await runner.setup()
        
        site = web.TCPSite(runner, '0.0.0.0', self.port)
        await site.start()
        
        logger.info(f"Bot Statistics API server started on port {self.port}")
        logger.info(f"WebSocket endpoint: ws://localhost:{self.port}/ws")
        logger.info(f"Stats endpoint: http://localhost:{self.port}/api/stats")
        
        # Keep running
        try:
            while True:
                await asyncio.sleep(1)
        except KeyboardInterrupt:
            logger.info("Shutting down API server...")
            await self.save_stats_to_file()
            await runner.cleanup()

def main():
    """Main function to run the API server"""
    logging.basicConfig(
        level=logging.INFO,
        format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
    )
    
    # Configuration
    api_key = os.getenv('BOT_STATS_API_KEY', 'your-secret-api-key-here')
    port = int(os.getenv('BOT_STATS_API_PORT', '3001'))
    
    # Create and run the API server
    api_server = BotStatsAPI(api_key=api_key, port=port)
    
    try:
        asyncio.run(api_server.run())
    except KeyboardInterrupt:
        print("\nAPI server stopped by user")

if __name__ == "__main__":
    main()

# Export for integration with Discord bot
async def create_embedded_api_server(bot, api_key: str = None, port: int = 3001):
    """Create an embedded API server that runs alongside the Discord bot"""
    api_server = BotStatsAPI(api_key=api_key, port=port)
    
    # Load existing stats
    await api_server.load_stats_from_file()
    
    # Start auto-save
    await api_server.start_auto_save()
    
    # Start the web server
    runner = web.AppRunner(api_server.app)
    await runner.setup()
    
    site = web.TCPSite(runner, '0.0.0.0', port)
    await api_server.start()
    
    logger.info(f"Embedded API server started on port {port}")
    
    return api_server
