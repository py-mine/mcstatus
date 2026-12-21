import gc
import socket
import struct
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


_RAKNET_TEST_PAYLOAD = b"MCPE;Test;422;1.18.100500;1;69;1;world;Survival;"


def _raknet_pong() -> bytes:
    """Build a RakNet unconnected pong carrying :data:`_RAKNET_TEST_PAYLOAD`."""
    return (
        b"\x1c"
        + bytes(8)
        + bytes(8)
        + bytes.fromhex("00ffff00fefefefefdfdfdfd12345678")
        + struct.pack(">H", len(_RAKNET_TEST_PAYLOAD))
        + _RAKNET_TEST_PAYLOAD
    )


def test_status_from_ipv6_address():
    """RakNet must take its socket family from the address it was given (#1237).

    The datagram socket used to be hardcoded to ``AF_INET``, so an IPv6
    address failed inside ``sendto`` with ``gaierror`` before a single packet
    left the process: not a timeout, not a refusal, but a resolution failure
    for an address that was already an IP literal.
    """
    try:
        listener = socket.socket(socket.AF_INET6, socket.SOCK_DGRAM)
        listener.bind(("::1", 0))
    except OSError:
        pytest.skip("host has no IPv6 loopback")

    port = listener.getsockname()[1]
    pong = _raknet_pong()

    def serve():
        try:
            _data, addr = listener.recvfrom(2048)
            _ = listener.sendto(pong, addr)
        except OSError:  # the listener is closed when the test ends
            return

    thread = threading.Thread(target=serve, daemon=True)
    thread.start()
    try:
        status = BedrockRakNetClient(Address("::1", port)).read_status()
    finally:
        listener.close()
        thread.join(timeout=5)

    assert status.version.protocol == 422
    assert status.motd.to_plain() == "Test"


@pytest.mark.filterwarnings("always::ResourceWarning")
def test_status_releases_its_socket(recwarn: pytest.WarningsRecorder):
    """The RakNet client must close the datagram socket it opens.

    Closing was left to the garbage collector, so every status call held a
    descriptor until collection and emitted a ``ResourceWarning`` -- invisible
    in a test, a slow leak in a long-running poller.
    """
    listener = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    listener.bind(("127.0.0.1", 0))
    port = listener.getsockname()[1]
    pong = _raknet_pong()

    def serve():
        try:
            _data, addr = listener.recvfrom(2048)
            _ = listener.sendto(pong, addr)
        except OSError:  # the listener is closed when the test ends
            return

    thread = threading.Thread(target=serve, daemon=True)
    thread.start()
    try:
        _ = BedrockRakNetClient(Address("127.0.0.1", port)).read_status()
        _ = gc.collect()
    finally:
        listener.close()
        thread.join(timeout=5)

    leaked = [w for w in recwarn if issubclass(w.category, ResourceWarning) and "unclosed" in str(w.message)]
    assert not leaked, [str(w.message) for w in leaked]
