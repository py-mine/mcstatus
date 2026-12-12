import contextlib
import io
import json
import os
import socket
from collections.abc import Generator
from typing import Any
from unittest import mock
from unittest.mock import patch

import pytest

from mcstatus import BedrockServer, BedrockTransport, JavaServer, LegacyServer
from mcstatus.__main__ import PING_PACKET_FAIL_WARNING, QUERY_FAIL_WARNING, main as main_under_test
from mcstatus.responses import BedrockStatusResponse, JavaStatusResponse, LegacyStatusResponse, QueryResponse
from mcstatus.responses._raw import RawJavaResponse

JAVA_RAW_RESPONSE: RawJavaResponse = {
    "players": {"max": 20, "online": 0},
    "version": {"name": "1.8-pre1", "protocol": 44},
    "description": "A Minecraft Server",
    "enforcesSecureChat": True,
    "favicon": "data:image/png;base64,foo",
}

QUERY_RAW_RESPONSE: list[Any] = [
    {
        "hostname": "A Minecraft Server",
        "gametype": "GAME TYPE",
        "game_id": "GAME ID",
        "version": "1.8",
        "plugins": "",
        "map": "world",
        "numplayers": "3",
        "maxplayers": "20",
        "hostport": "9999",
        "hostip": "192.168.56.1",
    },
    ["Dinnerbone", "Djinnibone", "Steve"],
]

LEGACY_RAW_RESPONSE = [
    "47",
    "1.4.2",
    "A Minecraft Server",
    "0",
    "20",
]

BEDROCK_RAW_RESPONSE = [
    "MCPE",
    "§r§4G§r§6a§r§ey§r§2B§r§1o§r§9w§r§ds§r§4e§r§6r",
    "422",
    "1.18.100500",
    "1",
    "69",
    "3767071975391053022",
    "map name here",
    "Default",
    "1",
    "19132",
    "-1",
    "3",
]

# NOTE: if updating this, be sure to change other occurrences of this help text!
# to update, use: `COLUMNS=100000 uv run mcstatus --help`
EXPECTED_HELP_OUTPUT = """
usage: mcstatus [-h] [--bedrock | --legacy] [--bedrock-transport {auto,raknet,nethernet}] address {ping,status,query,json} ...

mcstatus provides an easy way to query Minecraft servers for any information they can expose. It provides three modes of access: query, status, ping and json.

positional arguments:
  address               The address of the server.

options:
  -h, --help            show this help message and exit
  --bedrock             Specifies that 'address' is a Bedrock server (default: Java).
  --legacy              Specifies that 'address' is a pre-1.7 Java server (default: 1.7+).
  --bedrock-transport {auto,raknet,nethernet}
                        Specifies transport protocol for Bedrock servers (default: auto).

commands:
  Command to run, defaults to 'status'.

  {ping,status,query,json}
    ping                Ping server for latency.
    status              Prints server status.
    query               Prints detailed server information. Must be enabled in servers' server.properties file.
    json                Prints server status and query in json.
""".strip()  # ruff: ignore[line-too-long]


@contextlib.contextmanager
def patch_stdout_stderr():
    outpatch = patch("sys.stdout", new=io.StringIO())
    errpatch = patch("sys.stderr", new=io.StringIO())
    with outpatch as out, errpatch as err:
        yield out, err


@pytest.fixture
def mock_network_requests() -> Generator[None]:
    with (
        patch("mcstatus.server.JavaServer.lookup", return_value=JavaServer("example.com", port=25565)),
        patch("mcstatus.server.JavaServer.ping", return_value=0),
        patch("mcstatus.server.JavaServer.status", return_value=JavaStatusResponse.build(JAVA_RAW_RESPONSE)),
        patch("mcstatus.server.JavaServer.query", return_value=QueryResponse.build(*QUERY_RAW_RESPONSE)),
        patch("mcstatus.server.LegacyServer.lookup", return_value=LegacyServer("example.com", port=25565)),
        patch(
            "mcstatus.server.LegacyServer.status", return_value=LegacyStatusResponse.build(LEGACY_RAW_RESPONSE, latency=123)
        ),
        patch("mcstatus.server.BedrockServer.lookup", return_value=BedrockServer("example.com", port=25565)),
        patch(
            "mcstatus.server.BedrockServer.status",
            return_value=(BedrockStatusResponse.build(BEDROCK_RAW_RESPONSE, latency=123)),
        ),
    ):
        yield


