"""Knowledge base API routes with semantic RAG & pgvector retrieval."""
import logging
from fastapi import APIRouter, Depends, HTTPException, UploadFile, File, status
from sqlalchemy import select, func
from sqlalchemy.ext.asyncio import AsyncSession

from app.database import get_db, VectorType
from app.models import (
    KnowledgeDocument, KnowledgeChunk, DocumentStatus, Membership, UsageRecord,
)
from app.schemas import (
    KnowledgeDocumentResponse, KnowledgeSearchRequest, KnowledgeSearchResult,
)
from app.dependencies import get_org_membership, require_developer
from app.services.embedding_service import generate_embeddings, generate_embedding
from app.services.rate_limiter import rate_limit

logger = logging.getLogger("agentops.knowledge")
router = APIRouter(prefix="/api/orgs/{org_id}/knowledge", tags=["Knowledge Base"])

MAX_FILE_SIZE = 10 * 1024 * 1024  # 10 MB
ALLOWED_TYPES = {".txt", ".md", ".csv", ".json"}


def chunk_text(text: str, chunk_size: int = 500, overlap: int = 50) -> list[str]:
    """Split text into overlapping chunks."""
    chunks = []
    start = 0
    while start < len(text):
        end = start + chunk_size
        chunk = text[start:end]
        if chunk.strip():
            chunks.append(chunk.strip())
        start = end - overlap
    return chunks


@router.post("/documents", response_model=KnowledgeDocumentResponse, status_code=status.HTTP_201_CREATED)
async def upload_document(
    org_id: str,
    file: UploadFile = File(...),
    membership: Membership = Depends(require_developer),
    db: AsyncSession = Depends(get_db),
    _limiter: None = Depends(rate_limit(max_requests=20, window_seconds=60, scope="org")),
):
    """Upload and index a document."""
    # Validate file
    if not file.filename:
        raise HTTPException(status_code=400, detail="No filename provided")

    ext = "." + file.filename.rsplit(".", 1)[-1].lower() if "." in file.filename else ""
    if ext not in ALLOWED_TYPES:
        raise HTTPException(
            status_code=400,
            detail=f"Unsupported file type. Allowed: {', '.join(ALLOWED_TYPES)}",
        )

    content_bytes = await file.read()
    if len(content_bytes) > MAX_FILE_SIZE:
        raise HTTPException(status_code=400, detail="File too large (max 10 MB)")

    text_content = content_bytes.decode("utf-8", errors="replace")

    # Create document record
    doc = KnowledgeDocument(
        org_id=org_id,
        filename=file.filename,
        content_type=file.content_type or "text/plain",
        file_size=len(content_bytes),
        content=text_content,
        status=DocumentStatus.PROCESSING,
    )
    db.add(doc)
    await db.flush()

    # Chunk text
    chunks = chunk_text(text_content)
    chunk_embeddings = []
    if chunks:
        try:
            chunk_embeddings = await generate_embeddings(chunks)
            # Record embedding usage
            usage = UsageRecord(
                org_id=org_id,
                record_type="embedding",
                model_name="gemini-embedding-001",
                tokens_in=sum(len(c.split()) for c in chunks),
                tokens_out=0,
                estimated_cost=round(len(chunks) * 0.00005, 6),
            )
            db.add(usage)
        except Exception as exc:
            logger.warning("Embedding generation error: %s; saving chunks without vectors", exc)
            chunk_embeddings = [None] * len(chunks)

    # Store chunks with 768-dim vector embeddings
    for idx, chunk_text_content in enumerate(chunks):
        emb = chunk_embeddings[idx] if idx < len(chunk_embeddings) else None
        chunk = KnowledgeChunk(
            document_id=doc.id,
            org_id=org_id,
            content=chunk_text_content,
            embedding=emb,
            chunk_index=idx,
            metadata_={"filename": file.filename, "chunk_index": idx},
        )
        db.add(chunk)

    doc.chunk_count = len(chunks)
    doc.status = DocumentStatus.INDEXED
    await db.commit()
    await db.refresh(doc)

    return KnowledgeDocumentResponse.model_validate(doc)


