"""Main FastAPI application for LocalMins."""

from fastapi import FastAPI, Request, Depends, HTTPException, Form, UploadFile, File
from fastapi.responses import HTMLResponse, RedirectResponse
from fastapi.staticfiles import StaticFiles
from fastapi.templating import Jinja2Templates
from sqlalchemy.orm import Session
from datetime import datetime
from pydantic import BaseModel
from typing import Optional, List

from database import get_db, init_db
from models import Meeting
from ai_engine import LocalLLM
from rag_service import RAGService
from services.audio import Transcriber
from services.calendar import GoogleCalendarService

# Initialize FastAPI app
app = FastAPI(title="LocalMins - Private Meeting Intelligence")

# Initialize templates
templates = Jinja2Templates(directory="templates")

# Initialize AI services
llm = LocalLLM()
rag = RAGService()
transcriber = Transcriber(model_size="small.en", device="cpu")  # Use CPU to avoid cuDNN issues
calendar_service = GoogleCalendarService()

# Pydantic models for API
class MeetingCreate(BaseModel):
    title: str
    raw_transcript: Optional[str] = ""

class MeetingUpdate(BaseModel):
    title: Optional[str] = None
    raw_transcript: Optional[str] = None

class ChatQuery(BaseModel):
    question: str


# Initialize database on startup
@app.on_event("startup")
def startup_event():
    """Initialize database tables on startup."""
    init_db()


# Routes
@app.get("/", response_class=HTMLResponse)
async def dashboard(request: Request, db: Session = Depends(get_db)):
    """Display dashboard with all meetings."""
    meetings = db.query(Meeting).order_by(Meeting.date.desc()).all()
    return templates.TemplateResponse(
        "index.html",
        {"request": request, "meetings": meetings}
    )


@app.get("/editor", response_class=HTMLResponse)
async def new_meeting_editor(request: Request):
    """Display editor for creating a new meeting."""
    return templates.TemplateResponse(
        "editor.html",
        {"request": request, "meeting": None}
    )


@app.get("/editor/{meeting_id}", response_class=HTMLResponse)
async def edit_meeting_page(request: Request, meeting_id: int, db: Session = Depends(get_db)):
    """Display editor for editing an existing meeting."""
    meeting = db.query(Meeting).filter(Meeting.id == meeting_id).first()
    if not meeting:
        raise HTTPException(status_code=404, detail="Meeting not found")
    
    return templates.TemplateResponse(
        "editor.html",
        {"request": request, "meeting": meeting}
    )


@app.post("/api/meetings")
async def create_meeting(
    title: str = Form(...),
    raw_transcript: str = Form(""),
    db: Session = Depends(get_db)
):
    """Create a new meeting."""
    meeting = Meeting(
        title=title,
        raw_transcript=raw_transcript,
        date=datetime.utcnow()
    )
    db.add(meeting)
    db.commit()
    db.refresh(meeting)
    
    # Redirect to editor for the new meeting
    return RedirectResponse(url=f"/editor/{meeting.id}", status_code=303)


@app.post("/api/meetings/{meeting_id}/update")
async def update_meeting(
    meeting_id: int,
    title: str = Form(...),
    raw_transcript: str = Form(""),
    db: Session = Depends(get_db)
):
    """Update an existing meeting."""
    meeting = db.query(Meeting).filter(Meeting.id == meeting_id).first()
    if not meeting:
        raise HTTPException(status_code=404, detail="Meeting not found")
    
    meeting.title = title
    meeting.raw_transcript = raw_transcript
    db.commit()
    
    return RedirectResponse(url=f"/editor/{meeting.id}", status_code=303)


@app.post("/api/meetings/{meeting_id}/summarize")
async def summarize_meeting(meeting_id: int, db: Session = Depends(get_db)):
    """Generate AI summary for a meeting."""
    meeting = db.query(Meeting).filter(Meeting.id == meeting_id).first()
    if not meeting:
        raise HTTPException(status_code=404, detail="Meeting not found")
    
    if not meeting.raw_transcript:
        raise HTTPException(status_code=400, detail="No transcript to summarize")
    
    # Generate summary using local LLM
    summary = llm.summarize_text(meeting.raw_transcript)
    
    # Extract action items
    action_items = llm.extract_action_items(summary)
    
    # Update meeting
    meeting.summary = summary
    meeting.action_items = action_items
    db.commit()
    
    # Ingest into RAG system (combine transcript and summary)
    rag_text = f"{meeting.raw_transcript}\n\nSummary:\n{summary}"
    rag.ingest_meeting(rag_text, meeting.id, meeting.title)
    
    return {
        "success": True,
        "summary": summary,
        "action_items": action_items
    }


@app.post("/api/chat")
async def chat_query(query: ChatQuery):
    """Query meetings using RAG."""
    answer = rag.query_chat(query.question)
    return {"answer": answer}


