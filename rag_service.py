"""RAG service for chat functionality using ChromaDB and local embeddings."""

import chromadb
from chromadb.config import Settings
from sentence_transformers import SentenceTransformer
import ollama
from typing import List, Dict
import re


class RAGService:
    """Service for ingesting and querying meeting data using RAG."""
    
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
        # Initialize embedding model
        self.embedding_model = SentenceTransformer(embedding_model)
        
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
    
    def _chunk_text(self, text: str, chunk_size: int = 500, overlap: int = 50) -> List[str]:
        """
        Split text into overlapping chunks.
        
        Args:
            text: The text to chunk
            chunk_size: Maximum characters per chunk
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
        
        # Generate embeddings
        embeddings = self.embedding_model.encode(chunks).tolist()
        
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
    
    def query_chat(self, user_question: str, top_k: int = 5) -> str:
        """
        Answer a question based on meeting context using RAG.
        
        Args:
            user_question: The user's question
            top_k: Number of relevant chunks to retrieve
            
        Returns:
            AI-generated answer based on meeting context
        """
        # Generate embedding for the question
        question_embedding = self.embedding_model.encode([user_question]).tolist()[0]
        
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
        
        # Format context with meeting titles
        context_parts = []
        for chunk, metadata in zip(chunks, metadatas):
            meeting_title = metadata.get('meeting_title', 'Untitled')
            context_parts.append(f"[From: {meeting_title}]\n{chunk}")
        
        context = "\n\n---\n\n".join(context_parts)
        
        # Build prompt
        prompt = f"""You are a helpful assistant answering questions based ONLY on the provided meeting context.

Context from meetings:
{context}

User Question: {user_question}

Please provide a clear, concise answer based only on the information in the meeting context above. If the context doesn't contain relevant information to answer the question, say so."""

        try:
            # Generate response using Ollama
            response = self.ollama_client.generate(
                model=self.llm_model,
                prompt=prompt
            )
            
            return response['response'].strip()
            
        except Exception as e:
            return f"Error generating response: {str(e)}"
