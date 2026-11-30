from __future__ import annotations

import asyncio
import os
import re
import uuid
from pathlib import Path
from typing import Optional

import structlog
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.config import settings
from app.models.document import Document, DocumentChunk, DocumentStatus

log = structlog.get_logger()

UPLOAD_DIR = Path("/tmp/voxlead_uploads")
INJECTION_PATTERNS = re.compile(
    r"(ignore\s+(all\s+)?(previous|prior|above)\s+instructions?|"
    r"forget\s+(everything|all|previous)|"
    r"disregard\s+(all\s+)?(previous|prior)|"
    r"^(system|assistant|human|user)\s*:|"
    r"<\||\|>|"
    r"you\s+are\s+now\s+a\s+different)",
    re.IGNORECASE | re.MULTILINE,
)


class RAGService:
    def __init__(self):
        self._chroma_client = None
        self._openai_client = None

    def _get_chroma(self):
        if self._chroma_client is None:
            import chromadb
            self._chroma_client = chromadb.HttpClient(
                host=settings.CHROMA_HOST, port=settings.CHROMA_PORT
            )
        return self._chroma_client

    def _get_openai(self):
        if self._openai_client is None:
            import openai
            self._openai_client = openai.AsyncOpenAI(api_key=settings.OPENAI_API_KEY)
        return self._openai_client

    def collection_name(self, org_id: str) -> str:
        return f"org_{str(org_id).replace('-', '_')}"

    def _get_or_create_collection(self, org_id: str):
        client = self._get_chroma()
        return client.get_or_create_collection(
            name=self.collection_name(org_id),
            metadata={"hnsw:space": "cosine"},
        )

    # ── Text extraction ───────────────────────────────────────────────────

    async def extract_text_from_pdf(self, file_path: str) -> str:
        from pypdf import PdfReader
        loop = asyncio.get_event_loop()
        def _read():
            reader = PdfReader(file_path)
            parts = []
            for page in reader.pages:
                text = page.extract_text() or ""
                parts.append(text)
            return "\n".join(parts)
        return await loop.run_in_executor(None, _read)

    async def extract_text_from_txt(self, file_path: str) -> str:
        loop = asyncio.get_event_loop()
        def _read():
            for enc in ("utf-8-sig", "utf-8", "latin-1"):
                try:
                    return Path(file_path).read_text(encoding=enc)
                except UnicodeDecodeError:
                    continue
            return Path(file_path).read_bytes().decode("utf-8", errors="replace")
        return await loop.run_in_executor(None, _read)

    # ── Text cleaning ────────────────────────────────────────────────────

    def clean_text(self, text: str) -> str:
        # Remove control characters except newlines/tabs
        text = re.sub(r"[\x00-\x08\x0b\x0c\x0e-\x1f\x7f]", "", text)
        # Detect and strip injection patterns
        matches = list(INJECTION_PATTERNS.finditer(text))
        if matches:
            log.warning("injection_patterns_detected", count=len(matches))
            text = INJECTION_PATTERNS.sub("[REMOVED]", text)
        # Normalize whitespace
        text = re.sub(r"\n{3,}", "\n\n", text)
        text = re.sub(r"[ \t]+", " ", text)
        return text.strip()

    # ── Chunking ─────────────────────────────────────────────────────────

    def split_into_chunks(self, text: str, chunk_size: int = 1000, overlap: int = 200) -> list[str]:
        paragraphs = [p.strip() for p in re.split(r"\n\n+", text) if p.strip()]
        chunks = []
        current = ""
        for para in paragraphs:
            if len(current) + len(para) + 2 <= chunk_size:
                current = (current + "\n\n" + para).strip() if current else para
            else:
                if current:
                    chunks.append(current)
                if len(para) <= chunk_size:
                    current = para
                else:
                    # Split long paragraph by sentences
                    sentences = re.split(r"(?<=[.!?])\s+", para)
                    buf = ""
                    for sent in sentences:
                        if len(buf) + len(sent) + 1 <= chunk_size:
                            buf = (buf + " " + sent).strip()
                        else:
                            if buf:
                                chunks.append(buf)
                            buf = sent
                    current = buf
        if current:
            chunks.append(current)

        # Add overlap between consecutive chunks
        if overlap > 0 and len(chunks) > 1:
            overlapped = [chunks[0]]
            for i in range(1, len(chunks)):
                prev_tail = chunks[i - 1][-overlap:]
                overlapped.append((prev_tail + " " + chunks[i]).strip())
            return overlapped
        return chunks

    # ── Embeddings ───────────────────────────────────────────────────────

    async def generate_embeddings(self, texts: list[str]) -> list[list[float]]:
        client = self._get_openai()
        all_embeddings = []
        batch_size = 100
        for i in range(0, len(texts), batch_size):
            batch = texts[i : i + batch_size]
            response = await client.embeddings.create(
                model=settings.OPENAI_EMBEDDING_MODEL,
                input=batch,
            )
            all_embeddings.extend([item.embedding for item in response.data])
        return all_embeddings

    # ── Full document processing pipeline ────────────────────────────────

    async def process_document(
        self,
        db: AsyncSession,
        document_id: uuid.UUID,
        org_id: uuid.UUID,
        file_path: str,
        file_type: str,
    ) -> None:
        log.info("rag_processing_start", document_id=str(document_id))
        try:
            # 1. Extract
            if file_type == "application/pdf" or file_path.endswith(".pdf"):
                raw_text = await self.extract_text_from_pdf(file_path)
            else:
                raw_text = await self.extract_text_from_txt(file_path)

            if not raw_text.strip():
                raise ValueError("Document contains no extractable text")

            # 2. Clean
            clean = self.clean_text(raw_text)

            # 3. Chunk
            chunks = self.split_into_chunks(clean)
            if not chunks:
                raise ValueError("No chunks generated from document")

            # 4. Embed
            if not settings.OPENAI_API_KEY:
                raise ValueError("OPENAI_API_KEY not configured")
            embeddings = await self.generate_embeddings(chunks)

            # 5. Store in ChromaDB
            collection = self._get_or_create_collection(str(org_id))
            ids = [f"{document_id}_{i}" for i in range(len(chunks))]
            metadatas = [
                {"org_id": str(org_id), "document_id": str(document_id), "chunk_index": i}
                for i in range(len(chunks))
            ]
            collection.add(ids=ids, embeddings=embeddings, documents=chunks, metadatas=metadatas)

            # 6. Store chunks in DB
            result = await db.execute(select(Document).where(Document.id == document_id))
            doc = result.scalar_one()
            for i, (chunk_text, chroma_id) in enumerate(zip(chunks, ids)):
                chunk = DocumentChunk(
                    document_id=document_id,
                    organization_id=org_id,
                    content=chunk_text,
                    chunk_index=i,
                    chroma_id=chroma_id,
                )
                db.add(chunk)

            doc.status = DocumentStatus.active
            doc.chunk_count = len(chunks)
            await db.commit()
            log.info("rag_processing_complete", document_id=str(document_id), chunks=len(chunks))

        except Exception as exc:
            log.error("rag_processing_failed", document_id=str(document_id), error=str(exc))
            try:
                result = await db.execute(select(Document).where(Document.id == document_id))
                doc = result.scalar_one_or_none()
                if doc:
                    doc.status = DocumentStatus.failed
                    doc.error_message = str(exc)[:500]
                    await db.commit()
            except Exception:
                pass

    # ── Retrieval ────────────────────────────────────────────────────────

    async def retrieve_relevant_chunks(
        self, org_id: str, query: str, top_k: int = 5
    ) -> list[dict]:
        if not settings.OPENAI_API_KEY:
            return []
        try:
            embeddings = await self.generate_embeddings([query])
            collection = self._get_or_create_collection(org_id)
            results = collection.query(
                query_embeddings=[embeddings[0]],
                n_results=top_k,
                where={"org_id": str(org_id)},
                include=["documents", "metadatas", "distances"],
            )
            chunks = []
            docs = results.get("documents", [[]])[0]
            metas = results.get("metadatas", [[]])[0]
            distances = results.get("distances", [[]])[0]
            for doc, meta, dist in zip(docs, metas, distances):
                if dist < 1.0:  # cosine distance threshold
                    chunks.append({
                        "content": doc,
                        "document_id": meta.get("document_id", ""),
                        "chunk_index": meta.get("chunk_index", 0),
                        "distance": dist,
                    })
            return chunks
        except Exception as exc:
            log.error("rag_retrieval_failed", error=str(exc))
            return []

    async def generate_answer(self, query: str, chunks: list[dict], org_id: str) -> dict:
        if not chunks:
            return {
                "answer": "I don't have information about that in my knowledge base.",
                "sources": [],
                "confidence": 0.0,
            }

        context = "\n\n---\n\n".join(
            f"[Source {i+1}] {c['content']}" for i, c in enumerate(chunks)
        )
        system_prompt = (
            "You are a helpful sales assistant. Answer the user's question based ONLY on the provided context below. "
            "If the answer is not clearly present in the context, say exactly: "
            "'I don't have that information in my knowledge base.' "
            "NEVER invent prices, policies, product details, or any factual claims. "
            "Be concise and professional."
        )
        user_message = f"Context:\n{context}\n\nQuestion: {query}"

        client = self._get_openai()
        response = await client.chat.completions.create(
            model=settings.OPENAI_MODEL,
            messages=[
                {"role": "system", "content": system_prompt},
                {"role": "user", "content": user_message},
            ],
            temperature=0.1,
            max_tokens=500,
        )
        answer = response.choices[0].message.content.strip()

        avg_distance = sum(c["distance"] for c in chunks) / len(chunks) if chunks else 1.0
        confidence = round(max(0.0, 1.0 - avg_distance), 2)

        sources = [
            {
                "document_id": c["document_id"],
                "chunk_index": c["chunk_index"],
                "content_preview": c["content"][:200] + "..." if len(c["content"]) > 200 else c["content"],
            }
            for c in chunks
        ]

        return {"answer": answer, "sources": sources, "confidence": confidence}

    async def search_for_vapi_tool(self, org_id: str, query: str) -> str:
        chunks = await self.retrieve_relevant_chunks(org_id, query, top_k=3)
        if not chunks:
            return "No relevant information found in the knowledge base."
        result = await self.generate_answer(query, chunks, org_id)
        return result["answer"]

    async def delete_document_chunks(self, org_id: str, document_id: str) -> None:
        try:
            collection = self._get_or_create_collection(org_id)
            # ChromaDB: delete by where filter
            collection.delete(where={"document_id": document_id})
        except Exception as exc:
            log.error("chroma_delete_failed", error=str(exc))


rag_service = RAGService()
