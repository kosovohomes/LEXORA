"""API endpoint tests: register, upload, retrieve, download, error paths."""

import hashlib

import pytest

from tests.synthetic.make_docs import (
    make_fake_pdf_bytes,
    make_garbage_bytes,
    make_pdf_arabic_bytes,
    make_pdf_en_bytes,
    make_scanned_pdf_bytes,
)


@pytest.fixture()
def registered(client, db_session, jurisdiction_and_source):
    jurisdiction, source = jurisdiction_and_source
    response = client.post(
        "/v1/ingestion/documents",
        json={
            "jurisdiction_id": str(jurisdiction.id),
            "source_id": str(source.id),
            "document_type": "law",
            "title_en": "API Test Law (synthetic)",
            "title_ar": "نظام اختبار واجهة",
            "document_number": "15",
            "document_year": 2020,
        },
    )
    assert response.status_code == 201, response.text
    return response.json()["document"]


@pytest.fixture()
def processed(client, registered):
    """A document with a processed synthetic English PDF."""
    response = client.post(
        f"/v1/ingestion/documents/{registered['id']}/files",
        files={"file": ("doc.pdf", make_pdf_en_bytes(), "application/pdf")},
    )
    assert response.status_code == 201
    return response.json()


class TestRegistrationEndpoint:
    def test_register_returns_metadata_and_defaults(self, client, registered):
        assert registered["pipeline_status"] == "registered"
        assert registered["verification_status"] == "discovered"
        assert registered["legal_status"] == "unknown"
        assert registered["publication_date"] is None
        assert registered["document_number"] == "15"

    def test_register_missing_title_400(self, client, jurisdiction_and_source):
        jurisdiction, source = jurisdiction_and_source
        response = client.post(
            "/v1/ingestion/documents",
            json={
                "jurisdiction_id": str(jurisdiction.id),
                "source_id": str(source.id),
                "document_type": "law",
            },
        )
        assert response.status_code == 400
        assert response.json()["detail"]["error_code"] == "INVALID_METADATA"

    def test_register_unknown_jurisdiction_400(self, client, jurisdiction_and_source):
        _jurisdiction, source = jurisdiction_and_source
        response = client.post(
            "/v1/ingestion/documents",
            json={
                "jurisdiction_id": "00000000-0000-0000-0000-000000000000",
                "source_id": str(source.id),
                "document_type": "law",
                "title_en": "x",
            },
        )
        assert response.status_code == 400


class TestUploadEndpoint:
    def test_upload_pdf_and_retrieve(self, client, registered):
        data = make_pdf_en_bytes()
        response = client.post(
            f"/v1/ingestion/documents/{registered['id']}/files",
            files={"file": ("synthetic-test.pdf", data, "application/pdf")},
            data={"source_url": "https://example.invalid/synthetic.pdf"},
        )
        assert response.status_code == 201, response.text
        body = response.json()
        assert body["document"]["pipeline_status"] == "processed"
        assert body["document"]["verification_status"] == "parsed"
        assert body["file"]["sha256_hex"] == hashlib.sha256(data).hexdigest()
        assert "synthetic-test" not in body["file"]["storage_key"]
        assert body["segment_count"] >= 5
        assert body["extraction"]["page_count"] == 2
        assert body["normalization"]["profile_name"] == "arabic_search_v1"

    def test_upload_scanned_pdf_requires_ocr(self, client, registered):
        response = client.post(
            f"/v1/ingestion/documents/{registered['id']}/files",
            files={"file": ("scan.pdf", make_scanned_pdf_bytes(), "application/pdf")},
        )
        assert response.status_code == 201
        body = response.json()
        assert body["document"]["pipeline_status"] == "requires_ocr"
        assert body["extraction"]["status"] == "requires_ocr"
        assert body["extraction"]["text_original"] is None
        assert any(e["error_code"] == "OCR_REQUIRED" for e in body["processing_errors"])

    def test_upload_garbage_415(self, client, registered):
        response = client.post(
            f"/v1/ingestion/documents/{registered['id']}/files",
            files={"file": ("junk.bin", make_garbage_bytes(), "application/octet-stream")},
        )
        assert response.status_code == 415
        assert response.json()["detail"]["error_code"] == "UNSUPPORTED_FILE_TYPE"

    def test_upload_invalid_pdf_422(self, client, registered):
        response = client.post(
            f"/v1/ingestion/documents/{registered['id']}/files",
            files={"file": ("fake.pdf", make_fake_pdf_bytes(), "application/pdf")},
        )
        assert response.status_code == 422

    def test_upload_empty_400(self, client, registered):
        response = client.post(
            f"/v1/ingestion/documents/{registered['id']}/files",
            files={"file": ("empty.pdf", b"", "application/pdf")},
        )
        assert response.status_code == 400
        assert response.json()["detail"]["error_code"] == "FILE_EMPTY"

    def test_upload_duplicate_409(self, client, registered):
        data = make_pdf_en_bytes()
        first = client.post(
            f"/v1/ingestion/documents/{registered['id']}/files",
            files={"file": ("a.pdf", data, "application/pdf")},
        )
        assert first.status_code == 201
        second = client.post(
            f"/v1/ingestion/documents/{registered['id']}/files",
            files={"file": ("a-again.pdf", data, "application/pdf")},
        )
        assert second.status_code == 409
        assert second.json()["detail"]["error_code"] == "DUPLICATE_FILE"

    def test_upload_to_unknown_document_404(self, client):
        import uuid

        response = client.post(
            f"/v1/ingestion/documents/{uuid.uuid4()}/files",
            files={"file": ("a.pdf", make_pdf_en_bytes(), "application/pdf")},
        )
        assert response.status_code == 404

    def test_upload_arabic_pdf(self, client, registered):
        response = client.post(
            f"/v1/ingestion/documents/{registered['id']}/files",
            files={"file": ("arabic.pdf", make_pdf_arabic_bytes(), "application/pdf")},
        )
        assert response.status_code == 201
        extraction = response.json()["extraction"]
        assert "المادة الأولى" in extraction["text_original"]


