"""Authentication and authorization tests (Milestone 3.1.1).

Covers the audit requirement: unauthorized, authorized and
insufficient-permission requests. Also verifies fail-closed behavior when
authentication is not configured and that tokens are never echoed or logged.
"""

import pytest

from app.auth.api_keys import (
    ROLE_PERMISSIONS,
    ApiKeyConfigError,
    Permission,
    Role,
    parse_api_key_spec,
)
from tests.conftest import TEST_TOKENS

ALL_TOKENS = set(TEST_TOKENS.values())


@pytest.fixture()
def auth_client(db_session, storage):
    """TestClient WITHOUT default auth headers (caller sets them per request)."""
    from fastapi.testclient import TestClient

    from app.api.deps import get_db, get_storage
    from app.main import app

    def override_get_db():
        yield db_session

    app.dependency_overrides[get_db] = override_get_db
    app.dependency_overrides[get_storage] = lambda: storage
    try:
        yield TestClient(app)
    finally:
        app.dependency_overrides.clear()


@pytest.fixture()
def registered_id(auth_client, db_session, jurisdiction_and_source):
    jurisdiction, source = jurisdiction_and_source
    response = auth_client.post(
        "/v1/ingestion/documents",
        headers={"Authorization": f"Bearer {TEST_TOKENS['operator']}"},
        json={
            "jurisdiction_id": str(jurisdiction.id),
            "source_id": str(source.id),
            "document_type": "law",
            "title_en": "Auth Test Law (synthetic)",
        },
    )
    assert response.status_code == 201, response.text
    return response.json()["document"]["id"]


def _bearer(token: str) -> dict[str, str]:
    return {"Authorization": f"Bearer {token}"}


class TestUnauthorized:
    def test_missing_credentials_401(self, auth_client):
        response = auth_client.get("/v1/ingestion/documents")
        assert response.status_code == 401
        assert response.headers["www-authenticate"] == "Bearer"
        assert response.json()["detail"]["error_code"] == "UNAUTHORIZED"

    def test_invalid_token_401_and_not_echoed(self, auth_client):
        leaked = "definitely-not-a-real-token-0123456789"
        response = auth_client.get("/v1/ingestion/documents", headers=_bearer(leaked))
        assert response.status_code == 401
        body = response.text
        assert leaked not in body, "presented token must never be echoed"

    def test_wrong_scheme_401(self, auth_client):
        response = auth_client.get(
            "/v1/ingestion/documents", headers={"Authorization": "Basic dXNlcjpwYXNz"}
        )
        assert response.status_code == 401

    def test_raw_token_without_bearer_401(self, auth_client):
        response = auth_client.get(
            "/v1/ingestion/documents", headers={"Authorization": TEST_TOKENS["operator"]}
        )
        assert response.status_code == 401

    def test_all_endpoints_reject_anonymous(self, auth_client, registered_id):
        checks = [
            ("get", "/v1/ingestion/documents"),
            ("get", f"/v1/ingestion/documents/{registered_id}"),
            ("get", f"/v1/ingestion/documents/{registered_id}/extractions"),
            ("get", "/v1/ingestion/files/00000000-0000-0000-0000-000000000000"),
        ]
        for method, url in checks:
            response = getattr(auth_client, method)(url)
            assert response.status_code == 401, url


class TestAuthorized:
    def test_operator_can_register(self, auth_client, jurisdiction_and_source):
        jurisdiction, source = jurisdiction_and_source
        response = auth_client.post(
            "/v1/ingestion/documents",
            headers=_bearer(TEST_TOKENS["operator"]),
            json={
                "jurisdiction_id": str(jurisdiction.id),
                "source_id": str(source.id),
                "document_type": "law",
                "title_en": "Operator Register (synthetic)",
            },
        )
        assert response.status_code == 201

    def test_operator_can_upload(self, auth_client, registered_id):
        from tests.synthetic.make_docs import make_pdf_en_bytes

        response = auth_client.post(
            f"/v1/ingestion/documents/{registered_id}/files",
            headers=_bearer(TEST_TOKENS["operator"]),
            files={"file": ("doc.pdf", make_pdf_en_bytes(), "application/pdf")},
        )
        assert response.status_code == 201, response.text

    def test_operator_can_read(self, auth_client, registered_id):
        assert auth_client.get(
            "/v1/ingestion/documents", headers=_bearer(TEST_TOKENS["operator"])
        ).status_code == 200
        assert auth_client.get(
            f"/v1/ingestion/documents/{registered_id}", headers=_bearer(TEST_TOKENS["operator"])
        ).status_code == 200

    def test_admin_has_all_permissions(self, auth_client, jurisdiction_and_source):
        jurisdiction, source = jurisdiction_and_source
        response = auth_client.post(
            "/v1/ingestion/documents",
            headers=_bearer(TEST_TOKENS["admin"]),
            json={
                "jurisdiction_id": str(jurisdiction.id),
                "source_id": str(source.id),
                "document_type": "law",
                "title_en": "Admin Register (synthetic)",
            },
        )
        assert response.status_code == 201
        assert auth_client.get(
            "/v1/ingestion/documents", headers=_bearer(TEST_TOKENS["admin"])
        ).status_code == 200

    def test_reviewer_can_read(self, auth_client, registered_id):
        assert auth_client.get(
            "/v1/ingestion/documents", headers=_bearer(TEST_TOKENS["reviewer"])
        ).status_code == 200
        assert auth_client.get(
            f"/v1/ingestion/documents/{registered_id}", headers=_bearer(TEST_TOKENS["reviewer"])
        ).status_code == 200

    def test_x_api_key_header_accepted(self, auth_client):
        response = auth_client.get(
            "/v1/ingestion/documents", headers={"X-API-Key": TEST_TOKENS["reviewer"]}
        )
        assert response.status_code == 200


