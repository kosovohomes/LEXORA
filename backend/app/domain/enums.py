"""Legal-data domain vocabularies.

Every value stored in legal-data status columns MUST come from these registries.
The vocabularies are deliberately plain strings in the database (not PostgreSQL
enum types) so that jurisdiction-specific extensions can be added by migration
without destructive enum alterations. Application code must only use the
constants below.

Policy alignment: docs/LEGAL_DATA_POLICY.md ("Verification states", "Legal status").
"""

from enum import StrEnum


class VerificationStatus(StrEnum):
    """Document verification lifecycle (docs/LEGAL_DATA_POLICY.md).

    A document is NEVER treated as legally authoritative unless its
    verification_status is one of the *_VERIFIED / REVIEWED / PUBLISHED states.
    """

    DISCOVERED = "discovered"
    RETRIEVED = "retrieved"
    PARSED = "parsed"
    OFFICIAL_SOURCE_VERIFIED = "official_source_verified"
    CONTENT_REVIEWED = "content_reviewed"
    PUBLISHED = "published"
    DISPUTED_OR_UNCERTAIN = "disputed_or_uncertain"
    WITHDRAWN = "withdrawn"


class LegalStatus(StrEnum):
    """Temporal legal status. Default is UNKNOWN.

    CRITICAL RULE (AGENTS.md): never infer "in_force" from the absence of a
    repeal notice. `in_force` may only be set from authoritative evidence with
    a documented verification process, outside this milestone's scope.
    """

    UNKNOWN = "unknown"
    IN_FORCE = "in_force"
    AMENDED = "amended"
    REPEALED = "repealed"
    PARTIALLY_REPEALED = "partially_repealed"
    REVOKED = "revoked"
    EXPIRED = "expired"
    UNCERTAIN = "uncertain"


class PipelineStatus(StrEnum):
    """Ingestion pipeline state of a legal document (denormalized for queries).

    registered -> awaiting_file -> processing -> processed
    Any terminal failure maps to extraction_failed / requires_ocr /
    requires_review / error. States are never set implicitly for legal claims;
    they describe processing progress only.
    """

    REGISTERED = "registered"
    AWAITING_FILE = "awaiting_file"
    PROCESSING = "processing"
    PROCESSED = "processed"
    EXTRACTION_FAILED = "extraction_failed"
    REQUIRES_OCR = "requires_ocr"
    REQUIRES_REVIEW = "requires_review"
    ERROR = "error"


class LegalDocumentType(StrEnum):
    """Jurisdiction-independent instrument types (extensible per country)."""

    CONSTITUTION = "constitution"
    LAW = "law"
    PROVISIONAL_LAW = "provisional_law"
    REGULATION = "regulation"
    INSTRUCTION = "instruction"
    DECISION = "decision"
    CIRCULAR = "circular"
    GOVERNMENT_RESOLUTION = "government_resolution"
    GAZETTE_ISSUE = "gazette_issue"
    COURT_JUDGMENT = "court_judgment"
    TREATY = "treaty"
    OTHER = "other"


class FileRole(StrEnum):
    """Role of a stored physical file relative to its legal document."""

    ORIGINAL = "original"
    SUPPLEMENTARY = "supplementary"


class StorageBackend(StrEnum):
    LOCAL = "local"


class RenditionType(StrEnum):
    """Logical rendition of a document's content (document_versions).

    An amendment is a SEPARATE legal document (another row in legal_documents),
    never an in-place overwrite of a version. Consolidations are renditions
    that must always be traceable to their source basis.
    """

    AS_PUBLISHED = "as_published"
    CONSOLIDATED = "consolidated"
    TRANSLATION = "translation"
    UNOFFICIAL_REPRINT = "unofficial_reprint"


class VersionVerificationStatus(StrEnum):
    """Version-level verification. The pipeline cannot verify legal text.

    `human_reviewed` may only be set by an explicit human action (admin
    workflow, later milestone) - never automatically.
    """

    UNVERIFIED = "unverified"
    HUMAN_REVIEWED = "human_reviewed"
    DISPUTED = "disputed"


class ExtractionMethod(StrEnum):
    UNKNOWN = "unknown"  # extraction failed before a method could be selected
    PYMUPDF_TEXT = "pymupdf_text"
    HTML_PARSER = "html_parser"
    OCR = "ocr"
    MANUAL = "manual"