class TestRetrievalEndpoints:
    def test_list_documents(self, client, processed):
        response = client.get("/v1/ingestion/documents")
        assert response.status_code == 200
        items = response.json()
        assert any(d["id"] == processed["document"]["id"] for d in items)
        assert any(d.get("file_count") == 1 for d in items)

    def test_list_documents_filter_by_status(self, client, processed):
        response = client.get("/v1/ingestion/documents", params={"pipeline_status": "processed"})
        assert response.status_code == 200
        assert all(d["pipeline_status"] == "processed" for d in response.json())

    def test_get_document_status(self, client, processed):
        doc_id = processed["document"]["id"]
        response = client.get(f"/v1/ingestion/documents/{doc_id}")
        assert response.status_code == 200
        body = response.json()
        assert len(body["files"]) == 1
        job_types = [j["job_type"] for j in body["jobs"]]
        assert job_types == ["register", "receive_file", "extract", "normalize", "segment"]
        assert all(j["status"] == "succeeded" for j in body["jobs"])
        assert body["errors"] == []

    def test_get_document_404(self, client):
        import uuid

        assert client.get(f"/v1/ingestion/documents/{uuid.uuid4()}").status_code == 404

    def test_get_extraction_with_text(self, client, processed):
        extraction_id = processed["extraction"]["id"]
        response = client.get(f"/v1/ingestion/extractions/{extraction_id}")
        assert response.status_code == 200
        body = response.json()
        assert "Test Law No. 15 of 2020" in body["text_original"]
        assert body["text_sha256"] == hashlib.sha256(body["text_original"].encode("utf-8")).hexdigest()

    def test_get_extraction_without_text(self, client, processed):
        extraction_id = processed["extraction"]["id"]
        response = client.get(
            f"/v1/ingestion/extractions/{extraction_id}", params={"include_text": False}
        )
        assert response.status_code == 200
        assert response.json()["text_original"] is None

    def test_get_normalizations_traceable(self, client, processed):
        extraction_id = processed["extraction"]["id"]
        response = client.get(f"/v1/ingestion/extractions/{extraction_id}/normalizations")
        assert response.status_code == 200
        items = response.json()
        assert len(items) == 1
        assert items[0]["document_extraction_id"] == extraction_id
        assert items[0]["is_lossy"] is True
        assert "strip_diacritics" in items[0]["transform_counts"]
        assert items[0]["text_normalized"] != processed["extraction"]["text_original"]

    def test_get_segments(self, client, processed):
        extraction_id = processed["extraction"]["id"]
        response = client.get(f"/v1/ingestion/extractions/{extraction_id}/segments")
        assert response.status_code == 200
        segments = response.json()
        articles = [s for s in segments if s["segment_type"] == "article"]
        assert [a["segment_number"] for a in articles] == ["1", "2", "3"]
        # Page attribution.
        assert any(s["page_start"] == 2 for s in segments)
        # Char anchors slice back into the extraction text.
        text = processed["extraction"]["text_original"]
        for s in segments:
            assert text[s["char_start"]:s["char_end"]]

    def test_get_segments_filtered(self, client, processed):
        extraction_id = processed["extraction"]["id"]
        response = client.get(
            f"/v1/ingestion/extractions/{extraction_id}/segments",
            params={"segment_type": "article"},
        )
        assert response.status_code == 200
        assert all(s["segment_type"] == "article" for s in response.json())

    def test_download_original_exact_bytes(self, client, processed):
        file_id = processed["file"]["id"]
        response = client.get(f"/v1/ingestion/files/{file_id}")
        assert response.status_code == 200
        assert response.headers["X-Checksum-SHA256"] == processed["file"]["sha256_hex"]
        # Exact original bytes are retrievable.
        assert hashlib.sha256(response.content).hexdigest() == processed["file"]["sha256_hex"]
        assert response.headers["content-type"].startswith("application/pdf")

    def test_download_unknown_file_404(self, client):
        import uuid

        assert client.get(f"/v1/ingestion/files/{uuid.uuid4()}").status_code == 404


class TestPolicyExposure:
    def test_unverified_content_never_authoritative(self, client, processed):
        """Content endpoints must expose verification state; nothing is
        presented as legally authoritative after automated processing."""
        doc_id = processed["document"]["id"]
        body = client.get(f"/v1/ingestion/documents/{doc_id}").json()
        assert body["document"]["verification_status"] == "parsed"
        assert body["document"]["legal_status"] == "unknown"
        # "parsed" is NOT a verified state per the legal-data policy.
        assert body["document"]["verification_status"] not in (
            "official_source_verified", "content_reviewed", "published"
        )

    def test_no_public_search_or_ask_endpoints(self, client):
        assert client.post("/v1/search", json={}).status_code in (404, 405)
        assert client.post("/v1/ask", json={}).status_code in (404, 405)
