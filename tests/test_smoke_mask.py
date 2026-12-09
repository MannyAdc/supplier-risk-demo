import importlib.util
from pathlib import Path

import pytest

SCRIPT = Path(__file__).resolve().parent.parent / "scripts" / "smoke_test.py"


@pytest.fixture
def smoke(monkeypatch):
    pytest.importorskip("boto3")
    spec = importlib.util.spec_from_file_location("smoke_test", SCRIPT)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def test_mask_hides_account_ids_and_key_ids(smoke):
    text = "arn:aws:iam::123456789012:user/x key AKIAABCDEFGHIJKLMNOP"  # pragma: allowlist secret
    masked = smoke.mask(text)
    assert "123456789012" not in masked
    assert "AKIAABCDEFGHIJKLMNOP" not in masked  # pragma: allowlist secret
    assert "<account-id>" in masked and "<key-id>" in masked