@router.get("/documents", response_model=list[KnowledgeDocumentResponse])
async def list_documents(
    org_id: str,
    membership: Membership = Depends(get_org_membership),
    db: AsyncSession = Depends(get_db),
):
    """List documents in the knowledge base."""
    result = await db.execute(
        select(KnowledgeDocument)
        .where(KnowledgeDocument.org_id == org_id)
        .order_by(KnowledgeDocument.created_at.desc())
    )
    return [KnowledgeDocumentResponse.model_validate(d) for d in result.scalars().all()]


@router.delete("/documents/{doc_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_document(
    org_id: str,
    doc_id: str,
    membership: Membership = Depends(require_developer),
    db: AsyncSession = Depends(get_db),
):
    """Delete a document and its chunks."""
    result = await db.execute(
        select(KnowledgeDocument).where(
            KnowledgeDocument.id == doc_id,
            KnowledgeDocument.org_id == org_id,
        )
    )
    doc = result.scalar_one_or_none()
    if not doc:
        raise HTTPException(status_code=404, detail="Document not found")

    await db.delete(doc)
    await db.commit()


@router.post("/search", response_model=list[KnowledgeSearchResult])
async def search_knowledge(
    org_id: str,
    req: KnowledgeSearchRequest,
    membership: Membership = Depends(get_org_membership),
    db: AsyncSession = Depends(get_db),
):
    """Search knowledge base with hybrid semantic vector similarity & keyword retrieval."""
    results_map: dict[str, KnowledgeSearchResult] = {}

    # 1. Semantic Vector Search via pgvector (<=> cosine distance)
    if req.mode in ("semantic", "hybrid"):
        try:
            query_emb = await generate_embedding(req.query)
            query_vec_str = '[' + ','.join(str(float(x)) for x in query_emb) + ']'
            dist = KnowledgeChunk.embedding.op('<=>')(func.cast(query_vec_str, VectorType(768)))
            similarity = (1.0 - dist).label("score")

            vec_stmt = (
                select(KnowledgeChunk, KnowledgeDocument.filename, similarity)
                .join(KnowledgeDocument, KnowledgeDocument.id == KnowledgeChunk.document_id)
                .where(
                    KnowledgeChunk.org_id == org_id,
                    KnowledgeChunk.embedding.is_not(None),
                )
                .order_by(dist.asc())
                .limit(req.top_k)
            )
            v_rows = (await db.execute(vec_stmt)).all()
            for chunk, filename, score in v_rows:
                # Cosine similarity score bounded to [-1.0, 1.0]
                norm_score = float(score) if score is not None else 0.0
                results_map[chunk.id] = KnowledgeSearchResult(
                    chunk_content=chunk.content,
                    document_filename=filename,
                    document_id=chunk.document_id,
                    chunk_index=chunk.chunk_index,
                    score=round(norm_score, 4),
                    org_id=chunk.org_id,
                    search_mode="semantic",
                )
        except Exception as exc:
            logger.warning("Vector search error in knowledge search: %s", exc)

    # 2. Keyword Search (ILIKE) for exact term matching
    if req.mode in ("keyword", "hybrid") or not results_map:
        kw_stmt = (
            select(KnowledgeChunk, KnowledgeDocument.filename)
            .join(KnowledgeDocument, KnowledgeDocument.id == KnowledgeChunk.document_id)
            .where(
                KnowledgeChunk.org_id == org_id,
                KnowledgeChunk.content.ilike(f"%{req.query}%"),
            )
            .limit(req.top_k)
        )
        kw_rows = (await db.execute(kw_stmt)).all()
        for chunk, filename in kw_rows:
            if chunk.id in results_map:
                # Boost score when both semantic & keyword match
                curr = results_map[chunk.id]
                curr.score = min(1.0, round((curr.score or 0.5) + 0.15, 4))
                curr.search_mode = "hybrid"
            else:
                results_map[chunk.id] = KnowledgeSearchResult(
                    chunk_content=chunk.content,
                    document_filename=filename,
                    document_id=chunk.document_id,
                    chunk_index=chunk.chunk_index,
                    score=1.0,
                    org_id=chunk.org_id,
                    search_mode="keyword",
                )

    # Sort descending by score and return top_k
    sorted_results = sorted(results_map.values(), key=lambda r: (r.score or 0.0), reverse=True)
    return sorted_results[:req.top_k]
