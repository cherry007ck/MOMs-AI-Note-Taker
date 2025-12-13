# LocalMins - Private Meeting Intelligence

🎯 **A secure, offline meeting note-taker that keeps all your data local**

LocalMins processes meeting transcripts using local AI (Ollama), generates intelligent summaries with action items, and enables you to chat with your meeting history using RAG (Retrieval Augmented Generation). **No external APIs. No cloud services. 100% private.**

## ✨ Features

- 📝 **Meeting Notes Management**: Create, edit, and organize meeting notes
- 🤖 **AI-Powered Summarization**: Generate structured summaries with action items using local LLMs
- 💬 **Chat with Meetings**: Ask questions about your meetings using RAG
- 🔒 **100% Private**: All data and AI processing stays on your machine
- 🌙 **Beautiful Dark UI**: Clean, modern interface with glassmorphism effects
- ⚡ **Fast & Local**: No internet required, no API costs

## 🛠️ Tech Stack

- **Backend**: FastAPI (Python)
- **Database**: SQLite
- **Vector Store**: ChromaDB (local persistence)
- **AI Engine**: Ollama (phi3.5 model)
- **Embeddings**: sentence-transformers (all-MiniLM-L6-v2)
- **Frontend**: Jinja2 templates + Tailwind CSS

## 📋 Prerequisites

1. **Python 3.10 or higher**
2. **Ollama installed and running**
   - Install from: https://ollama.ai
   - Pull the phi3.5 model:
     ```bash
     ollama pull phi3.5
     ```
   - Ensure Ollama is running on `localhost:11434`

## 🚀 Installation

1. **Clone or download this repository**

2. **Create a virtual environment**:
   ```bash
   python -m venv venv
   source venv/bin/activate  # On Windows: venv\Scripts\activate
   ```

3. **Install dependencies**:
   ```bash
   pip install -r requirements.txt
   ```

4. **Verify Ollama is running**:
   ```bash
   curl http://localhost:11434/api/tags
   ```
   You should see the phi3.5 model listed.

## ▶️ Running the Application

1. **Start the server**:
   ```bash
   uvicorn main:app --reload
   ```

2. **Open your browser**:
   Navigate to `http://localhost:8000`

3. **Create your first meeting**:
   - Click "New Meeting"
   - Enter a title and paste your meeting notes
   - Click "Save Meeting"
   - Click "Generate Minutes" to create an AI summary

## 📖 Usage Guide

### Creating a Meeting

1. Click "✨ New Meeting" from the dashboard
2. Enter a descriptive title (e.g., "Q4 Planning Meeting - Dec 13, 2025")
3. Paste your meeting transcript or notes in the text area
4. Click "💾 Save Meeting"

### Generating AI Summary

1. After saving a meeting, click "✨ Generate Minutes"
2. Wait for the local AI to process (typically 10-30 seconds)
3. View the structured summary and extracted action items

### Chatting with Meetings

1. From the dashboard, use the chat interface at the top
2. Ask questions like:
   - "What were the main decisions from last week's meetings?"
   - "List all action items assigned to me"
   - "Summarize discussions about the new product feature"
3. The AI will search your meetings and provide context-aware answers

### Managing Meetings

- **Edit**: Click on any meeting card to edit
- **Delete**: Hover over a meeting card and click the 🗑️ icon

## 🗂️ Project Structure

```
mom-ai-note-taker/
├── main.py              # FastAPI application
├── database.py          # Database configuration
├── models.py            # SQLAlchemy models
├── ai_engine.py         # Local LLM wrapper (Ollama)
├── rag_service.py       # RAG system with ChromaDB
├── requirements.txt     # Python dependencies
├── templates/           # Jinja2 templates
│   ├── base.html       # Base template
│   ├── index.html      # Dashboard
│   └── editor.html     # Meeting editor
├── meetings.db          # SQLite database (created on first run)
└── chroma_db/          # ChromaDB vector store (created on first run)
```

## 🔐 Privacy & Security

- **No External APIs**: All AI processing happens locally via Ollama
- **No Cloud Services**: Data never leaves your machine
- **Local Storage**: SQLite database and ChromaDB stored locally
- **Open Source**: Full transparency, audit the code yourself

## 🐛 Troubleshooting

### "Error generating summary"

- Ensure Ollama is running: `ollama serve`
- Verify phi3.5 model is installed: `ollama list`
- Check Ollama is accessible: `curl http://localhost:11434/api/tags`

### "No module named 'sentence_transformers'"

- Reinstall dependencies: `pip install -r requirements.txt`

### Slow summarization

- The phi3.5 model is running locally; speed depends on your hardware
- First-time model loading may take longer
- Consider using a smaller model if needed

## 🤝 Contributing

Contributions are welcome! Feel free to:
- Report bugs
- Suggest features
- Submit pull requests

## 📄 License

MIT License - Feel free to use and modify as needed.

## 🙏 Acknowledgments

- [Ollama](https://ollama.ai) - Local LLM runtime
- [ChromaDB](https://www.trychroma.com/) - Vector database
- [FastAPI](https://fastapi.tiangolo.com/) - Web framework
- [Sentence Transformers](https://www.sbert.net/) - Embeddings

---

**Built with privacy in mind. Your meetings, your data, your machine.** 🔒