# NOTE: for premature exits in argparse, we must catch SystemExit.
# for ordinary exits in the CLI code, we can simply inspect the return value.


def test_no_args():
    with patch_stdout_stderr() as (out, err), pytest.raises(SystemExit, match=r"^2$") as exn:
        _ = main_under_test([])

    assert out.getvalue() == ""
    assert "usage: " in err.getvalue()
    assert exn.value.code != 0


def test_help():
    with patch_stdout_stderr() as (out, err), pytest.raises(SystemExit, match=r"^0$") as exn:
        _ = main_under_test(["--help"])

    assert "usage: " in out.getvalue()
    assert err.getvalue() == ""
    assert exn.value.code == 0


@mock.patch.dict(os.environ, {"COLUMNS": "100000"})  # prevent line-wrapping in --help output
def test_help_matches_recorded_output():
    with patch_stdout_stderr() as (out, err), pytest.raises(SystemExit, match=r"^0$"):
        _ = main_under_test(["--help"])

    assert out.getvalue().strip() == EXPECTED_HELP_OUTPUT
    assert err.getvalue() == ""


def test_one_argument_is_status(mock_network_requests: None):
    with patch_stdout_stderr() as (out, err):
        assert main_under_test(["example.com"]) == 0

    assert out.getvalue() == (
        "version: Java 1.8-pre1 (protocol 44)\n"
        "motd: \x1b[0mA Minecraft Server\x1b[0m\n"
        "players: 0/20\n"
        "ping: 0.00 ms\n"
    )  # fmt: skip
    assert err.getvalue() == ""


def test_status(mock_network_requests: None):
    with patch_stdout_stderr() as (out, err):
        assert main_under_test(["example.com", "status"]) == 0

    assert out.getvalue() == (
        "version: Java 1.8-pre1 (protocol 44)\n"
        "motd: \x1b[0mA Minecraft Server\x1b[0m\n"
        "players: 0/20\n"
        "ping: 0.00 ms\n"
    )  # fmt: skip
    assert err.getvalue() == ""


def test_status_with_sample(mock_network_requests: None):
    raw_response = JAVA_RAW_RESPONSE.copy()
    raw_response["players"] = JAVA_RAW_RESPONSE["players"].copy()
    raw_response["players"]["sample"] = [
        {"name": "foo", "id": "497dcba3-ecbf-4587-a2dd-5eb0665e6880"},
        {"name": "bar", "id": "50e14f43-dd4e-412f-864d-78943ea28d91"},
        {"name": "baz", "id": "7edb3b2e-869c-485b-af70-76a934e0fcfd"},
    ]

    with (
        patch("mcstatus.server.JavaServer.status", return_value=JavaStatusResponse.build(raw_response)),
        patch_stdout_stderr() as (out, err),
    ):
        assert main_under_test(["example.com", "status"]) == 0

    assert out.getvalue() == (
        "version: Java 1.8-pre1 (protocol 44)\n"
        "motd: \x1b[0mA Minecraft Server\x1b[0m\n"
        "players: 0/20\n"
        "  foo (497dcba3-ecbf-4587-a2dd-5eb0665e6880)\n"
        "  bar (50e14f43-dd4e-412f-864d-78943ea28d91)\n"
        "  baz (7edb3b2e-869c-485b-af70-76a934e0fcfd)\n"
        "ping: 0.00 ms\n"
    )
    assert err.getvalue() == ""


