"""Internal document-ingestion API (Milestone 3.1, hardened in 3.1.1).

Scope boundaries honored here:
- No public legal-search or AI-answer endpoints exist yet.
- No endpoint connects to any external website or scrapes anything.
- Every response carrying content exposes verification_status/pipeline_status;
  content is never presented as legally authoritative (that requires the
  policy verification workflow, which is a later milestone).
- Every ingestion endpoint requires authentication and a role-appropriate
  permission (see app/auth/api_keys.py). No anonymous access.
- Error responses never disclose internal filesystem paths or secrets;
  full exceptions are logged server-side only.
"""

import logging
from datetime import datetime
from uuid import UUID

from fastapi import APIRouter, Depends, File, Form, HTTPException, Query, Response, UploadFile, status
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.api.deps import get_db, get_pipeline, require_permission
from app.auth.api_keys import Permission, Principal
from app.domain.enums import (
    ErrorCode,
    FileRole,
    PipelineStatus,
)
from app.ingestion.pipeline import IngestionError, IngestionPipeline
from app.models.document import (
    DocumentExtraction,
    DocumentFile,
    DocumentNormalization,
    DocumentSegment,
    LegalDocument,
)
from app.models.processing import DocumentProcessingError, DocumentProcessingJob
from app.schemas.ingestion import (
    DocumentFileOut,
    DocumentStatusResponse,
    ExtractionOut,
    LegalDocumentOut,
    NormalizationDetailOut,
    NormalizationOut,
    ProcessingErrorOut,
    ProcessingJobOut,
    RegisterDocumentRequest,
    RegisterDocumentResponse,
    SegmentOut,
    UploadFileResponse,
)

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/ingestion", tags=["ingestion"])


def _ingestion_error_to_http(exc: IngestionError) -> HTTPException:
    return HTTPException(
        status_code=exc.status_code,
        detail={
            "error_code": exc.code,
            "message": exc.message,
            "detail": exc.detail,
        },
    )


@router.post(
    "/documents",
    response_model=RegisterDocumentResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Register a legal document (metadata only, no file)",
)
def register_document(
    payload: RegisterDocumentRequest,
    db: Session = Depends(get_db),
    pipeline: IngestionPipeline = Depends(get_pipeline),
    principal: Principal = Depends(require_permission(Permission.DOCUMENT_REGISTER)),
) -> RegisterDocumentResponse:
    try:
        document = pipeline.register_document(
            db,
            jurisdiction_id=payload.jurisdiction_id,
            source_id=payload.source_id,
            document_type=payload.document_type,
            title_ar=payload.title_ar,
            title_en=payload.title_en,
            document_number=payload.document_number,
            document_year=payload.document_year,
            issuing_authority=payload.issuing_authority,
            language=payload.language,
            notes=payload.notes,
        )
    except IngestionError as exc:
        raise _ingestion_error_to_http(exc) from exc
    return RegisterDocumentResponse(document=LegalDocumentOut.model_validate(document))


@router.post(
    "/documents/{document_id}/files",
    response_model=UploadFileResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Upload an original file for a document and run the pipeline",
)
async def upload_document_file(
    document_id: UUID,
    file: UploadFile = File(...),
    source_url: str | None = Form(default=None),
    retrieved_at: datetime | None = Form(default=None),
    file_role: str = Form(default=FileRole.ORIGINAL),
    db: Session = Depends(get_db),
    pipeline: IngestionPipeline = Depends(get_pipeline),
    principal: Principal = Depends(require_permission(Permission.DOCUMENT_UPLOAD)),
) -> UploadFileResponse:
    document = db.get(LegalDocument, document_id)
    if document is None:
        raise HTTPException(
            status_code=404,
            detail={"error_code": ErrorCode.DOCUMENT_NOT_FOUND, "message": "document not found"},
        )
    if file_role not in (FileRole.ORIGINAL, FileRole.SUPPLEMENTARY):
        raise HTTPException(
            status_code=400,
            detail={
                "error_code": ErrorCode.INVALID_METADATA,
                "message": f"invalid file_role {file_role!r}",
            },
        )
    data = await file.read()
    try:
        outcome = pipeline.receive_file(
            db,
            document,
            data=data,
            original_filename=file.filename,
            declared_mime_type=file.content_type,
            source_url=source_url,
            retrieved_at=retrieved_at,
            file_role=FileRole(file_role),
        )
    except IngestionError as exc:
        # MILESTONE 3.1.1 FIX (audit finding C1): the pipeline deliberately
        # leaves a consistent, persistable state in the session after a
        # failure - structured error rows, pipeline_status, DocumentFile and
        # DocumentExtraction rows. Raising HTTPException alone would let
        # get_db roll the ENTIRE transaction back (FastAPI >= 0.106 throws
        # the endpoint exception into the dependency generator), silently
        # destroying all error observability and orphaning the stored
        # object. Commit that state explicitly first; the subsequent
        # rollback in get_db then has nothing left to undo.
        try:
            db.commit()
        except Exception:
            logger.exception("could not persist processing failure state (document %s)", document_id)
            raise HTTPException(
                status_code=500,
                detail={
                    "error_code": ErrorCode.STORAGE_WRITE_FAILED,
                    "message": "processing failed and its failure state could not be persisted",
                },
            ) from exc
        raise _ingestion_error_to_http(exc) from exc

    normalization_out = None
    if outcome.normalization is not None:
        normalization_out = NormalizationOut.model_validate(outcome.normalization)
    return UploadFileResponse(
        document=LegalDocumentOut.model_validate(outcome.document),
        file=DocumentFileOut.model_validate(outcome.file),
        extraction=ExtractionOut.model_validate(outcome.extraction) if outcome.extraction else None,
        normalization=normalization_out,
        segment_count=outcome.segment_count,
        needs_review_segment_count=outcome.needs_review_count,
        processing_errors=[ProcessingErrorOut.model_validate(e) for e in outcome.errors],
    )


