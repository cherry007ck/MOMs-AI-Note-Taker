"""RAG service with performance optimizations for faster chat responses."""

import chromadb
from chromadb.config import Settings
from sentence_transformers import SentenceTransformer
import ollama
from typing import List, Dict, Optional
import re
from functools import lru_cache


class RAGService:
    """Service for ingesting and querying meeting data using RAG with optimizations."""
    
    # Class-level cache for embedding model (shared across instances)
    _embedding_model_cache: Optional[SentenceTransformer] = None
    _cache_lock = False
    
    def __init__(
        self, 
        embedding_model: str = "all-MiniLM-L6-v2",
        chroma_path: str = "./chroma_db",
        llm_model: str = "phi3.5",
        ollama_host: str = "http://localhost:11434"
    ):
        """
        Initialize RAG service with local embeddings and ChromaDB.
        
        Args:
            embedding_model: SentenceTransformer model for embeddings
            chroma_path: Path to ChromaDB persistent storage
            llm_model: Ollama model for generating responses
            ollama_host: Ollama server URL
        """
        # Detect GPU availability for embeddings
        import torch
        self.device = "cuda" if torch.cuda.is_available() else "cpu"
        print(f"RAG Service: Using device '{self.device}' for embeddings")
        
        # Use cached embedding model for faster performance
        if RAGService._embedding_model_cache is None and not RAGService._cache_lock:
            RAGService._cache_lock = True
            try:
                # Load model with GPU support if available
                RAGService._embedding_model_cache = SentenceTransformer(
                    embedding_model,
                    device=self.device
                )
                print(f"RAG Service: Loaded embedding model on {self.device}")
            except Exception as e:
                # Fallback to CPU if GPU fails
                print(f"GPU initialization failed, falling back to CPU: {e}")
                RAGService._embedding_model_cache = SentenceTransformer(embedding_model)
            RAGService._cache_lock = False
        
        self.embedding_model = RAGService._embedding_model_cache
        
        # Initialize ChromaDB with persistent storage
        self.chroma_client = chromadb.PersistentClient(path=chroma_path)
        
        # Get or create collection
        self.collection = self.chroma_client.get_or_create_collection(
            name="meeting_chunks",
            metadata={"description": "Meeting transcript chunks for RAG"}
        )
        
        # Ollama client for chat
        self.llm_model = llm_model
        self.ollama_client = ollama.Client(host=ollama_host)
    
    def _chunk_text(self, text: str, chunk_size: int = 400, overlap: int = 50) -> List[str]:
        """
        Split text into overlapping chunks (optimized chunk size).
        
        Args:
            text: The text to chunk
            chunk_size: Maximum characters per chunk (reduced for faster embedding)
            overlap: Characters to overlap between chunks
            
        Returns:
            List of text chunks
        """
        # Simple sentence-aware chunking
        sentences = re.split(r'(?<=[.!?])\s+', text)
        
        chunks = []
        current_chunk = ""
        
        for sentence in sentences:
            if len(current_chunk) + len(sentence) <= chunk_size:
                current_chunk += sentence + " "
            else:
                if current_chunk:
                    chunks.append(current_chunk.strip())
                current_chunk = sentence + " "
        
        # Add the last chunk
        if current_chunk:
            chunks.append(current_chunk.strip())
        
        return chunks
    
    def ingest_meeting(self, text: str, meeting_id: int, meeting_title: str = "") -> None:
        """
        Chunk and ingest meeting text into ChromaDB.
        
        Args:
            text: The meeting transcript/summary to ingest
            meeting_id: The meeting ID from the database
            meeting_title: Optional title for metadata
        """
        if not text or not text.strip():
            return
        
        # Chunk the text
        chunks = self._chunk_text(text)
        
        # Generate embeddings with batch processing for speed
        embeddings = self.embedding_model.encode(
            chunks,
            batch_size=32,  # Process multiple chunks at once
            show_progress_bar=False
        ).tolist()
        
        # Prepare metadata
        metadatas = [
            {
                "meeting_id": meeting_id,
                "meeting_title": meeting_title,
                "chunk_index": i
            }
            for i in range(len(chunks))
        ]
        
        # Generate unique IDs
        ids = [f"meeting_{meeting_id}_chunk_{i}" for i in range(len(chunks))]
        
        # Add to ChromaDB
        self.collection.add(
            embeddings=embeddings,
            documents=chunks,
            metadatas=metadatas,
            ids=ids
        )
    
    def delete_meeting(self, meeting_id: int) -> None:
        """
        Delete all chunks for a specific meeting.
        
        Args:
            meeting_id: The meeting ID to delete
        """
        # Delete all documents with the matching meeting_id
        try:
            self.collection.delete(
                where={"meeting_id": meeting_id}
            )
        except Exception as e:
            print(f"Error deleting meeting chunks: {e}")
    
    def query_chat(self, user_question: str, top_k: int = 3) -> str:
        """
        Answer a question based on meeting context using RAG (optimized).
        
        Args:
            user_question: The user's question
            top_k: Number of relevant chunks to retrieve (reduced from 5 to 3)
            
        Returns:
            AI-generated answer based on meeting context
        """
        # Generate embedding for the question
        question_embedding = self.embedding_model.encode(
            [user_question],
            show_progress_bar=False
        ).tolist()[0]
        
        # Search ChromaDB for relevant chunks
        results = self.collection.query(
            query_embeddings=[question_embedding],
            n_results=top_k
        )
        
        # Extract documents and metadata
        if not results['documents'] or not results['documents'][0]:
            return "I don't have any meeting information to answer that question. Please create and save some meetings first."
        
        # Build context from retrieved chunks
        chunks = results['documents'][0]
        metadatas = results['metadatas'][0]
        
        # Format context with meeting titles (more concise)
        context_parts = []
        for chunk, metadata in zip(chunks, metadatas):
            meeting_title = metadata.get('meeting_title', 'Untitled')
            context_parts.append(f"[{meeting_title}]: {chunk}")
        
        context = "\n\n".join(context_parts)
        
        # Build optimized prompt (shorter for faster response)
        prompt = f"""Answer based ONLY on this context:

{context}

Question: {user_question}

Provide a clear, concise answer. If the context doesn't help, say so."""

        try:
            # Generate response using Ollama with optimizations
            response = self.ollama_client.generate(
                model=self.llm_model,
                prompt=prompt,
                keep_alive=-1,  # Keep model in VRAM for instant responses
                options={
                    "temperature": 0.3,  # Lower temperature for faster, focused responses
                    "num_predict": 300,   # Limit tokens for speed
                }
            )
            
            return response['response'].strip()
            
        except Exception as e:
            return f"Error generating response: {str(e)}"
