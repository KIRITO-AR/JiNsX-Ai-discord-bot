"""
Gemini AI Configuration Module
Optimized configuration for Google Generative AI models with caching and error handling.
"""

import os
import logging
from typing import Dict, List, Optional, Any
from functools import lru_cache
import google.generativeai as genai
from dotenv import load_dotenv

# Configure logging
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

# Load environment variables
load_dotenv()
GOOGLE_API_KEY = os.getenv('GEMINI_API')

# Only configure if not already configured and API key is available
try:
    # Check if genai is already configured by trying to access the API key
    if not hasattr(genai, '_api_key') or not genai._api_key:
        if GOOGLE_API_KEY:
            genai.configure(api_key=GOOGLE_API_KEY)
            logger.info("Gemini API configured from environment variable")
        else:
            # Don't show warning if this module is imported after main.py has already configured it
            # The main.py will handle the configuration from config.json
            pass
    else:
        logger.debug("Gemini API already configured")
except Exception as e:
    # Silently ignore configuration errors since main.py will handle it
    pass

# Generation configuration presets
GENERATION_CONFIGS = {
    'slightly_creative_pro': {
        'temperature': 1.0,
        'top_p': 0.8,
        'top_k': 50,
        'max_output_tokens': 2048
    },
    'very_creative_pro': {
        'temperature': 1.5,
        'top_p': 1.0,
        'top_k': 100,
        'max_output_tokens': 2048
    },
    'slightly_creative_flash': {
        'temperature': 1.0,
        'top_p': 0.8,
        'top_k': 40,
        'max_output_tokens': 2048
    },
    'very_creative_flash': {
        'temperature': 2.0,
        'top_p': 1.0,
        'top_k': 40,
        'max_output_tokens': 2048
    }
}

# Safety settings
SAFETY_SETTINGS = [
    {
        "category": "HARM_CATEGORY_DANGEROUS",
        "threshold": "BLOCK_NONE"
    },
    {
        "category": "HARM_CATEGORY_HARASSMENT",
        "threshold": "BLOCK_NONE"
    },
    {
        "category": "HARM_CATEGORY_SEXUAL",
        "threshold": "BLOCK_NONE"
    }
]

# Model definitions with metadata
MODEL_DEFINITIONS = {
    # Pro Models
    'pro10creative': {
        'model_name': 'gemini-pro',
        'config': 'slightly_creative_pro',
        'category': 'pro',
        'description': 'Gemini Pro with moderate creativity'
    },
    'pro15creative': {
        'model_name': 'gemini-1.5-pro-latest',
        'config': 'very_creative_pro',
        'category': 'pro',
        'description': 'Gemini 1.5 Pro with high creativity'
    },
    'pro15normal': {
        'model_name': 'gemini-1.5-pro-latest',
        'config': 'slightly_creative_pro',
        'category': 'pro',
        'description': 'Gemini 1.5 Pro with balanced settings'
    },
    
    # Flash Models
    'flash15normal': {
        'model_name': 'gemini-1.5-flash-latest',
        'config': 'slightly_creative_flash',
        'category': 'flash',
        'description': 'Fast Gemini 1.5 Flash with balanced settings'
    },
    'flash15creative': {
        'model_name': 'gemini-1.5-flash-latest',
        'config': 'very_creative_flash',
        'category': 'flash',
        'description': 'Fast Gemini 1.5 Flash with high creativity'
    },
    'flash158bn': {
        'model_name': 'gemini-1.5-flash-8b',
        'config': 'slightly_creative_flash',
        'category': 'flash',
        'description': 'Lightweight 8B Flash model'
    },
    'flash158bc': {
        'model_name': 'gemini-1.5-flash-8b',
        'config': 'very_creative_flash',
        'category': 'flash',
        'description': 'Lightweight 8B Flash model with high creativity'
    },
    'flash2': {
        'model_name': 'gemini-2.0-flash-exp',
        'config': 'slightly_creative_flash',
        'category': 'flash',
        'description': 'Experimental Gemini 2.0 Flash'
    },
    
    # Vision Models
    'gemini_pro_vision': {
        'model_name': 'models/gemini-pro-vision',
        'config': 'slightly_creative_pro',
        'category': 'vision',
        'description': 'Vision-capable Gemini Pro model'
    },
    'gemini_10_pro_vision_latest': {
        'model_name': 'models/gemini-1.0-pro-vision-latest',
        'config': 'slightly_creative_pro',
        'category': 'vision',
        'description': 'Latest Gemini 1.0 Pro Vision model'
    },
    
    # Legacy Models
    'chat_bison': {
        'model_name': 'models/chat-bison-001',
        'config': 'slightly_creative_pro',
        'category': 'legacy',
        'description': 'Legacy Chat Bison model'
    },
    'text_bison': {
        'model_name': 'models/text-bison-001',
        'config': 'slightly_creative_pro',
        'category': 'legacy',
        'description': 'Legacy Text Bison model'
    },
    
    # Embedding Models
    'embedding_gecko': {
        'model_name': 'models/embedding-gecko-001',
        'config': 'slightly_creative_pro',
        'category': 'embedding',
        'description': 'Text embedding model'
    },
    'embedding_001': {
        'model_name': 'models/embedding-001',
        'config': 'slightly_creative_pro',
        'category': 'embedding',
        'description': 'General embedding model'
    },
    'text_embedding_004': {
        'model_name': 'models/text-embedding-004',
        'config': 'slightly_creative_pro',
        'category': 'embedding',
        'description': 'Advanced text embedding model'
    }
}

