import logging

from src import esp2_tcp_com
from src import esp3_tcp_com
from src.tcp_interface import TCPTransportInterface
from src.tcp_transport import TCPTransportMixin


FRAME_A = bytes.fromhex("a55a0b0530000000ffd630013076")
FRAME_B = bytes.fromhex("a55a0b0500000000ffffffff202c")


def _run_with_connections(monkeypatch, connections, expected_count):
    connections = iter([list(chunks) for chunks in connections])
    received = []
    communicator = None

    class FakeSocket:
        def __init__(self, *_args):
            self.chunks = next(connections)

        def connect(self, _address):
            pass

        def settimeout(self, _timeout):
            pass

        def recv(self, _size):
            return self.chunks.pop(0)

        def sendall(self, _data):
            pass

        def close(self):
            pass

    def callback(message):
        received.append(message)
        if len(received) >= expected_count:
            communicator._stop_flag.set()

    monkeypatch.setattr(esp2_tcp_com.socket, "socket", FakeSocket)
    monkeypatch.setattr(esp2_tcp_com.time, "sleep", lambda _seconds: None)

    communicator = esp2_tcp_com.ESP2TCP2SerialCommunicator(
        "localhost",
        12345,
        callback=callback,
        auto_reconnect=True,
        log=logging.getLogger("test.esp2tcp"),
        reconnection_timeout=0,
    )
    communicator.run()
    return received


def test_esp2_tcp_communicator_uses_shared_tcp_transport():
    assert issubclass(esp2_tcp_com.ESP2TCP2SerialCommunicator, TCPTransportMixin)
    assert issubclass(esp3_tcp_com.TCP2SerialCommunicator, TCPTransportMixin)
    assert issubclass(esp2_tcp_com.ESP2TCP2SerialCommunicator, TCPTransportInterface)
    assert issubclass(esp3_tcp_com.TCP2SerialCommunicator, TCPTransportInterface)


def test_esp2_tcp_communicator_preserves_fragmented_telegram(monkeypatch):
    received = _run_with_connections(
        monkeypatch,
        [[FRAME_A[:1], FRAME_A[1:4], FRAME_A[4:9], FRAME_A[9:]]],
        expected_count=1,
    )

    assert len(received) == 1
    assert received[0].serialize() == FRAME_A


def test_esp2_tcp_communicator_parses_coalesced_telegrams(monkeypatch):
    received = _run_with_connections(
        monkeypatch,
        [[FRAME_A + FRAME_B]],
        expected_count=2,
    )

    assert [message.serialize() for message in received] == [FRAME_A, FRAME_B]


def test_esp2_tcp_communicator_resynchronizes_after_keepalive_and_bad_frame(
    monkeypatch,
):
    corrupt_frame = bytearray(FRAME_A)
    corrupt_frame[-1] ^= 0x01
    received = _run_with_connections(
        monkeypatch,
        [
            [
                b"IM",
                b"2M" + corrupt_frame[:5],
                bytes(corrupt_frame[5:]) + FRAME_B[:6],
                FRAME_B[6:],
            ]
        ],
        expected_count=1,
    )

    assert [message.serialize() for message in received] == [FRAME_B]


def test_esp2_tcp_communicator_discards_partial_frame_on_reconnect(monkeypatch):
    received = _run_with_connections(
        monkeypatch,
        [
            [FRAME_A[:10], b""],
            [FRAME_A[10:] + FRAME_B],
        ],
        expected_count=1,
    )

    assert [message.serialize() for message in received] == [FRAME_B]
