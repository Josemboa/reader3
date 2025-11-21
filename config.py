"""
Configuration management for Reader3 application.
"""
import os
from dotenv import load_dotenv

# Load environment variables from .env file
load_dotenv()

# Gemini API Configuration
GEMINI_API_KEY = os.getenv("GEMINI_API_KEY", "")
GEMINI_MODEL = os.getenv("GEMINI_MODEL", "gemini-2.0-flash-exp")  # Using Gemini 2.0 Flash Experimental (free tier)

# Application Configuration
BOOKS_DIR = "."
MAX_UPLOAD_SIZE_MB = 50
