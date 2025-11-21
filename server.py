import os
import pickle
from functools import lru_cache
from typing import Optional
from datetime import datetime

from fastapi import FastAPI, Request, HTTPException, UploadFile, File
from fastapi.responses import HTMLResponse, FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles
from fastapi.templating import Jinja2Templates
from pydantic import BaseModel
import google.generativeai as genai

from reader3 import Book, BookMetadata, ChapterContent, TOCEntry, ChatMessage, process_epub, save_to_pickle
from config import GEMINI_API_KEY, GEMINI_MODEL, BOOKS_DIR, MAX_UPLOAD_SIZE_MB

app = FastAPI()
templates = Jinja2Templates(directory="templates")

# Configure Gemini
if GEMINI_API_KEY:
    genai.configure(api_key=GEMINI_API_KEY)
else:
    print("Warning: GEMINI_API_KEY not set. Chat features will not work.")


# Pydantic models for API requests
class ChatRequest(BaseModel):
    book_id: str
    chapter_index: int
    message: str
    action: Optional[str] = None  # 'explain', 'summarize', 'simplify', or None for regular chat

@lru_cache(maxsize=10)
def load_book_cached(folder_name: str) -> Optional[Book]:
    """
    Loads the book from the pickle file.
    Cached so we don't re-read the disk on every click.
    """
    file_path = os.path.join(BOOKS_DIR, folder_name, "book.pkl")
    if not os.path.exists(file_path):
        return None

    try:
        with open(file_path, "rb") as f:
            book = pickle.load(f)

        # Backward compatibility: add chat_history if missing
        if not hasattr(book, 'chat_history'):
            book.chat_history = {}

        return book
    except Exception as e:
        print(f"Error loading book {folder_name}: {e}")
        return None

@app.get("/", response_class=HTMLResponse)
async def library_view(request: Request):
    """Lists all available processed books."""
    books = []

    # Scan directory for folders ending in '_data' that have a book.pkl
    if os.path.exists(BOOKS_DIR):
        for item in os.listdir(BOOKS_DIR):
            if item.endswith("_data") and os.path.isdir(item):
                # Try to load it to get the title
                book = load_book_cached(item)
                if book:
                    books.append({
                        "id": item,
                        "title": book.metadata.title,
                        "author": ", ".join(book.metadata.authors),
                        "chapters": len(book.spine)
                    })

    return templates.TemplateResponse("library.html", {"request": request, "books": books})

@app.get("/read/{book_id}", response_class=HTMLResponse)
async def redirect_to_first_chapter(book_id: str):
    """Helper to just go to chapter 0."""
    return await read_chapter(book_id=book_id, chapter_index=0)

@app.get("/read/{book_id}/{chapter_index}", response_class=HTMLResponse)
async def read_chapter(request: Request, book_id: str, chapter_index: int):
    """The main reader interface."""
    book = load_book_cached(book_id)
    if not book:
        raise HTTPException(status_code=404, detail="Book not found")

    if chapter_index < 0 or chapter_index >= len(book.spine):
        raise HTTPException(status_code=404, detail="Chapter not found")

    current_chapter = book.spine[chapter_index]

    # Calculate Prev/Next links
    prev_idx = chapter_index - 1 if chapter_index > 0 else None
    next_idx = chapter_index + 1 if chapter_index < len(book.spine) - 1 else None

    return templates.TemplateResponse("reader.html", {
        "request": request,
        "book": book,
        "current_chapter": current_chapter,
        "chapter_index": chapter_index,
        "book_id": book_id,
        "prev_idx": prev_idx,
        "next_idx": next_idx
    })

@app.get("/read/{book_id}/images/{image_name}")
async def serve_image(book_id: str, image_name: str):
    """
    Serves images specifically for a book.
    The HTML contains <img src="images/pic.jpg">.
    The browser resolves this to /read/{book_id}/images/pic.jpg.
    """
    # Security check: ensure book_id is clean
    safe_book_id = os.path.basename(book_id)
    safe_image_name = os.path.basename(image_name)

    img_path = os.path.join(BOOKS_DIR, safe_book_id, "images", safe_image_name)

    if not os.path.exists(img_path):
        raise HTTPException(status_code=404, detail="Image not found")

    return FileResponse(img_path)