def test_status_sample_empty_list(mock_network_requests: None):
    raw_response = JAVA_RAW_RESPONSE.copy()
    raw_response["players"] = JAVA_RAW_RESPONSE["players"].copy()
    raw_response["players"]["sample"] = []

    with (
        patch("mcstatus.server.JavaServer.status", return_value=JavaStatusResponse.build(raw_response)),
        patch_stdout_stderr() as (out, err),
    ):
        assert main_under_test(["example.com", "status"]) == 0

    assert out.getvalue() == (
        "version: Java 1.8-pre1 (protocol 44)\n"
        "motd: \x1b[0mA Minecraft Server\x1b[0m\n"
        "players: 0/20\n"
        "ping: 0.00 ms\n"
    )  # fmt: skip
    assert err.getvalue() == ""


def test_status_bedrock(mock_network_requests: None):
    with patch_stdout_stderr() as (out, err):
        assert main_under_test(["example.com", "--bedrock", "status"]) == 0

    assert out.getvalue() == (
        "version: Bedrock 1.18.100500 (protocol 422)\n"
        "motd: \x1b[0m\x1b[0m\x1b[0m\x1b[38;2;170;0;0mG\x1b[0m\x1b[0m\x1b[38;2;255;170;0ma\x1b[0m\x1b[0m\x1b[38;2;255;255;85m"
        "y\x1b[0m\x1b[0m\x1b[38;2;0;170;0mB\x1b[0m\x1b[0m\x1b[38;2;0;0;170mo\x1b[0m\x1b[0m\x1b[38;2;85;85;255mw\x1b[0m\x1b[0m"
        "\x1b[38;2;255;85;255ms\x1b[0m\x1b[0m\x1b[38;2;170;0;0me\x1b[0m\x1b[0m\x1b[38;2;255;170;0mr\x1b[0m\n"
        "players: 1/69\n"
        "ping: 123.00 ms\n"
    )
    assert err.getvalue() == ""


def test_status_legacy(mock_network_requests: None):
    with patch_stdout_stderr() as (out, err):
        assert main_under_test(["example.com", "--legacy", "status"]) == 0

    assert out.getvalue() == (
        "version: Java (pre-1.7) 1.4.2 (protocol 47)\nmotd: \x1b[0mA Minecraft Server\x1b[0m\nplayers: 0/20\nping: 123.00 ms\n"
    )
    assert err.getvalue() == ""


def test_status_bedrock_transport_implied():
    with (
        patch("mcstatus.server.BedrockServer.lookup") as mock_lookup,
        patch_stdout_stderr() as (_out, err),
    ):
        mock_lookup.return_value = BedrockServer("example.com", port=19132, transport=BedrockTransport.NETHERNET)
        with patch(
            "mcstatus.server.BedrockServer.status",
            return_value=BedrockStatusResponse.build(BEDROCK_RAW_RESPONSE, latency=123),
        ):
            assert main_under_test(["example.com", "--bedrock-transport", "nethernet", "status"]) == 0
        mock_lookup.assert_called_once_with("example.com", transport=BedrockTransport.NETHERNET)
    assert err.getvalue() == ""


def test_bedrock_transport_legacy_conflict_with_nethernet():
    with pytest.raises(SystemExit), patch_stdout_stderr() as (_out, err):
        _ = main_under_test(["example.com", "--legacy", "--bedrock-transport", "nethernet", "status"])
    assert "--bedrock-transport cannot be used with --legacy" in err.getvalue()


def test_bedrock_transport_legacy_conflict_with_auto():
    with pytest.raises(SystemExit), patch_stdout_stderr() as (_out, err2):
        _ = main_under_test(["example.com", "--legacy", "--bedrock-transport", "auto", "status"])
    assert "--bedrock-transport cannot be used with --legacy" in err2.getvalue()


def test_status_offline(mock_network_requests: None):
    with patch_stdout_stderr() as (out, err), patch("mcstatus.server.JavaServer.status", side_effect=TimeoutError):
        assert main_under_test(["example.com", "status"]) == 1

    assert out.getvalue() == ""
    assert err.getvalue() == "Error: TimeoutError()\n"


