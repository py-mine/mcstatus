import socket
import sys
import time
from unittest import mock

import pytest

from mcstatus._net.address import Address
from mcstatus._protocol.bedrock_raknet_client import BedrockRakNetClient
from mcstatus.responses import BedrockStatusResponse

PONG = (
    b"\x1c\x00\x00\x00\x00\x00\x00\x00\x004GT\x00\xb8\x83D\xde\x00\xff\xff\x00\xfe\xfe\xfe\xfe\xfd\xfd\xfd\xfd"
    b"\x124Vx\x00wMCPE;\xc2\xa7r\xc2\xa74G\xc2\xa7r\xc2\xa76a\xc2\xa7r\xc2\xa7ey\xc2\xa7r\xc2\xa72B\xc2\xa7r\xc2"
    b"\xa71o\xc2\xa7r\xc2\xa79w\xc2\xa7r\xc2\xa7ds\xc2\xa7r\xc2\xa74e\xc2\xa7r\xc2\xa76r;422;;1;69;376707197539105"
    b"3022;;Default;1;19132;-1;"
)


def test_bedrock_response_is_expected_type():
    parsed = BedrockRakNetClient.parse_response(PONG, 1)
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


@pytest.mark.parametrize(
    ("family", "target"),
    [
        (socket.AF_INET, ("127.0.0.1", 19132)),
        (socket.AF_INET6, ("fe80::1", 19132, 0, 3)),
    ],
)
def test_status_uses_resolved_address(family: socket.AddressFamily, target: tuple[str, int] | tuple[str, int, int, int]):
    """Use the system resolver's datagram family and complete socket address."""
    client = BedrockRakNetClient(Address("bedrock.test", 19132))
    record = (family, socket.SOCK_DGRAM, socket.IPPROTO_UDP, "", target)
    with (
        mock.patch.object(socket, "getaddrinfo", return_value=[record]) as resolve,
        mock.patch.object(socket, "socket") as factory,
    ):
        sock = factory.return_value.__enter__.return_value
        sock.recvfrom.return_value = (PONG, target)
        response = client.read_status()

    resolve.assert_called_once_with("bedrock.test", 19132, type=socket.SOCK_DGRAM)
    factory.assert_called_once_with(family, socket.SOCK_DGRAM, socket.IPPROTO_UDP)
    sock.sendto.assert_called_once_with(client.request_status_data, target)
    assert response.version.protocol == 422


def test_status_closes_socket_on_timeout():
    """The client must close its datagram socket even when the server does not reply."""
    client = BedrockRakNetClient(Address("127.0.0.1", 19132))
    with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as sock:
        with (
            mock.patch.object(socket, "socket", return_value=sock),
            mock.patch.object(type(sock), "sendto", return_value=len(client.request_status_data)),
            mock.patch.object(type(sock), "recvfrom", side_effect=TimeoutError),
            pytest.raises(TimeoutError),
        ):
            _ = client.read_status()
        assert sock.fileno() == -1
