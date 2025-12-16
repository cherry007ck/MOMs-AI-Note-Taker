# Google Calendar Integration Setup Guide

## Overview
LocalMins can now fetch meeting details from Google Calendar to automatically populate meeting information (title, participants, time).

## Prerequisites
- Google account with access to Google Calendar
- Google Cloud Console project

## Setup Steps

### 1. Create Google Cloud Project

1. Go to [Google Cloud Console](https://console.cloud.google.com/)
2. Create a new project or select an existing one
3. Note your project name/ID

### 2. Enable Google Calendar API

1. In the Cloud Console, go to **APIs & Services > Library**
2. Search for "Google Calendar API"
3. Click on it and press **Enable**

### 3. Create OAuth 2.0 Credentials

1. Go to **APIs & Services > Credentials**
2. Click **Create Credentials > OAuth client ID**
3. If prompted, configure OAuth consent screen:
   - User Type: **External** (for personal use)
   - App name: `LocalMins`
   - User support email: Your email
   - Developer contact: Your email
   - Scopes: Add `../auth/calendar.readonly`
   - Test users: Add your email
   - Save and continue

4. Create OAuth client ID:
   - Application type: **Desktop app**
   - Name: `LocalMins Desktop`
   - Click **Create**

5. Download the credentials:
   - Click the **Download** button (⬇️) next to your newly created OAuth client
   - Save the file as `credentials.json`
   - Move it to your LocalMins project root: `/home/luffy/Downloads/mom-ai-note-taker/credentials.json`

### 4. First-Time Authentication

When you first access the calendar endpoints, the OAuth flow will automatically start:

```bash
# Start the server
./venv/bin/uvicorn main:app --host 0.0.0.0 --port 8000 --reload

# In another terminal, test the calendar endpoint
curl http://localhost:8000/calendar/events
```

**What happens:**
1. Browser window opens automatically
2. Sign in with your Google account
3. Grant LocalMins permission to **read your calendar** (readonly access)
4. Authorization completes
5. `token.json` is created (contains your access token)
6. Calendar events are fetched and returned

### 5. Token Persistence

- `token.json` is created after first auth and stored locally
- Subsequent requests use this token (no browser popup)
- Token auto-refreshes when expired
- Both `credentials.json` and `token.json` are gitignored for security

## API Endpoints

### Get Upcoming Events
```bash
# Get next 5 events
GET /calendar/events

# Get next 10 events
GET /calendar/events?max_results=10
```

**Response:**
```json
{
  "success": true,
  "events": [
    {
      "id": "event_id_here",
      "summary": "Team Standup",
      "start": "2025-12-16T10:00:00Z",
      "end": "2025-12-16T10:30:00Z",
      "attendees": ["alice@example.com", "bob@example.com"],
      "location": "Meeting Room A",
      "description": "Daily standup meeting"
    }
  ],
  "count": 1
}
```

### Get Event Details
```bash
GET /calendar/events/{event_id}
```

**Response:**
```json
{
  "success": true,
  "event": {
    "id": "event_id",
    "summary": "Team Standup",
    "start": "2025-12-16T10:00:00Z",
    "end": "2025-12-16T10:30:00Z",
    "attendees": ["alice@example.com", "bob@example.com"],
    "location": "Meeting Room A",
    "description": "Daily standup meeting",
    "organizer": "manager@example.com"
  }
}
```

## Security Notes

### ✅ Safe Practices
- `credentials.json` and `token.json` are gitignored
- OAuth tokens stored locally only
- Read-only calendar access (cannot modify events)
- Credentials never leave your machine

### ⚠️ Important
- **Never commit** `credentials.json` or `token.json` to git
- Keep these files secure on your local machine
- If compromised, revoke from Google Cloud Console

## Troubleshooting

### "credentials.json not found"
- Make sure you downloaded and placed `credentials.json` in project root
- Path should be: `/home/luffy/Downloads/mom-ai-note-taker/credentials.json`

### "No upcoming events found"
- Check if you have any upcoming calendar events
- Verify the calendar you're checking is your "primary" calendar
- Try increasing `max_results` parameter

### "Authentication failed"
- Delete `token.json` and re-authenticate
- Check OAuth consent screen is properly configured
- Ensure you added yourself as a test user

### "Insufficient permissions"
- Verify Google Calendar API is enabled in Cloud Console
- Check OAuth scopes include `calendar.readonly`
- Re-authenticate after scope changes

## Integration with LocalMins

### Use Case: Attach Notes to Calendar Events

1. Fetch upcoming meetings: `GET /calendar/events`
2. User selects a meeting from the list
3. Meeting title and attendees auto-populate the form
4. User records/uploads audio or types notes
5. AI generates summary
6. Summary is stored with calendar event metadata

## Future Enhancements

Potential future features:
- [ ] Write meeting notes back to calendar description
- [ ] Create follow-up events for action items
- [ ] Sync meeting status (attended/missed)
- [ ] Support multiple calendars
- [ ] Calendar event search and filter

## Testing

Test the integration:

```bash
# 1. Install dependencies
./venv/bin/pip install google-auth google-auth-oauthlib google-auth-httplib2 google-api-python-client

# 2. Place credentials.json in project root

# 3. Start server
./venv/bin/uvicorn main:app --host 0.0.0.0 --port 8000 --reload

# 4. Test endpoint
curl http://localhost:8000/calendar/events

# 5. First time: Browser opens for OAuth
# 6. Subsequent times: Returns events directly
```

## Privacy

LocalMins Calendar Integration:
- ✅ **Local-first**: All data stays on your machine
- ✅ **Read-only**: Cannot modify your calendar
- ✅ **Transparent**: Open source, inspect the code
- ✅ **No external servers**: Direct Google Calendar API connection
- ✅ **Revocable**: Revoke access anytime from Google account settings