def test_query(mock_network_requests: None):
    with patch_stdout_stderr() as (out, err):
        assert main_under_test(["example.com", "query"]) == 0

    assert out.getvalue() == (
        "host: 192.168.56.1:9999\n"
        "software: Java 1.8 vanilla\n"
        "motd: \x1b[0mA Minecraft Server\x1b[0m\n"
        "plugins: []\n"
        "players: 3/20 ['Dinnerbone', 'Djinnibone', 'Steve']\n"
    )
    assert err.getvalue() == ""


def test_query_offline(mock_network_requests: None):
    with patch_stdout_stderr() as (out, err), patch("mcstatus.server.JavaServer.query", side_effect=socket.timeout):
        assert main_under_test(["example.com", "query"]) != 0

    assert out.getvalue() == ""
    assert err.getvalue() == QUERY_FAIL_WARNING + "\n"


def test_query_on_bedrock(mock_network_requests: None):
    with patch_stdout_stderr() as (out, err):
        assert main_under_test(["example.com", "--bedrock", "query"]) != 0

    assert out.getvalue() == ""
    assert err.getvalue() == "The 'query' protocol is only supported by Java servers.\n"


def test_json(mock_network_requests: None):
    with patch_stdout_stderr() as (out, err):
        assert main_under_test(["example.com", "json"]) == 0

    data = json.loads(out.getvalue())
    assert data == {
        "online": True,
        "kind": "Java",
        "status": {
            "players": {"online": 0, "max": 20, "sample": None},
            "version": {"name": "1.8-pre1", "protocol": 44},
            "motd": "A Minecraft Server",
            "latency": 0,
            "raw": {
                "players": {"max": 20, "online": 0},
                "version": {"name": "1.8-pre1", "protocol": 44},
                "description": "A Minecraft Server",
                "enforcesSecureChat": True,
                "favicon": "data:image/png;base64,foo",
            },
            "enforces_secure_chat": True,
            "icon": "data:image/png;base64,foo",
            "forge_data": None,
            "is_modded": False,
        },
        "query": {
            "ip": "192.168.56.1",
            "port": 9999,
            "map_name": "world",
            "motd": "A Minecraft Server",
            "game_id": "GAME ID",
            "game_type": "GAME TYPE",
            "players": {
                "list": [
                    "Dinnerbone",
                    "Djinnibone",
                    "Steve",
                ],
                "max": 20,
                "online": 3,
            },
            "software": {
                "brand": "vanilla",
                "plugins": [],
                "version": "1.8",
            },
            "raw": {
                "hostname": "A Minecraft Server",
                "gametype": "GAME TYPE",
                "game_id": "GAME ID",
                "version": "1.8",
                "plugins": "",
                "map": "world",
                "numplayers": "3",
                "maxplayers": "20",
                "hostport": "9999",
                "hostip": "192.168.56.1",
            },
        },
    }
    assert err.getvalue() == ""


def test_json_offline(mock_network_requests: None):
    with (
        patch_stdout_stderr() as (out, err),
        patch("mcstatus.server.JavaServer.status", side_effect=TimeoutError("timed out")),
        patch("mcstatus.server.JavaServer.query", side_effect=TimeoutError("timed out")),
    ):
        assert main_under_test(["example.com", "json"]) == 0

    data = json.loads(out.getvalue())
    assert data == {
        "online": False,
        "kind": "Java",
        "error": "TimeoutError('timed out')",
    }
    assert err.getvalue() == ""


def test_json_offline_bedrock_exception_group(mock_network_requests: None):
    eg = ExceptionGroup(
        "All concurrent operations failed",
        [TimeoutError("raknet timed out"), ConnectionRefusedError(111, "nethernet connection refused")],
    )
    with (
        patch_stdout_stderr() as (out, err),
        patch("mcstatus.server.BedrockServer.status", side_effect=eg),
    ):
        assert main_under_test(["example.com", "--bedrock", "json"]) == 0

    data = json.loads(out.getvalue())
    assert data == {
        "online": False,
        "kind": "Bedrock",
        "error": repr(eg),
    }
    assert err.getvalue() == ""


