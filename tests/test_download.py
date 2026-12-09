import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "src"))

from procrisk.download import SizeCapReached, download_all, target_path  # noqa: E402


class FakeResp:
    def __init__(self, content):
        self.content = content


class FakeClient:
    def __init__(self, size=10):
        self.urls = []
        self.size = size

    def get(self, url):
        self.urls.append(url)
        return FakeResp(b"x" * self.size)


def filing(i):
    return {"ticker": "T", "accession": f"0000000001-25-00000{i}", "report_date": "2024-12-31",
            "primary_document": f"doc{i}.htm", "url": f"https://example.test/{i}"}


def test_downloads_each_file_once_and_skips_existing(tmp_path):
    client = FakeClient()
    files = [filing(1), filing(2)]
    manifest, stats = download_all(client, files, tmp_path, cap_bytes=1000)
    assert stats["requests"] == 2
    assert target_path(tmp_path, files[0]).read_bytes() == b"x" * 10
    manifest2, stats2 = download_all(client, files, tmp_path, cap_bytes=1000)
    assert stats2["requests"] == 0
    assert len(client.urls) == 2
    assert manifest2[0]["sha256"] == manifest[0]["sha256"]


def test_stops_before_going_over_the_cap(tmp_path):
    client = FakeClient(size=600)
    with pytest.raises(SizeCapReached):
        download_all(client, [filing(1), filing(2)], tmp_path, cap_bytes=500)
    assert len(client.urls) == 1


@pytest.mark.parametrize("field,value", [
    ("primary_document", "../../evil.htm"),
    ("primary_document", "sub/dir.htm"),
    ("ticker", "..\\X"),
    ("accession", "../0000000001"),
])
def test_unsafe_names_from_sec_json_are_refused(tmp_path, field, value):
    f = filing(1)
    f[field] = value
    with pytest.raises(ValueError):
        target_path(tmp_path, f)


def test_no_part_file_left_after_success(tmp_path):
    download_all(FakeClient(), [filing(1)], tmp_path, cap_bytes=1000)
    assert not any(tmp_path.rglob("*.part"))


def test_http_error_stops_the_run(tmp_path):
    class Failing:
        def get(self, url):
            raise RuntimeError("SEC request failed with HTTP 403")
    with pytest.raises(RuntimeError):
        download_all(Failing(), [filing(1)], tmp_path, cap_bytes=1000)
    assert not any(tmp_path.rglob("*.htm"))
