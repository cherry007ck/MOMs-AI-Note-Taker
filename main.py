"""Main FastAPI application for LocalMins."""

from fastapi import FastAPI, Request, Depends, HTTPException, Form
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

# Initialize FastAPI app
app = FastAPI(title="LocalMins - Private Meeting Intelligence")

# Initialize templates
templates = Jinja2Templates(directory="templates")

# Initialize AI services
llm = LocalLLM()
rag = RAGService()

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


if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=8000)
