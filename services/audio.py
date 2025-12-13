"""Audio transcription service using faster-whisper with strict memory management."""

import gc
import torch
from faster_whisper import WhisperModel
from typing import Optional
import os


class Transcriber:
    """
    Audio transcription service using faster-whisper.
    
    CRITICAL: Implements strict memory management for 4GB VRAM constraint.
    Model is loaded, used, then IMMEDIATELY unloaded to free VRAM for LLM.
    """
    
    def __init__(
        self,
        model_size: str = "small.en",
        device: str = "cuda",
        compute_type: str = "float16"
    ):
        """
        Initialize transcriber configuration.
        
        Args:
            model_size: Whisper model size (tiny.en, base.en, small.en, medium.en)
                       Default: small.en (~500MB VRAM, good accuracy)
            device: Device to use (cuda or cpu)
            compute_type: Computation precision (float16 for GPU, int8 for CPU)
        
        Note: Model is NOT loaded here to save memory. It's loaded only during transcription.
        """
        self.model_size = model_size
        self.device = device
        self.compute_type = compute_type if device == "cuda" else "int8"
        
        print(f"Transcriber: Configured with {model_size} model on {device}")
    
    def transcribe(self, file_path: str, language: str = "en") -> dict:
        """
        Transcribe audio file to text with strict memory management.
        
        Args:
            file_path: Path to audio file (mp3, wav, m4a, etc.)
            language: Language code (default: en)
        
        Returns:
            Dictionary with:
                - text: Full transcript
                - language: Detected/specified language
                - duration: Audio duration in seconds
        
        CRITICAL: Model is deleted and CUDA cache cleared after transcription!
        """
        model = None
        try:
            # Check if file exists
            if not os.path.exists(file_path):
                raise FileNotFoundError(f"Audio file not found: {file_path}")
            
            print(f"Transcriber: Loading {self.model_size} model into {self.device}...")
            
            # Load model into VRAM
            model = WhisperModel(
                self.model_size,
                device=self.device,
                compute_type=self.compute_type
            )
            
            print(f"Transcriber: Transcribing {os.path.basename(file_path)}...")
            
            # Transcribe audio
            segments, info = model.transcribe(
                file_path,
                language=language,
                beam_size=5,  # Good balance of speed and accuracy
                vad_filter=True,  # Voice activity detection (removes silence)
                vad_parameters=dict(min_silence_duration_ms=500)
            )
            
            # Collect all segments into full transcript
            transcript_parts = []
            for segment in segments:
                transcript_parts.append(segment.text.strip())
            
            full_transcript = " ".join(transcript_parts)
            
            print(f"Transcriber: Completed! Duration: {info.duration:.1f}s, Language: {info.language}")
            
            result = {
                "text": full_transcript,
                "language": info.language,
                "duration": info.duration
            }
            
            return result
            
        except Exception as e:
            print(f"Transcriber: Error during transcription: {e}")
            raise
            
        finally:
            # CRITICAL: Free VRAM immediately for LLM to use
            if model is not None:
                print("Transcriber: Unloading model and clearing CUDA cache...")
                del model
                gc.collect()
                
                # Clear CUDA cache if using GPU
                if self.device == "cuda" and torch.cuda.is_available():
                    torch.cuda.empty_cache()
                    torch.cuda.synchronize()
                
                print("Transcriber: VRAM freed successfully")
    
    def transcribe_to_text(self, file_path: str) -> str:
        """
        Convenience method that returns just the transcript text.
        
        Args:
            file_path: Path to audio file
        
        Returns:
            Transcript as plain text string
        """
        result = self.transcribe(file_path)
        return result["text"]
