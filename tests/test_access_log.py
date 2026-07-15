"""Tests for the structured HTTP access logging middleware."""

import logging
import sys
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "storage"))
sys.path.insert(0, str(ROOT / "rest"))

from app.main import app


class TestAccessLogMiddleware:
    def test_health_check_does_not_log(self, caplog):
        """Excluded paths should not produce access log entries."""
        with caplog.at_level(logging.INFO, logger="geotwin.access_log"):
            client = TestClient(app)
            client.get("/health")

        access_entries = [r for r in caplog.records if r.name == "geotwin.access_log"]
        assert len(access_entries) == 0

    def test_me_endpoint_logs_request(self, caplog):
        """Authenticated endpoints should produce access log entries."""
        with caplog.at_level(logging.INFO, logger="geotwin.access_log"):
            client = TestClient(app)
            client.get("/api/me")

        access_entries = [r for r in caplog.records if r.name == "geotwin.access_log"]
        assert len(access_entries) >= 1
        entry = access_entries[-1]
        assert hasattr(entry, "method")
        assert hasattr(entry, "path")
        assert hasattr(entry, "status_code")
        assert hasattr(entry, "duration_ms")

    def test_unauthenticated_request_logs_anonymous(self, caplog):
        """Unauthenticated requests should log 'anonymous' user."""
        with caplog.at_level(logging.INFO, logger="geotwin.access_log"):
            client = TestClient(app)
            client.get("/api/me")

        access_entries = [r for r in caplog.records if r.name == "geotwin.access_log"]
        assert len(access_entries) >= 1
        entry = access_entries[-1]
        assert entry.user_sub == "anonymous"

    def test_nonexistent_path_still_logged(self, caplog):
        """Even 404s should be logged."""
        with caplog.at_level(logging.INFO, logger="geotwin.access_log"):
            client = TestClient(app)
            client.get("/api/nonexistent-endpoint-xyz")

        access_entries = [r for r in caplog.records if r.name == "geotwin.access_log"]
        assert len(access_entries) >= 1
        entry = access_entries[-1]
        assert entry.status_code == 404
