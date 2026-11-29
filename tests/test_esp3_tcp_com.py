import logging

from enocean.protocol.packet import PACKET, Packet

from src import esp3_tcp_com


def _build_radio_frame():
    return bytes(
        Packet(
            PACKET.RADIO_ERP1,
            data=[0xF6, 0x30, 0x00, 0x8B, 0x56, 0x9D, 0x30],
            optional=[0x01, 0xFF, 0xFF, 0xFF, 0xFF, 0x45, 0x00],
        ).build()
    )


def _run_with_chunks(monkeypatch, chunks):
    chunks = list(chunks)
    received = []
    communicator = None

    class FakeSocket:
        def __init__(self, *_args):
            pass

        def connect(self, _address):
            pass

        def settimeout(self, _timeout):
            pass

        def recv(self, _size):
            return chunks.pop(0)

        def sendall(self, _data):
            pass

        def close(self):
            pass

    def select_ready(readable, _writable, _exceptional, _timeout):
        if not chunks:
            communicator._stop_flag.set()
        return (readable if chunks else [], [], [])

    def callback(packet):
        received.append(packet)

    monkeypatch.setattr(esp3_tcp_com.socket, "socket", FakeSocket)
    monkeypatch.setattr(esp3_tcp_com.select, "select", select_ready)

    communicator = esp3_tcp_com.TCP2SerialCommunicator(
        "localhost",
        12345,
        callback=callback,
        auto_reconnect=False,
        logger=logging.getLogger("test.tcp2serial"),
    )
    communicator.run()
    return received


def test_tcp_communicator_parses_fragmented_esp3_frame(monkeypatch):
    frame = _build_radio_frame()
    received = _run_with_chunks(
        monkeypatch, [frame[:3], frame[3:7], frame[7:11], frame[11:]]
    )

    assert len(received) == 1
    assert received[0].packet_type == PACKET.RADIO


def test_tcp_communicator_parses_multiple_frames_from_one_read(monkeypatch):
    frame = _build_radio_frame()
    received = _run_with_chunks(monkeypatch, [frame + frame])

    assert len(received) == 2
    assert all(packet.packet_type == PACKET.RADIO for packet in received)


def test_tcp_communicator_ignores_keep_alive_message(monkeypatch):
    frame = _build_radio_frame()
    received = _run_with_chunks(monkeypatch, [b"IM2M", frame])

    assert len(received) == 1
    assert received[0].packet_type == PACKET.RADIO


def test_tcp_communicator_discards_partial_frame_when_reconnecting(monkeypatch):
    frame = _build_radio_frame()
    connections = iter([[b"\x55\xff\xff\x00"], [frame]])
    first_socket = None
    received = []
    communicator = None

    class FakeSocket:
        def __init__(self, *_args):
            nonlocal first_socket
            self.chunks = next(connections)
            if first_socket is None:
                first_socket = self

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

    def select_ready(readable, _writable, _exceptional, _timeout):
        active_socket = readable[0]
        if active_socket.chunks:
            return readable, [], []
        if active_socket is first_socket:
            raise OSError("simulated connection failure")
        communicator._stop_flag.set()
        return [], [], []

    def callback(packet):
        received.append(packet)
        communicator._stop_flag.set()

    monkeypatch.setattr(esp3_tcp_com.socket, "socket", FakeSocket)
    monkeypatch.setattr(esp3_tcp_com.select, "select", select_ready)
    monkeypatch.setattr(esp3_tcp_com.time, "sleep", lambda _seconds: None)

    communicator = esp3_tcp_com.TCP2SerialCommunicator(
        "localhost",
        12345,
        callback=callback,
        auto_reconnect=True,
        reconnection_timeout=0,
        logger=logging.getLogger("test.tcp2serial"),
    )
    communicator.run()

    assert len(received) == 1
    assert received[0].packet_type == PACKET.RADIO