@app.delete("/api/meetings/{meeting_id}")
async def delete_meeting(meeting_id: int, db: Session = Depends(get_db)):
    """Delete a meeting and its RAG data."""
    meeting = db.query(Meeting).filter(Meeting.id == meeting_id).first()
    if not meeting:
        raise HTTPException(status_code=404, detail="Meeting not found")
    
    # Delete from RAG
    rag.delete_meeting(meeting_id)
    
    # Delete from database
    db.delete(meeting)
    db.commit()
    
    return {"success": True}


@app.get("/api/meetings", response_model=List[dict])
async def list_meetings(db: Session = Depends(get_db)):
    """List all meetings (for AJAX)."""
    meetings = db.query(Meeting).order_by(Meeting.date.desc()).all()
    return [
        {
            "id": m.id,
            "title": m.title,
            "date": m.date.isoformat(),
            "has_summary": bool(m.summary)
        }
        for m in meetings
    ]


@app.post("/upload-audio")
async def upload_audio(file: UploadFile = File(...)):
    """
    Upload and transcribe audio file.
    
    Accepts: .mp3, .wav, .m4a, .ogg, .flac
    Returns: Transcript text
    
    CRITICAL: Whisper model loads, transcribes, then immediately unloads
    to free VRAM for the LLM summarization step.
    """
    import os
    import uuid
    
    # Validate file type
    allowed_extensions = {".mp3", ".wav", ".m4a", ".ogg", ".flac", ".webm"}
    file_ext = os.path.splitext(file.filename)[1].lower()
    
    if file_ext not in allowed_extensions:
        raise HTTPException(
            status_code=400,
            detail=f"Unsupported file type: {file_ext}. Allowed: {', '.join(allowed_extensions)}"
        )
    
    # Generate unique filename
    unique_filename = f"{uuid.uuid4()}{file_ext}"
    file_path = os.path.join("uploads", unique_filename)
    
    try:
        # Save uploaded file
        with open(file_path, "wb") as f:
            content = await file.read()
            f.write(content)
        
        print(f"Audio Upload: Saved {file.filename} ({len(content)} bytes)")
        
        # CRITICAL: Unload LLM to make room for Whisper (4GB VRAM constraint)
        print("Audio Upload: Unloading LLM to free VRAM for Whisper...")
        llm.unload_model()
        
        # Transcribe audio
        # CRITICAL: Model loads here, transcribes, then unloads in transcriber.transcribe()
        result = transcriber.transcribe(file_path)
        
        # CRITICAL: Reload LLM back into VRAM for future summarization
        print("Audio Upload: Reloading LLM...")
        llm.reload_model()
        
        print(f"Audio Upload: Transcribed {result['duration']:.1f}s of audio")
        
        return {
            "success": True,
            "transcript": result["text"],
            "language": result["language"],
            "duration": result["duration"],
            "filename": file.filename
        }
        
    except Exception as e:
        print(f"Audio Upload: Error - {str(e)}")
        raise HTTPException(status_code=500, detail=f"Transcription failed: {str(e)}")
        
    finally:
        # Clean up temporary file
        if os.path.exists(file_path):
            os.remove(file_path)
            print(f"Audio Upload: Cleaned up {unique_filename}")


@app.get("/calendar/events")
async def get_calendar_events(max_results: int = 5):
    """
    Fetch upcoming meetings from Google Calendar.
    
    Args:
        max_results: Maximum number of events to fetch (default: 5)
    
    Returns:
        List of upcoming meetings with details
    """
    try:
        meetings = calendar_service.get_upcoming_meetings(max_results=max_results)
        
        if not meetings:
            return {
                "success": True,
                "events": [],
                "message": "No upcoming events found. Make sure you've authenticated with Google Calendar."
            }
        
        return {
            "success": True,
            "events": meetings,
            "count": len(meetings)
        }
        
    except Exception as e:
        print(f"Calendar API: Error - {str(e)}")
        raise HTTPException(
            status_code=500,
            detail=f"Failed to fetch calendar events: {str(e)}"
        )


@app.get("/calendar/events/{event_id}")
async def get_calendar_event(event_id: str):
    """
    Get detailed information about a specific calendar event.
    
    Args:
        event_id: Google Calendar event ID
    
    Returns:
        Event details including attendees, location, description
    """
    try:
        event = calendar_service.get_event_details(event_id)
        
        if not event:
            raise HTTPException(
                status_code=404,
                detail=f"Event {event_id} not found"
            )
        
        return {
            "success": True,
            "event": event
        }
        
    except HTTPException:
        raise
    except Exception as e:
        print(f"Calendar API: Error fetching event - {str(e)}")
        raise HTTPException(
            status_code=500,
            detail=f"Failed to fetch event details: {str(e)}"
        )


if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=8000)
