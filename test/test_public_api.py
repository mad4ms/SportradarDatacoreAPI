"""The public surface consumers rely on, offline: token reset, competitions, status.

Also guards the dependency list: every third-party import of the package is
declared in ``pyproject.toml``, so no dependency works only by accident of
another one pulling it in.
"""

import ast
import sys
import time
import tomllib
from pathlib import Path

import httpx
import pytest
import respx

from sportradar_datacore_api.errors import UnexpectedResponseError
from sportradar_datacore_api.handball import HandballAPI

BASE = "https://api.example.invalid/v1"
ORG = "org1"
ROOT = Path(__file__).resolve().parents[1]
# import name -> distribution name, where they differ
DISTRIBUTIONS = {"dateutil": "python-dateutil", "dotenv": "python-dotenv"}
OWN = {"datacore_client", "sportradar_datacore_api"}
OPTIONAL = {"paho"}  # the extra "stream", imported on use
FORBIDDEN = 403


def _api() -> HandballAPI:
    api = HandballAPI(
        base_url=BASE,
        auth_url="https://token.example.invalid/token",
        client_id="client-id",
        client_secret="client-secret",
        sport="handball",
        org_id=ORG,
    )
    api._token = "token-1"
    api._expires_at = time.time() + 3600
    return api


def test_reset_token_forgets_token_and_client() -> None:
    api = _api()
    transport = api._ensure_client().get_httpx_client()
    api.session.headers["Authorization"] = "Bearer token-1"

    api.reset_token()

    assert api._token is None
    assert api._expires_at == 0.0
    assert api.client is None
    assert transport.is_closed
    assert "Authorization" not in api.session.headers


@respx.mock
def test_list_competitions_returns_plain_data() -> None:
    route = respx.get(f"{BASE}/handball/o/{ORG}/competitions").mock(
        return_value=httpx.Response(
            200,
            json={
                "data": [
                    {
                        "competitionId": "8f0b5a3e-0000-4000-8000-000000000001",
                        "nameLocal": "1. Handball-Bundesliga",
                    }
                ]
            },
        )
    )

    found = _api().list_competitions(limit=5)

    assert found == [
        {
            "competitionId": "8f0b5a3e-0000-4000-8000-000000000001",
            "nameLocal": "1. Handball-Bundesliga",
        }
    ]
    assert route.calls.last.request.url.params["limit"] == "5"
    assert route.calls.last.request.url.params["hideNull"] == "true"


@respx.mock
def test_rejection_carries_its_status_code() -> None:
    respx.get(f"{BASE}/handball/o/{ORG}/competitions").mock(
        return_value=httpx.Response(
            FORBIDDEN, json={"error": {"code": FORBIDDEN, "message": "Forbidden"}}
        )
    )

    with pytest.raises(UnexpectedResponseError) as caught:
        _api().list_competitions()

    assert caught.value.status_code == FORBIDDEN
    assert "HTTP 403" in str(caught.value)


def _third_party_imports() -> set[str]:
    found: set[str] = set()
    for path in (ROOT / "src").rglob("*.py"):
        for node in ast.walk(ast.parse(path.read_text(encoding="utf-8"))):
            if isinstance(node, ast.Import):
                found |= {alias.name.split(".")[0] for alias in node.names}
            elif isinstance(node, ast.ImportFrom) and node.level == 0 and node.module:
                found.add(node.module.split(".")[0])
    return found - set(sys.stdlib_module_names) - OWN - OPTIONAL


def test_every_import_is_a_declared_dependency() -> None:
    project = tomllib.loads((ROOT / "pyproject.toml").read_text(encoding="utf-8"))
    declared = {
        dep.split(">")[0].split("=")[0].split("[")[0].strip().lower()
        for dep in project["project"]["dependencies"]
    }
    needed = {DISTRIBUTIONS.get(name, name).lower() for name in _third_party_imports()}
    assert needed <= declared, f"undeclared: {sorted(needed - declared)}"


def test_authenticated_client_is_the_cached_client() -> None:
    api = _api()
    client = api.authenticated_client()
    assert client is api.authenticated_client()
    assert client.get_httpx_client().headers["Authorization"] == "Bearer token-1"
