"""Google Calendar integration for fetching meeting details."""

import os
import pickle
from datetime import datetime
from typing import List, Dict, Optional
from google.auth.transport.requests import Request
from google.oauth2.credentials import Credentials
from google_auth_oauthlib.flow import InstalledAppFlow
from googleapiclient.discovery import build
from googleapiclient.errors import HttpError


# If modifying these scopes, delete token.json
SCOPES = ['https://www.googleapis.com/auth/calendar.readonly']


class GoogleCalendarService:
    """Service for fetching meeting details from Google Calendar."""
    
    def __init__(
        self,
        credentials_file: str = "credentials.json",
        token_file: str = "token.json"
    ):
        """
        Initialize Google Calendar service.
        
        Args:
            credentials_file: Path to OAuth 2.0 Client ID credentials
            token_file: Path to store/load access token
        """
        self.credentials_file = credentials_file
        self.token_file = token_file
        self.creds = None
        self.service = None
    
    def authenticate(self) -> bool:
        """
        Authenticate with Google Calendar API using OAuth 2.0.
        
        Returns:
            True if authentication successful, False otherwise
        """
        try:
            # Check if token.json exists
            if os.path.exists(self.token_file):
                self.creds = Credentials.from_authorized_user_file(self.token_file, SCOPES)
            
            # If no valid credentials, initiate login flow
            if not self.creds or not self.creds.valid:
                if self.creds and self.creds.expired and self.creds.refresh_token:
                    # Refresh expired token
                    print("Calendar: Refreshing expired token...")
                    self.creds.refresh(Request())
                else:
                    # Check if credentials.json exists
                    if not os.path.exists(self.credentials_file):
                        print(f"Calendar: ERROR - {self.credentials_file} not found!")
                        print("Please download OAuth 2.0 Client ID credentials from Google Cloud Console")
                        return False
                    
                    # Initiate OAuth flow
                    print("Calendar: Starting OAuth flow (browser will open)...")
                    flow = InstalledAppFlow.from_client_secrets_file(
                        self.credentials_file, SCOPES
                    )
                    self.creds = flow.run_local_server(port=0)
                
                # Save credentials for next run
                with open(self.token_file, 'w') as token:
                    token.write(self.creds.to_json())
                print(f"Calendar: Token saved to {self.token_file}")
            
            # Build service
            self.service = build('calendar', 'v3', credentials=self.creds)
            print("Calendar: Successfully authenticated with Google Calendar API")
            return True
            
        except Exception as e:
            print(f"Calendar: Authentication error - {str(e)}")
            return False
    
    def get_upcoming_meetings(self, max_results: int = 5) -> List[Dict]:
        """
        Fetch upcoming meetings from Google Calendar.
        
        Args:
            max_results: Maximum number of events to fetch
        
        Returns:
            List of meeting dictionaries with: id, summary, start, attendees
        """
        if not self.service:
            if not self.authenticate():
                return []
        
        try:
            # Get current time in RFC3339 format
            now = datetime.utcnow().isoformat() + 'Z'  # 'Z' indicates UTC
            
            print(f"Calendar: Fetching {max_results} upcoming events...")
            
            # Call the Calendar API
            events_result = self.service.events().list(
                calendarId='primary',
                timeMin=now,
                maxResults=max_results,
                singleEvents=True,
                orderBy='startTime'
            ).execute()
            
            events = events_result.get('items', [])
            
            if not events:
                print("Calendar: No upcoming events found")
                return []
            
            # Parse events into clean format
            meetings = []
            for event in events:
                meeting = {
                    'id': event.get('id', ''),
                    'summary': event.get('summary', 'No Title'),
                    'start': self._parse_datetime(event.get('start', {})),
                    'end': self._parse_datetime(event.get('end', {})),
                    'attendees': self._parse_attendees(event.get('attendees', [])),
                    'location': event.get('location', ''),
                    'description': event.get('description', '')
                }
                meetings.append(meeting)
            
            print(f"Calendar: Retrieved {len(meetings)} events")
            return meetings
            
        except HttpError as error:
            print(f"Calendar: HTTP error - {error}")
            return []
        except Exception as e:
            print(f"Calendar: Error fetching events - {str(e)}")
            return []
    
    def _parse_datetime(self, datetime_obj: Dict) -> str:
        """
        Parse Google Calendar datetime object.
        
        Args:
            datetime_obj: DateTime object from Calendar API
        
        Returns:
            ISO format datetime string
        """
        # Try dateTime first (specific time)
        if 'dateTime' in datetime_obj:
            return datetime_obj['dateTime']
        # Fall back to date (all-day event)
        elif 'date' in datetime_obj:
            return datetime_obj['date']
        return ''
    
    def _parse_attendees(self, attendees_list: List[Dict]) -> List[str]:
        """
        Parse attendees list to extract emails.
        
        Args:
            attendees_list: List of attendee objects
        
        Returns:
            List of attendee email addresses
        """
        emails = []
        for attendee in attendees_list:
            email = attendee.get('email', '')
            if email:
                emails.append(email)
        return emails
    
    def get_event_details(self, event_id: str) -> Optional[Dict]:
        """
        Get detailed information about a specific event.
        
        Args:
            event_id: Google Calendar event ID
        
        Returns:
            Event details dictionary or None if not found
        """
        if not self.service:
            if not self.authenticate():
                return None
        
        try:
            event = self.service.events().get(
                calendarId='primary',
                eventId=event_id
            ).execute()
            
            return {
                'id': event.get('id', ''),
                'summary': event.get('summary', 'No Title'),
                'start': self._parse_datetime(event.get('start', {})),
                'end': self._parse_datetime(event.get('end', {})),
                'attendees': self._parse_attendees(event.get('attendees', [])),
                'location': event.get('location', ''),
                'description': event.get('description', ''),
                'organizer': event.get('organizer', {}).get('email', '')
            }
            
        except HttpError as error:
            print(f"Calendar: Error fetching event {event_id} - {error}")
            return None