# Model cache
_model_cache: Dict[str, genai.GenerativeModel] = {}

def _create_model(model_name: str, generation_config: Dict[str, Any]) -> genai.GenerativeModel:
    """Create a model instance."""
    try:
        return genai.GenerativeModel(
            model_name=model_name,
            generation_config=generation_config,
            safety_settings=SAFETY_SETTINGS
        )
    except Exception as e:
        logger.error(f"Failed to create model {model_name}: {e}")
        raise

def get_model(model_name: str = 'pro15normal') -> genai.GenerativeModel:
    """
    Get a model instance by name with caching.
    
    Args:
        model_name: Name of the model to retrieve
        
    Returns:
        GenerativeModel instance
        
    Raises:
        ValueError: If model name is invalid
        Exception: If model creation fails
    """
    if model_name not in MODEL_DEFINITIONS:
        available = list(MODEL_DEFINITIONS.keys())
        raise ValueError(f"Invalid model name '{model_name}'. Available models: {available}")
    
    # Check cache first
    if model_name in _model_cache:
        return _model_cache[model_name]
    
    # Create new model
    definition = MODEL_DEFINITIONS[model_name]
    config_name = definition['config']
    generation_config = GENERATION_CONFIGS[config_name]
    
    try:
        model = _create_model(definition['model_name'], generation_config)
        _model_cache[model_name] = model
        logger.debug(f"Created and cached model: {model_name}")
        return model
    except Exception as e:
        logger.error(f"Failed to get model {model_name}: {e}")
        # Fallback to default model
        if model_name != 'pro15normal':
            logger.info(f"Falling back to pro15normal model")
            return get_model('pro15normal')
        raise

def get_available_models() -> List[str]:
    """Get list of available model names."""
    return list(MODEL_DEFINITIONS.keys())

def get_models_by_category(category: str) -> List[str]:
    """
    Get models filtered by category.
    
    Args:
        category: Category to filter by ('pro', 'flash', 'vision', 'legacy', 'embedding')
        
    Returns:
        List of model names in the specified category
    """
    return [name for name, defn in MODEL_DEFINITIONS.items() if defn['category'] == category]

def get_model_info(model_name: str) -> Optional[Dict[str, Any]]:
    """
    Get detailed information about a model.
    
    Args:
        model_name: Name of the model
        
    Returns:
        Dictionary with model information or None if not found
    """
    if model_name not in MODEL_DEFINITIONS:
        return None
    
    definition = MODEL_DEFINITIONS[model_name]
    config_name = definition['config']
    
    return {
        'name': model_name,
        'model_name': definition['model_name'],
        'category': definition['category'],
        'description': definition['description'],
        'generation_config': GENERATION_CONFIGS[config_name],
        'safety_settings': SAFETY_SETTINGS
    }

def clear_model_cache() -> None:
    """Clear the model cache."""
    global _model_cache
    _model_cache.clear()
    logger.info("Model cache cleared")

def get_recommended_models() -> Dict[str, List[str]]:
    """
    Get recommended models by use case.
    
    Returns:
        Dictionary mapping use cases to recommended model names
    """
    return {
        'general': ['pro15normal', 'flash15normal'],
        'creative': ['pro15creative', 'flash15creative'],
        'fast': ['flash15normal', 'flash158bn'],
        'vision': ['gemini_pro_vision', 'gemini_10_pro_vision_latest'],
        'embedding': ['embedding_001', 'text_embedding_004']
    }

# Convenience functions for common models
def get_pro_model(creative: bool = False) -> genai.GenerativeModel:
    """Get a Pro model (high quality)."""
    return get_model('pro15creative' if creative else 'pro15normal')

def get_flash_model(creative: bool = False) -> genai.GenerativeModel:
    """Get a Flash model (fast processing)."""
    return get_model('flash15creative' if creative else 'flash15normal')

def get_vision_model() -> genai.GenerativeModel:
    """Get a vision-capable model."""
    return get_model('gemini_pro_vision')

# Initialize default models for quick access
DEFAULT_MODEL = None
FAST_MODEL = None
CREATIVE_MODEL = None
VISION_MODEL = None

def _initialize_default_models():
    """Initialize default models lazily."""
    global DEFAULT_MODEL, FAST_MODEL, CREATIVE_MODEL, VISION_MODEL
    
    if DEFAULT_MODEL is None:
        try:
            DEFAULT_MODEL = get_model('pro15normal')
            FAST_MODEL = get_model('flash15normal')
            CREATIVE_MODEL = get_model('pro15creative')
            VISION_MODEL = get_model('gemini_pro_vision')
            logger.info("Default models initialized successfully")
        except Exception as e:
            logger.error(f"Failed to initialize default models: {e}")

# Initialize models when module is imported
_initialize_default_models()