@router.get(
    "/documents",
    response_model=list[LegalDocumentOut],
    summary="List registered documents (filter by pipeline status / jurisdiction)",
)
def list_documents(
    limit: int = Query(default=50, ge=1, le=200),
    offset: int = Query(default=0, ge=0),
    pipeline_status: PipelineStatus | None = Query(default=None),
    jurisdiction_id: UUID | None = Query(default=None),
    db: Session = Depends(get_db),
    principal: Principal = Depends(require_permission(Permission.DOCUMENT_READ)),
) -> list[LegalDocumentOut]:
    stmt = select(LegalDocument).order_by(LegalDocument.created_at.desc()).limit(limit).offset(offset)
    if pipeline_status is not None:
        stmt = stmt.where(LegalDocument.pipeline_status == pipeline_status)
    if jurisdiction_id is not None:
        stmt = stmt.where(LegalDocument.jurisdiction_id == jurisdiction_id)
    documents = db.execute(stmt).scalars().all()
    # One grouped query for file counts (fixes the previous N+1 pattern).
    counts: dict[UUID, int] = {}
    if documents:
        counts = dict(
            db.execute(
                select(DocumentFile.legal_document_id, func.count())
                .where(DocumentFile.legal_document_id.in_([d.id for d in documents]))
                .group_by(DocumentFile.legal_document_id)
            ).all()
        )
    items = []
    for d in documents:
        out = LegalDocumentOut.model_validate(d)
        out.file_count = counts.get(d.id, 0)
        items.append(out)
    return items


@router.get(
    "/documents/{document_id}",
    response_model=DocumentStatusResponse,
    summary="Retrieve document metadata, files, processing jobs and errors",
)
def get_document_status(
    document_id: UUID,
    db: Session = Depends(get_db),
    principal: Principal = Depends(require_permission(Permission.DOCUMENT_READ)),
) -> DocumentStatusResponse:
    document = db.get(LegalDocument, document_id)
    if document is None:
        raise HTTPException(
            status_code=404,
            detail={"error_code": ErrorCode.DOCUMENT_NOT_FOUND, "message": "document not found"},
        )
    files = db.execute(
        select(DocumentFile).where(DocumentFile.legal_document_id == document_id)
    ).scalars().all()
    jobs = db.execute(
        select(DocumentProcessingJob)
        .where(DocumentProcessingJob.legal_document_id == document_id)
        .order_by(DocumentProcessingJob.created_at)
    ).scalars().all()
    errors = db.execute(
        select(DocumentProcessingError)
        .where(DocumentProcessingError.legal_document_id == document_id)
        .order_by(DocumentProcessingError.created_at)
    ).scalars().all()
    return DocumentStatusResponse(
        document=LegalDocumentOut.model_validate(document),
        files=[DocumentFileOut.model_validate(f) for f in files],
        jobs=[ProcessingJobOut.model_validate(j) for j in jobs],
        errors=[ProcessingErrorOut.model_validate(e) for e in errors],
    )


@router.get(
    "/documents/{document_id}/extractions",
    response_model=list[ExtractionOut],
    summary="List extractions for a document (metadata; text omitted)",
)
def list_document_extractions(
    document_id: UUID,
    include_text: bool = Query(default=False),
    db: Session = Depends(get_db),
    principal: Principal = Depends(require_permission(Permission.DOCUMENT_READ)),
) -> list[ExtractionOut]:
    document = db.get(LegalDocument, document_id)
    if document is None:
        raise HTTPException(
            status_code=404,
            detail={"error_code": ErrorCode.DOCUMENT_NOT_FOUND, "message": "document not found"},
        )
    rows = db.execute(
        select(DocumentExtraction)
        .join(DocumentFile, DocumentExtraction.document_file_id == DocumentFile.id)
        .where(DocumentFile.legal_document_id == document_id)
        .order_by(DocumentExtraction.created_at)
    ).scalars().all()
    out = []
    for r in rows:
        item = ExtractionOut.model_validate(r)
        if not include_text:
            item.text_original = None
        out.append(item)
    return out