def test_json_partial_status_only(mock_network_requests: None):
    """A failing query must not report the server offline when status answered.

    `json` calls the server online if *either* protocol worked, so the half that
    succeeded is kept, the half that failed is omitted, and no top-level "error"
    is written: "error" is reserved for "we got nothing at all".
    """
    with (
        patch_stdout_stderr() as (out, err),
        patch("mcstatus.server.JavaServer.query", side_effect=TimeoutError("query timed out")),
    ):
        assert main_under_test(["example.com", "json"]) == 0

    data = json.loads(out.getvalue())
    assert data["online"] is True
    assert data["kind"] == "Java"
    assert "status" in data
    assert "query" not in data
    assert "error" not in data
    assert err.getvalue() == ""


def test_json_partial_query_only(mock_network_requests: None):
    """The mirror image: query answering is proof of life even if the ping fails."""
    with (
        patch_stdout_stderr() as (out, err),
        patch("mcstatus.server.JavaServer.status", side_effect=TimeoutError("status timed out")),
    ):
        assert main_under_test(["example.com", "json"]) == 0

    data = json.loads(out.getvalue())
    assert data["online"] is True
    assert data["kind"] == "Java"
    assert "query" in data
    assert "status" not in data
    assert "error" not in data
    assert err.getvalue() == ""


def test_json_bedrock_never_queries(mock_network_requests: None):
    """The query protocol is Java-only, so json must not attempt it for Bedrock."""
    with (
        patch_stdout_stderr() as (out, err),
        patch("mcstatus.server.JavaServer.query") as java_query,
        patch("mcstatus.server.BedrockServer.query", create=True) as bedrock_query,
    ):
        assert main_under_test(["example.com", "--bedrock", "json"]) == 0

    java_query.assert_not_called()
    bedrock_query.assert_not_called()
    data = json.loads(out.getvalue())
    assert data["online"] is True
    assert data["kind"] == "Bedrock"
    assert "status" in data
    assert "query" not in data
    assert err.getvalue() == ""


def test_json_legacy_never_queries(mock_network_requests: None):
    """Same guard for pre-1.7 servers, which also have no query protocol."""
    with (
        patch_stdout_stderr() as (out, err),
        patch("mcstatus.server.JavaServer.query") as java_query,
        patch("mcstatus.server.LegacyServer.query", create=True) as legacy_query,
    ):
        assert main_under_test(["example.com", "--legacy", "json"]) == 0

    java_query.assert_not_called()
    legacy_query.assert_not_called()
    data = json.loads(out.getvalue())
    assert data["online"] is True
    assert data["kind"] == "Java (pre-1.7)"
    assert "status" in data
    assert "query" not in data
    assert err.getvalue() == ""


def test_ping(mock_network_requests: None):
    with patch_stdout_stderr() as (out, err):
        assert main_under_test(["example.com", "ping"]) == 0

    assert float(out.getvalue()) == 0  # this floating comparison is safe  # ruff: ignore[float-equality-comparison]
    assert err.getvalue() == ""


def test_ping_bedrock(mock_network_requests: None):
    with patch_stdout_stderr() as (out, err):
        assert main_under_test(["example.com", "--bedrock", "ping"]) == 0

    assert float(out.getvalue()) == 123  # this floating comparison is safe  # ruff: ignore[float-equality-comparison]
    assert err.getvalue() == ""


def test_ping_legacy(mock_network_requests: None):
    with patch_stdout_stderr() as (out, err):
        assert main_under_test(["example.com", "--legacy", "ping"]) == 0

    assert float(out.getvalue()) == 123  # this floating comparison is safe  # ruff: ignore[float-equality-comparison]
    assert err.getvalue() == ""


def test_ping_server_doesnt_support(mock_network_requests: None):
    with patch_stdout_stderr() as (out, err), patch("mcstatus.server.JavaServer.ping", side_effect=TimeoutError("timeout")):
        assert main_under_test(["example.com", "ping"]) == 0

    assert float(out.getvalue()) == 0  # this floating comparison is safe  # ruff: ignore[float-equality-comparison]
    assert err.getvalue() == PING_PACKET_FAIL_WARNING.format(address="example.com:25565", ping_exc="timeout") + "\n"
