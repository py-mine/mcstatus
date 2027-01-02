import socket
import sys
import threading
import time
from unittest import mock

import pytest

from mcstatus._net.address import Address
from mcstatus._protocol.bedrock_raknet_client import BedrockRakNetClient
from mcstatus.responses import BedrockStatusResponse


def test_bedrock_response_is_expected_type():
    data = (
        b"\x1c\x00\x00\x00\x00\x00\x00\x00\x004GT\x00\xb8\x83D\xde\x00\xff\xff\x00\xfe\xfe\xfe\xfe\xfd\xfd\xfd\xfd"
        b"\x124Vx\x00wMCPE;\xc2\xa7r\xc2\xa74G\xc2\xa7r\xc2\xa76a\xc2\xa7r\xc2\xa7ey\xc2\xa7r\xc2\xa72B\xc2\xa7r\xc2"
        b"\xa71o\xc2\xa7r\xc2\xa79w\xc2\xa7r\xc2\xa7ds\xc2\xa7r\xc2\xa74e\xc2\xa7r\xc2\xa76r;422;;1;69;376707197539105"
        b"3022;;Default;1;19132;-1;"
    )
    parsed = BedrockRakNetClient.parse_response(data, 1)
    assert isinstance(parsed, BedrockStatusResponse)


@pytest.mark.flaky(reruns=5, condition=sys.platform.startswith("win32"))
def test_latency_is_real_number():
    """``time.perf_counter`` returns fractional seconds, we must convert it to milliseconds."""

    def mocked_read_status():
        time.sleep(0.001)
        return mock.DEFAULT

    bedrock_client = BedrockRakNetClient(Address("localhost", 25565))
    with (
        mock.patch.object(bedrock_client, "_read_status") as mocked_read,
        mock.patch.object(bedrock_client, "parse_response") as mocked_parse_response,
    ):
        mocked_read.side_effect = mocked_read_status

        _ = bedrock_client.read_status()

        # we slept 1ms, so this should be always ~1.
        assert mocked_parse_response.call_args[0][1] >= 1


@pytest.mark.flaky(reruns=5, condition=sys.platform.startswith("win32"))
async def test_async_latency_is_real_number():
    """``time.perf_counter`` returns fractional seconds, we must convert it to milliseconds."""

    def mocked_read_status():
        time.sleep(0.001)
        return mock.DEFAULT

    bedrock_client = BedrockRakNetClient(Address("localhost", 25565))
    with (
        mock.patch.object(bedrock_client, "_read_status_async") as mocked_read,
        mock.patch.object(bedrock_client, "parse_response") as mocked_parse_response,
    ):
        mocked_read.side_effect = mocked_read_status

        _ = await bedrock_client.read_status_async()

        # we slept 1ms, so this should be always ~1.
        assert mocked_parse_response.call_args[0][1] >= 1


@pytest.mark.parametrize(("family", "host"), [(socket.AF_INET, "127.0.0.1"), (socket.AF_INET6, "::1")])
def test_read_status_supports_ipv4_and_ipv6(family: socket.AddressFamily, host: str):
    """``_read_status`` should select a matching address family for both IPv4 and IPv6."""
    payload = b"\x1c" + b"\x00" * 32 + b"\x00\x04MCPE"
    try:
        server = socket.socket(family, socket.SOCK_DGRAM)
        server.bind((host, 0))
    except OSError:
        pytest.skip(f"{host} is not available in this environment")

    port = server.getsockname()[1]
    server.settimeout(2)

    def reply():
        try:
            _, client_addr = server.recvfrom(2048)
            server.sendto(payload, client_addr)
        finally:
            server.close()

    thread = threading.Thread(target=reply, daemon=True)
    thread.start()

    client = BedrockRakNetClient(Address(host, port), timeout=2)
    try:
        assert client._read_status() == payload
    finally:
        thread.join(timeout=2)
