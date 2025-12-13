"""Local AI engine using Ollama for meeting summarization with optimizations."""

import ollama
from typing import Optional, Iterator
import asyncio


class LocalLLM:
    """Wrapper for local Ollama LLM operations with performance optimizations."""
    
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
        
        # Preload model to keep it in VRAM
        self._preload_model()
    
    def _preload_model(self):
        """Preload the model into VRAM to avoid first-request delays."""
        try:
            # Simple generation to load model into memory
            self.client.generate(
                model=self.model,
                prompt="Hi",
                keep_alive=-1,  # Keep model in memory indefinitely
                options={"num_predict": 1}
            )
            print(f"AI Engine: Preloaded {self.model} model into VRAM")
        except Exception as e:
            print(f"AI Engine: Model preload failed (will load on first use): {e}")
    
    def unload_model(self):
        """
        Unload the LLM from VRAM to make room for other models (e.g., Whisper).
        CRITICAL for 4GB VRAM constraint.
        """
        import gc
        import torch
        
        try:
            # Tell Ollama to unload the model (keep_alive=0)
            self.client.generate(
                model=self.model,
                prompt="",
                keep_alive=0  # Unload immediately
            )
            print(f"AI Engine: Unloaded {self.model} from VRAM")
            
            # Force garbage collection and CUDA cache clear
            gc.collect()
            if torch.cuda.is_available():
                torch.cuda.empty_cache()
                torch.cuda.synchronize()
            
        except Exception as e:
            print(f"AI Engine: Model unload warning: {e}")
    
    def reload_model(self):
        """Reload the LLM into VRAM after it was unloaded."""
        print(f"AI Engine: Reloading {self.model} into VRAM...")
        self._preload_model()
    
    def summarize_text(self, text: str, stream: bool = False) -> str:
        """
        Summarize meeting transcript into structured minutes.
        
        Args:
            text: The raw meeting transcript or notes
            stream: Whether to stream the response (for future streaming UI)
            
        Returns:
            Markdown-formatted summary with action items
        """
        # Optimized prompt - more concise for faster processing
        prompt = f"""Summarize this meeting concisely in Markdown:

{text}

Include:
1. Brief overview
2. Key points
3. Decisions
4. Action Items (if any)"""

        try:
            # Call Ollama API with optimizations
            response = self.client.generate(
                model=self.model,
                prompt=prompt,
                keep_alive=-1,  # Keep model loaded in VRAM (critical for speed)
                options={
                    "temperature": 0.3,  # Lower temperature for faster, more focused responses
                    "num_predict": 500,   # Limit token generation for speed
                }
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
