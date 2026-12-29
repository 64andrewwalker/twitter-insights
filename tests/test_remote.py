from unittest.mock import MagicMock

import pytest


def _mock_response(data: dict, status_code: int = 200):
    resp = MagicMock()
    resp.status_code = status_code
    resp.json.return_value = data
    resp.raise_for_status.return_value = None
    return resp


def _make_client():
    from ti.remote import RemoteClient

    client = RemoteClient(
        "https://ti.example.com", "sk-test1234567890abcdef1234567890ab"
    )
    return client


def test_remote_search():
    client = _make_client()
    expected = {
        "command": "search",
        "total": 1,
        "returned": 1,
        "offset": 0,
        "results": [],
    }
    client._session.get = MagicMock(return_value=_mock_response(expected))
    result = client.search("MCP", sort="relevant", limit=20, offset=0)
    client._session.get.assert_called_once()
    call_args = client._session.get.call_args
    assert "/v1/search" in call_args[0][0]
    assert call_args[1]["params"]["q"] == "MCP"
    assert result == expected


def test_remote_stats():
    client = _make_client()
    expected = {"command": "stats", "total_tweets": 100}
    client._session.get = MagicMock(return_value=_mock_response(expected))
    result = client.stats()
    assert result["total_tweets"] == 100


def test_remote_tags():
    client = _make_client()
    expected = {"command": "tags", "total": 32, "results": []}
    client._session.get = MagicMock(return_value=_mock_response(expected))
    result = client.tags()
    assert result["total"] == 32


def test_remote_show():
    client = _make_client()
    expected = {"command": "show", "total": 1, "results": [{"id": "123"}]}
    client._session.get = MagicMock(return_value=_mock_response(expected))
    result = client.show("123")
    assert result["results"][0]["id"] == "123"


def test_remote_unauthorized():
    import requests

    client = _make_client()
    resp = _mock_response({"error": "unauthorized"}, 401)
    resp.raise_for_status.side_effect = requests.HTTPError("401 Unauthorized")
    client._session.get = MagicMock(return_value=resp)
    from ti.remote import RemoteError

    with pytest.raises(RemoteError, match="/v1/search failed"):
        client.search("test")


def test_remote_invalid_json_is_wrapped():
    from ti.remote import RemoteError

    client = _make_client()
    response = _mock_response({})
    response.json.side_effect = ValueError("not JSON")
    client._session.get = MagicMock(return_value=response)

    with pytest.raises(RemoteError, match="invalid JSON"):
        client.stats()


def test_cli_timeout(monkeypatch):
    import requests
    from typer.testing import CliRunner

    from ti.cli import app

    client = _make_client()
    client._session.get = MagicMock(side_effect=requests.Timeout("timed out"))
    monkeypatch.setattr("ti.cli._is_remote", lambda: True)
    monkeypatch.setattr("ti.cli._get_remote_client", lambda: client)
    result = CliRunner().invoke(app, ["stats"])
    assert result.exit_code == 1
    assert "timed out" in result.output
    assert client._session.get.call_args.kwargs["timeout"] == 15


def test_restore_invalid_json_is_not_retried():
    import requests

    from ti.remote import RemoteError

    client = _make_client()
    response = _mock_response({})
    response.json.side_effect = requests.exceptions.JSONDecodeError("bad", "", 0)
    client._session.post = MagicMock(return_value=response)
    with pytest.raises(RemoteError, match="invalid JSON"):
        client.db_restore()
    client._session.post.assert_called_once()
    assert client._session.post.call_args.kwargs["timeout"] == 60
