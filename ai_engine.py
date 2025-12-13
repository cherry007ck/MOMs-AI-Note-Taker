"""Local AI engine using Ollama for meeting summarization."""

import ollama
from typing import Optional


class LocalLLM:
    """Wrapper for local Ollama LLM operations."""
    
    def __init__(self, model: str = "phi3.5", host: str = "http://localhost:11434"):
        """
        Initialize the Local LLM client.
        
        Args:
            model: The Ollama model to use (default: phi3.5)
            host: The Ollama server URL (default: http://localhost:11434)
        """
        self.model = model
        self.host = host
        # Configure Ollama client
        self.client = ollama.Client(host=host)
    
    def summarize_text(self, text: str) -> str:
        """
        Summarize meeting transcript into structured minutes.
        
        Args:
            text: The raw meeting transcript or notes
            
        Returns:
            Markdown-formatted summary with action items
        """
        # Construct the prompt for meeting summarization
        prompt = f"""You are a professional secretary. Summarize the following meeting transcript into well-structured Markdown format.

Your summary should include:
1. A brief overview of the meeting
2. Key discussion points
3. Decisions made
4. A dedicated "Action Items" section with specific tasks and owners (if mentioned)

Meeting Transcript:
{text}

Please provide a clear, professional summary in Markdown format."""

        try:
            # Call Ollama API
            response = self.client.generate(
                model=self.model,
                prompt=prompt
            )
            
            # Extract the response text
            summary = response['response'].strip()
            return summary
            
        except Exception as e:
            return f"Error generating summary: {str(e)}\n\nPlease ensure Ollama is running with the {self.model} model."
    
    def extract_action_items(self, summary: str) -> str:
        """
        Extract just the action items from a summary.
        
        Args:
            summary: The full meeting summary
            
        Returns:
            Extracted action items as text
        """
        # Simple extraction: look for Action Items section
        if "Action Items" in summary or "action items" in summary.lower():
            parts = summary.split("Action Items")
            if len(parts) > 1:
                # Get everything after "Action Items"
                action_section = parts[1].split("\n\n")[0] if "\n\n" in parts[1] else parts[1]
                return action_section.strip()
        
        # If no action items section found, return empty
        return "No action items identified."