@app.post("/api/upload")
async def upload_epub(file: UploadFile = File(...)):
    """
    Handle EPUB file upload and process it automatically.
    """
    if not file.filename.endswith('.epub'):
        raise HTTPException(status_code=400, detail="Only EPUB files are allowed")

    # Read file content
    content = await file.read()
    file_size_mb = len(content) / (1024 * 1024)

    if file_size_mb > MAX_UPLOAD_SIZE_MB:
        raise HTTPException(status_code=400, detail=f"File too large. Max size is {MAX_UPLOAD_SIZE_MB}MB")

    # Save temp file
    temp_path = os.path.join(BOOKS_DIR, file.filename)
    with open(temp_path, 'wb') as f:
        f.write(content)

    try:
        # Process the EPUB
        output_dir = os.path.splitext(file.filename)[0] + "_data"
        book_obj = process_epub(temp_path, output_dir)
        save_to_pickle(book_obj, output_dir)

        # Clear cache so the new book appears
        load_book_cached.cache_clear()

        return JSONResponse({
            "success": True,
            "message": f"Book '{book_obj.metadata.title}' processed successfully",
            "book_id": output_dir
        })
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Error processing EPUB: {str(e)}")
    finally:
        # Clean up temp file
        if os.path.exists(temp_path):
            os.remove(temp_path)


def save_book(book: Book, book_id: str):
    """Save book data back to pickle file."""
    file_path = os.path.join(BOOKS_DIR, book_id, "book.pkl")
    with open(file_path, "wb") as f:
        pickle.dump(book, f)
    # Clear cache so next load gets fresh data
    load_book_cached.cache_clear()


@app.post("/api/chat")
async def chat_with_gemini(chat_req: ChatRequest):
    """
    Handle chat with Gemini about the current chapter.
    """
    if not GEMINI_API_KEY:
        raise HTTPException(status_code=503, detail="Gemini API key not configured")

    # Load book
    book = load_book_cached(chat_req.book_id)
    if not book:
        raise HTTPException(status_code=404, detail="Book not found")

    if chat_req.chapter_index < 0 or chat_req.chapter_index >= len(book.spine):
        raise HTTPException(status_code=404, detail="Chapter not found")

    chapter = book.spine[chat_req.chapter_index]

    # Initialize chat history for this chapter if not exists
    if chat_req.chapter_index not in book.chat_history:
        book.chat_history[chat_req.chapter_index] = []

    # Build the prompt based on action
    if chat_req.action == "explain":
        user_message = f"Please explain this chapter in detail:\n\n{chapter.text[:4000]}"
    elif chat_req.action == "summarize":
        user_message = f"Please provide a concise summary of this chapter:\n\n{chapter.text[:4000]}"
    elif chat_req.action == "simplify":
        user_message = f"Please explain this chapter in simpler terms:\n\n{chapter.text[:4000]}"
    else:
        # Regular chat - include chapter context
        user_message = f"Context (current chapter):\n{chapter.text[:2000]}\n\nUser question: {chat_req.message}"

    try:
        # Create Gemini model
        model = genai.GenerativeModel(GEMINI_MODEL)

        # Build chat history for context (last 10 messages)
        history = []
        for msg in book.chat_history[chat_req.chapter_index][-10:]:
            history.append({
                "role": msg.role,
                "parts": [msg.content]
            })

        # Start chat with history
        chat = model.start_chat(history=history)

        # Send message
        response = chat.send_message(user_message)

        # Save messages to history
        user_msg = ChatMessage(
            role="user",
            content=chat_req.message if not chat_req.action else f"[{chat_req.action.upper()}]",
            timestamp=datetime.now().isoformat(),
            language=None
        )
        model_msg = ChatMessage(
            role="model",
            content=response.text,
            timestamp=datetime.now().isoformat(),
            language=None
        )

        book.chat_history[chat_req.chapter_index].append(user_msg)
        book.chat_history[chat_req.chapter_index].append(model_msg)

        # Save updated book
        save_book(book, chat_req.book_id)

        return JSONResponse({
            "success": True,
            "response": response.text,
            "history": [
                {
                    "role": msg.role,
                    "content": msg.content,
                    "timestamp": msg.timestamp
                }
                for msg in book.chat_history[chat_req.chapter_index]
            ]
        })

    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Error communicating with Gemini: {str(e)}")


@app.get("/api/chat/history/{book_id}/{chapter_index}")
async def get_chat_history(book_id: str, chapter_index: int):
    """Get chat history for a specific chapter."""
    book = load_book_cached(book_id)
    if not book:
        raise HTTPException(status_code=404, detail="Book not found")

    history = book.chat_history.get(chapter_index, [])
    return JSONResponse({
        "history": [
            {
                "role": msg.role,
                "content": msg.content,
                "timestamp": msg.timestamp
            }
            for msg in history
        ]
    })


if __name__ == "__main__":
    import uvicorn
    print("Starting server at http://127.0.0.1:8123")
    uvicorn.run(app, host="127.0.0.1", port=8123)