class ExtractionStatus(StrEnum):
    SUCCEEDED = "succeeded"
    PARTIAL = "partial"
    FAILED = "failed"
    REQUIRES_OCR = "requires_ocr"


class SegmentType(StrEnum):
    DOCUMENT = "document"
    CHAPTER = "chapter"
    SECTION = "section"
    SUBSECTION = "subsection"
    ARTICLE = "article"
    PARAGRAPH = "paragraph"
    CLAUSE = "clause"
    SCHEDULE = "schedule"
    OTHER = "other"


class JobType(StrEnum):
    REGISTER = "register"
    RECEIVE_FILE = "receive_file"
    EXTRACT = "extract"
    OCR = "ocr"
    NORMALIZE = "normalize"
    SEGMENT = "segment"
    PIPELINE = "pipeline"


class JobStatus(StrEnum):
    PENDING = "pending"
    RUNNING = "running"
    SUCCEEDED = "succeeded"
    FAILED = "failed"
    REQUIRES_OCR = "requires_ocr"
    REQUIRES_REVIEW = "requires_review"
    CANCELLED = "cancelled"


class SourceType(StrEnum):
    OFFICIAL_GAZETTE = "official_gazette"
    MINISTRY = "ministry"
    COURT = "court"
    REGULATOR = "regulator"
    LEGISLATURE = "legislature"
    OTHER = "other"


class TermsReviewStatus(StrEnum):
    """Rights-review gate for a source (docs/LEGAL_DATA_POLICY.md).

    No connector may collect material from a source unless
    terms_review_status is approved / approved_with_conditions AND
    is_connection_approved is true (explicit human approval).
    """

    NOT_REVIEWED = "not_reviewed"
    UNDER_REVIEW = "under_review"
    APPROVED = "approved"
    APPROVED_WITH_CONDITIONS = "approved_with_conditions"
    DENIED = "denied"


class SourceHealthStatus(StrEnum):
    UNKNOWN = "unknown"
    HEALTHY = "healthy"
    DEGRADED = "degraded"
    FAILING = "failing"


class ProcessingStage(StrEnum):
    """Pipeline stage identifiers for jobs and errors."""

    REGISTRATION = "registration"
    RECEPTION = "reception"
    VALIDATION = "validation"
    CHECKSUM = "checksum"
    STORAGE = "storage"
    EXTRACTION = "extraction"
    OCR = "ocr"
    NORMALIZATION = "normalization"
    SEGMENTATION = "segmentation"


# Stable machine-readable error codes for document_processing_errors.
class ErrorCode(StrEnum):
    DOCUMENT_NOT_FOUND = "DOCUMENT_NOT_FOUND"
    FILE_EMPTY = "FILE_EMPTY"
    FILE_TOO_LARGE = "FILE_TOO_LARGE"
    UNSUPPORTED_FILE_TYPE = "UNSUPPORTED_FILE_TYPE"
    DUPLICATE_FILE = "DUPLICATE_FILE"
    INVALID_PDF = "INVALID_PDF"
    EXTRACTION_FAILED = "EXTRACTION_FAILED"
    OCR_REQUIRED = "OCR_REQUIRED"
    OCR_UNAVAILABLE = "OCR_UNAVAILABLE"
    STORAGE_WRITE_FAILED = "STORAGE_WRITE_FAILED"
    NORMALIZATION_FAILED = "NORMALIZATION_FAILED"
    SEGMENTATION_FAILED = "SEGMENTATION_FAILED"
    SEGMENTATION_LOW_CONFIDENCE = "SEGMENTATION_LOW_CONFIDENCE"
    INVALID_METADATA = "INVALID_METADATA"
    STORAGE_READ_FAILED = "STORAGE_READ_FAILED"

    # Authentication / authorization (Milestone 3.1.1). These are HTTP-level
    # error codes; they live in the same registry so every API error keeps a
    # stable machine-readable identifier.
    UNAUTHORIZED = "UNAUTHORIZED"
    FORBIDDEN = "FORBIDDEN"
    AUTH_NOT_CONFIGURED = "AUTH_NOT_CONFIGURED"
