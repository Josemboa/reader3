# Reader3 Setup Guide

## New Features Added
1. **Automated Book Upload** - Drag and drop EPUB files directly in the browser
2. **Text-to-Speech** - Listen to your books with browser-based TTS
3. **AI Chat Integration** - Chat with Gemini 2.0 Flash about chapters

## Setup Instructions

### 1. Install Dependencies
All dependencies are already installed in your virtual environment:
- google-generativeai
- python-multipart
- python-dotenv
- And all existing dependencies

### 2. Get Your Gemini API Key
1. Visit https://makersuite.google.com/app/apikey
2. Sign in with your Google account
3. Click "Create API Key"
4. Copy the API key

### 3. Configure Environment Variables
Create a `.env` file in the project root directory:

```bash
cp .env.example .env
```

Then edit `.env` and add your API key:

```
GEMINI_API_KEY=your_actual_api_key_here
GEMINI_MODEL=gemini-2.0-flash-exp
```

### 4. Start the Server
Activate your virtual environment and run:

```powershell
venv\Scripts\python.exe server.py
```

The server will start at http://127.0.0.1:8123

## Usage Guide

### Uploading Books
1. Go to http://localhost:8123
2. Drag and drop an EPUB file onto the upload area (or click to browse)
3. Wait for processing (this may take a minute for large books)
4. The book will automatically appear in your library

### Reading with TTS
1. Open any book
2. Use the controls at the top:
   - **Play**: Start reading the current chapter
   - **Pause/Resume**: Pause or resume playback
   - **Stop**: Stop playback
   - **Voice**: Select from available system voices
   - **Speed**: Adjust reading speed (0.5x to 2x)

### Chatting with AI
1. While reading, use the chat panel on the right
2. Quick actions:
   - **Explain**: Get a detailed explanation of the chapter
   - **Summarize**: Get a concise summary
   - **Simplify**: Get the chapter explained in simpler terms
3. Or type your own questions about the chapter
4. Chat history is saved per chapter and persists across sessions

## Features

### Multi-language Support
- The AI automatically detects your language and responds accordingly
- You can ask questions in any language

### Context Memory
- The AI remembers previous conversations within each chapter
- This allows for follow-up questions and deeper discussions

### Persistent History
- All chat conversations are saved locally
- Return to any chapter and continue your previous conversations

## Troubleshooting

### "Gemini API key not configured" error
- Make sure you created a `.env` file (not just `.env.example`)
- Verify your API key is correct
- Restart the server after adding the key

### Upload fails
- Check file is a valid EPUB (not PDF or other format)
- Ensure file is under 50MB
- Check console output for error messages

### TTS not working
- TTS uses your browser's built-in voices
- Chrome/Edge generally have the best voice quality
- Make sure your browser supports Web Speech API

### Chat not responding
- Check your Gemini API key is valid
- Verify you have internet connection (Gemini API requires internet)
- Check console for error messages

## API Costs

Gemini 2.0 Flash Experimental is currently FREE (as of Nov 2024):
- Input: Free
- Output: Free
- Rate limits apply

Once it moves out of experimental, pricing will be approximately:
- Input: $0.075 per million tokens (~750,000 words)
- Output: $0.30 per million tokens

Typical chapter processing costs:
- Explain/Summarize: ~$0.001-0.003 per chapter
- Regular chat: ~$0.0001-0.0005 per message

## Notes

- The first time you use a feature, it may take a moment to initialize
- TTS quality depends on your operating system and browser
- Chat history is stored in the book's `_data` folder
- Existing books need to be re-processed to get chat support (or just upload them again)