class TestInsufficientPermission:
    def test_reviewer_cannot_register(self, auth_client, jurisdiction_and_source):
        jurisdiction, source = jurisdiction_and_source
        response = auth_client.post(
            "/v1/ingestion/documents",
            headers=_bearer(TEST_TOKENS["reviewer"]),
            json={
                "jurisdiction_id": str(jurisdiction.id),
                "source_id": str(source.id),
                "document_type": "law",
                "title_en": "Reviewer Register (synthetic)",
            },
        )
        assert response.status_code == 403
        assert response.json()["detail"]["error_code"] == "FORBIDDEN"

    def test_reviewer_cannot_upload(self, auth_client, registered_id):
        from tests.synthetic.make_docs import make_pdf_en_bytes

        response = auth_client.post(
            f"/v1/ingestion/documents/{registered_id}/files",
            headers=_bearer(TEST_TOKENS["reviewer"]),
            files={"file": ("doc.pdf", make_pdf_en_bytes(), "application/pdf")},
        )
        assert response.status_code == 403
        assert response.json()["detail"]["error_code"] == "FORBIDDEN"


class TestFailClosed:
    def test_unconfigured_authentication_returns_503(self, auth_client, monkeypatch):
        from app.api.deps import reset_dependencies
        from app.config import settings

        monkeypatch.setattr(settings, "api_keys_spec", "")
        reset_dependencies()
        try:
            response = auth_client.get("/v1/ingestion/documents")
            assert response.status_code == 503
            assert response.json()["detail"]["error_code"] == "AUTH_NOT_CONFIGURED"
        finally:
            reset_dependencies()  # restore the env-configured store for other tests

    def test_malformed_configuration_returns_503_not_open(self, auth_client, monkeypatch):
        from app.api.deps import reset_dependencies
        from app.config import settings

        monkeypatch.setattr(settings, "api_keys_spec", "broken-entry-without-colons")
        reset_dependencies()
        try:
            response = auth_client.get("/v1/ingestion/documents")
            assert response.status_code == 503
            assert response.json()["detail"]["error_code"] == "AUTH_NOT_CONFIGURED"
        finally:
            reset_dependencies()


class TestNoSecretLeakage:
    def test_tokens_never_logged(self, auth_client, caplog):
        import logging

        with caplog.at_level(logging.INFO, logger="app.api.deps"):
            response = auth_client.get(
                "/v1/ingestion/documents", headers=_bearer(TEST_TOKENS["operator"])
            )
        assert response.status_code == 200
        for token in ALL_TOKENS:
            assert token not in caplog.text, "API tokens must never be logged"

    def test_error_responses_contain_no_secrets(self, auth_client):
        response = auth_client.get("/v1/ingestion/documents", headers=_bearer("bad-token-0123456789ab"))
        body = response.text
        for token in ALL_TOKENS:
            assert token not in body


class TestApiKeyStoreUnit:
    SPEC = (
        "ops-admin:admin:admin-token-0123456789abcdef,"
        "uploader:operator:operator-token-0123456789ab,"
        "viewer:reviewer:reviewer-token-0123456789cd"
    )

    def test_parse_and_authenticate(self):
        store = parse_api_key_spec(self.SPEC)
        assert len(store) == 3
        principal = store.authenticate("admin-token-0123456789abcdef")
        assert principal is not None
        assert principal.role == Role.ADMIN
        assert principal.key_id == "ops-admin"
        assert store.authenticate("wrong-token") is None
        assert store.authenticate("") is None

    def test_empty_spec_yields_empty_store(self):
        assert parse_api_key_spec(None).is_empty()
        assert parse_api_key_spec("").is_empty()
        assert parse_api_key_spec("   ").is_empty()

    def test_malformed_entry_raises(self):
        with pytest.raises(ApiKeyConfigError):
            parse_api_key_spec("just-one-part")

    def test_unknown_role_raises(self):
        with pytest.raises(ApiKeyConfigError):
            parse_api_key_spec("k1:superadmin:token-0123456789abcdef")

    def test_short_token_raises(self):
        with pytest.raises(ApiKeyConfigError):
            parse_api_key_spec("k1:admin:short")

    def test_duplicate_key_id_raises(self):
        with pytest.raises(ApiKeyConfigError):
            parse_api_key_spec("k1:admin:token-0123456789abcdef,k1:reviewer:token-0123456789abcd")

    def test_store_never_holds_plaintext_tokens(self):
        store = parse_api_key_spec("k1:admin:token-0123456789abcdef")
        store_repr = repr(store.__dict__)
        assert "token-0123456789abcdef" not in store_repr

    def test_role_permission_matrix(self):
        assert Permission.DOCUMENT_UPLOAD in ROLE_PERMISSIONS[Role.ADMIN]
        assert Permission.DOCUMENT_UPLOAD in ROLE_PERMISSIONS[Role.OPERATOR]
        assert Permission.DOCUMENT_UPLOAD not in ROLE_PERMISSIONS[Role.REVIEWER]
        assert Permission.DOCUMENT_READ in ROLE_PERMISSIONS[Role.REVIEWER]
