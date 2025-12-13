"""Database models for LocalMins."""

from sqlalchemy import Column, Integer, String, Text, DateTime
from datetime import datetime
from database import Base


class Meeting(Base):
    """Meeting model for storing meeting data and AI-generated content."""
    
    __tablename__ = "meetings"
    
    id = Column(Integer, primary_key=True, index=True)
    title = Column(String(255), nullable=False)
    raw_transcript = Column(Text, nullable=True)
    summary = Column(Text, nullable=True)
    action_items = Column(Text, nullable=True)
    date = Column(DateTime, default=datetime.utcnow, nullable=False)
    
    def __repr__(self):
        return f"<Meeting(id={self.id}, title='{self.title}', date='{self.date}')>"
