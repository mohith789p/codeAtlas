"""Security tests: Zip Slip path traversal protection and SQL filter escaping."""

import zipfile
import pytest

from app.core.exceptions.repository import RepositoryDownloadError
from app.extraction.downloader import _safe_extract_zip
from app.integrations.lancedb.client import LanceDBClient
from app.db.vector_db.search_service import build_where_clause


def test_zip_slip_traversal_is_blocked(tmp_path):
    evil_zip = tmp_path / "evil.zip"
    with zipfile.ZipFile(evil_zip, "w") as zf:
        zf.writestr("../../outside.txt", "malicious")

    with pytest.raises(RepositoryDownloadError, match="Suspicious path"):
        _safe_extract_zip(evil_zip, tmp_path / "out")


def test_sql_literal_escaping_neutralizes_quotes():
    assert LanceDBClient.escape_sql_literal("owner/repo'; DROP TABLE--") == "owner/repo''; DROP TABLE--"


def test_build_where_clause_escapes_injected_quotes():
    clause = build_where_clause(
        repo_id="a' OR '1'='1",
        file_path_filter="src/x';--",
        language="py' OR '1'='1",
    )
    assert clause is not None
    assert "repo_id = 'a'' OR ''1''=''1'" in clause
    assert "lower(language) = 'py'' or ''1''=''1'" in clause
    assert "src/x'';--" in clause