@router.get(
    "/extractions/{extraction_id}",
    response_model=ExtractionOut,
    summary="Retrieve one extraction with its exact original text",
)
def get_extraction(
    extraction_id: UUID,
    include_text: bool = Query(default=True),
    db: Session = Depends(get_db),
    principal: Principal = Depends(require_permission(Permission.DOCUMENT_READ)),
) -> ExtractionOut:
    extraction = db.get(DocumentExtraction, extraction_id)
    if extraction is None:
        raise HTTPException(
            status_code=404,
            detail={"error_code": ErrorCode.DOCUMENT_NOT_FOUND, "message": "extraction not found"},
        )
    out = ExtractionOut.model_validate(extraction)
    if not include_text:
        out.text_original = None
    return out


@router.get(
    "/extractions/{extraction_id}/normalizations",
    response_model=list[NormalizationDetailOut],
    summary="Retrieve normalized text representations (separate from originals)",
)
def get_extraction_normalizations(
    extraction_id: UUID,
    db: Session = Depends(get_db),
    principal: Principal = Depends(require_permission(Permission.DOCUMENT_READ)),
) -> list[NormalizationDetailOut]:
    extraction = db.get(DocumentExtraction, extraction_id)
    if extraction is None:
        raise HTTPException(
            status_code=404,
            detail={"error_code": ErrorCode.DOCUMENT_NOT_FOUND, "message": "extraction not found"},
        )
    rows = db.execute(
        select(DocumentNormalization)
        .where(DocumentNormalization.document_extraction_id == extraction_id)
        .order_by(DocumentNormalization.created_at)
    ).scalars().all()
    return [NormalizationDetailOut.model_validate(r) for r in rows]


@router.get(
    "/extractions/{extraction_id}/segments",
    response_model=list[SegmentOut],
    summary="Retrieve structural segments (articles, sections, paragraphs)",
)
def get_extraction_segments(
    extraction_id: UUID,
    segment_type: str | None = Query(default=None),
    limit: int = Query(default=200, ge=1, le=1000),
    offset: int = Query(default=0, ge=0),
    include_text: bool = Query(default=True),
    db: Session = Depends(get_db),
    principal: Principal = Depends(require_permission(Permission.DOCUMENT_READ)),
) -> list[SegmentOut]:
    extraction = db.get(DocumentExtraction, extraction_id)
    if extraction is None:
        raise HTTPException(
            status_code=404,
            detail={"error_code": ErrorCode.DOCUMENT_NOT_FOUND, "message": "extraction not found"},
        )
    stmt = (
        select(DocumentSegment)
        .where(DocumentSegment.document_extraction_id == extraction_id)
        .order_by(DocumentSegment.ordinal)
        .limit(limit)
        .offset(offset)
    )
    if segment_type is not None:
        stmt = stmt.where(DocumentSegment.segment_type == segment_type)
    rows = db.execute(stmt).scalars().all()
    out = []
    for r in rows:
        item = SegmentOut.model_validate(r)
        if not include_text:
            item.text_original = None
        out.append(item)
    return out


@router.get(
    "/files/{file_id}",
    summary="Download the exact original file (checksum-verified)",
)
def download_file(
    file_id: UUID,
    db: Session = Depends(get_db),
    pipeline: IngestionPipeline = Depends(get_pipeline),
    principal: Principal = Depends(require_permission(Permission.DOCUMENT_READ)),
) -> Response:
    document_file = db.get(DocumentFile, file_id)
    if document_file is None:
        raise HTTPException(
            status_code=404,
            detail={"error_code": ErrorCode.DOCUMENT_NOT_FOUND, "message": "file not found"},
        )
    try:
        data = pipeline.storage.get_bytes(document_file.storage_key, verify_checksum=True)
    except Exception as exc:
        # MILESTONE 3.1.1 FIX (audit finding H2): the raw exception text may
        # contain absolute filesystem paths (e.g. OSError, IsADirectoryError).
        # Log the full exception server-side only; return a generic message.
        logger.warning(
            "stored object retrieval failed (file_id=%s, storage_key=%s): %r",
            file_id, document_file.storage_key, exc,
        )
        raise HTTPException(
            status_code=500,
            detail={
                "error_code": ErrorCode.STORAGE_READ_FAILED,
                "message": "stored object could not be retrieved or verified; "
                "the incident has been logged for operators",
            },
        ) from exc
    return Response(
        content=data,
        media_type=document_file.mime_type_detected,
        headers={
            "X-Checksum-SHA256": document_file.sha256_hex,
            "X-Storage-Key": document_file.storage_key,
            "Content-Disposition": f'attachment; filename="{document_file.id}"',
        },
    )
