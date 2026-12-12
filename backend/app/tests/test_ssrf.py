import pytest

from app.core.ssrf import SSRFError, validate_public_url


@pytest.mark.parametrize(
    "bad_url",
    [
        "",
        "ftp://example.com/file",
        "file:///etc/passwd",
        "http://localhost:8000",
        "http://127.0.0.1/admin",
        "http://169.254.169.254/latest/meta-data/",
        "http://10.0.0.1/",
        "http://192.168.1.50/",
        "https://user:pass@example.com/",
        "http://internal.local/",
    ],
)
def test_ssrf_blocks_restricted_targets(bad_url):
    with pytest.raises(SSRFError):
        validate_public_url(bad_url, resolve_dns=False)


def test_ssrf_allows_public_http_url():
    norm, host = validate_public_url("example.com/blog?a=1", resolve_dns=False)
    assert norm == "https://example.com/blog?a=1"
    assert host == "example.com"
