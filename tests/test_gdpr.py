"""Tests for GDPR utilities — pseudonymization, anonymization, data export."""

import hashlib
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "storage"))

from db.gdpr import (
    get_retention_months,
    is_pseudonymized_identifier,
    pseudonymize_email,
    pseudonymize_ip,
    pseudonymize_name,
    pseudonymize_sub,
    _HASH_SALT,
)


class TestPseudonymizeName:
    def test_returns_pseudonym_prefix(self):
        result = pseudonymize_name("John Doe")
        assert result.startswith("pseudonym_")

    def test_deterministic(self):
        a = pseudonymize_name("John Doe")
        b = pseudonymize_name("John Doe")
        assert a == b

    def test_different_inputs_different_outputs(self):
        a = pseudonymize_name("John Doe")
        b = pseudonymize_name("Jane Smith")
        assert a != b

    def test_length(self):
        result = pseudonymize_name("test")
        # "pseudonym_" (10) + 12 hex chars = 22
        assert len(result) == 22

    def test_uses_salt(self):
        name = "test_user"
        expected = f"pseudonym_{hashlib.sha256(f'{_HASH_SALT}:{name}'.encode()).hexdigest()[:12]}"
        assert pseudonymize_name(name) == expected


class TestPseudonymizeEmail:
    def test_returns_hash(self):
        result = pseudonymize_email("user@example.com")
        assert len(result) == 16

    def test_deterministic(self):
        a = pseudonymize_email("user@example.com")
        b = pseudonymize_email("user@example.com")
        assert a == b

    def test_different_inputs_different_outputs(self):
        a = pseudonymize_email("a@test.com")
        b = pseudonymize_email("b@test.com")
        assert a != b

    def test_uses_salt(self):
        email = "test@test.com"
        expected = hashlib.sha256(f"{_HASH_SALT}:{email}".encode()).hexdigest()[:16]
        assert pseudonymize_email(email) == expected


class TestPseudonymizeConsistency:
    def test_name_and_email_are_independent(self):
        name_p = pseudonymize_name("John Doe")
        email_p = pseudonymize_email("john@example.com")
        assert name_p != email_p

    def test_empty_string(self):
        result = pseudonymize_name("")
        assert result.startswith("pseudonym_")
        assert len(result) == 22

    def test_unicode(self):
        result = pseudonymize_name("Κωνσταντίνος")
        assert result.startswith("pseudonym_")


class TestPseudonymizeSub:
    def test_returns_sub_prefix(self):
        result = pseudonymize_sub("abc-123")
        assert result.startswith("sub_pseudonym_")

    def test_deterministic(self):
        assert pseudonymize_sub("user-1") == pseudonymize_sub("user-1")

    def test_different_inputs(self):
        assert pseudonymize_sub("user-1") != pseudonymize_sub("user-2")


class TestPseudonymizeIp:
    def test_hashes_ip(self):
        result = pseudonymize_ip("192.168.1.1")
        assert result.startswith("ip_")

    def test_passthrough_anonymous(self):
        assert pseudonymize_ip("anonymous") == "anonymous"


class TestRetentionHelpers:
    def test_is_pseudonymized_identifier(self):
        assert is_pseudonymized_identifier("deleted_user_abc")
        assert is_pseudonymized_identifier("sub_pseudonym_abc")
        assert not is_pseudonymized_identifier("real-user-sub")

    def test_get_retention_months_default(self, monkeypatch):
        monkeypatch.delenv("GDPR_RETENTION_MONTHS", raising=False)
        assert get_retention_months() == 12

    def test_get_retention_months_env(self, monkeypatch):
        monkeypatch.setenv("GDPR_RETENTION_MONTHS", "6")
        assert get_retention_months() == 6
