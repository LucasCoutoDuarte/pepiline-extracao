import pytest
from sqlalchemy import func, select

from app.models import Document
from tests import factories

API = "/api/v1/documents"


def count(db):
    return db.scalar(select(func.count()).select_from(Document))


OTHER_SITES = [
    {"Sec-Fetch-Site": "cross-site"},
    {"Sec-Fetch-Site": "same-site"},
    {"Sec-Fetch-Site": "cross-site", "Origin": "http://localhost"},
    {"Origin": "https://evil.example"},
    {"Origin": "http://localhost:9999"},
    {"Origin": "null"},
]


@pytest.mark.parametrize("headers", OTHER_SITES)
def test_other_sites_cannot_write(client, db, with_llm, llm, headers):
    files = {"file": ("nota.pdf", factories.text_pdf(), "application/pdf")}
    upload = client.post(f"{API}/extract", files=files, headers=headers)
    samples = client.post(f"{API}/load-samples", headers=headers)
    for response in (upload, samples):
        assert (response.status_code, response.json()["code"]) == (403, "CROSS_SITE_REQUEST")
    assert llm.calls == []
    assert count(db) == 0


@pytest.mark.parametrize("headers", OTHER_SITES)
def test_other_sites_cannot_delete(client, db, headers):
    document = client.post(f"{API}/load-samples").json()[0]
    assert client.delete(f"{API}/{document['id']}", headers=headers).status_code == 403
    assert count(db) == 3


@pytest.mark.parametrize(
    "headers",
    [
        {},
        {"Sec-Fetch-Site": "same-origin", "Origin": "http://localhost:5173"},
        {"Sec-Fetch-Site": "none"},
        {"Origin": "http://localhost:8080", "Host": "localhost:8080"},
    ],
)
def test_own_interface_and_scripts_can_write(client, headers):
    assert client.post(f"{API}/load-samples", headers=headers).status_code == 200


@pytest.mark.parametrize("host", ["localhost:8080", "127.0.0.1:8000", "LOCALHOST"])
def test_local_hosts_are_accepted(client, host):
    assert client.get(API, headers={"Host": host}).status_code == 200


@pytest.mark.parametrize(
    "host", ["evil.example", "evil.example:8080", "localhost.evil.example", "192.168.0.10"]
)
def test_other_hosts_are_rejected(client, host):
    headers = {"Host": host, "Sec-Fetch-Site": "same-origin"}
    assert client.get(f"{API}/export?format=json", headers=headers).status_code == 400
    assert client.delete(f"{API}/1", headers=headers).status_code == 400
