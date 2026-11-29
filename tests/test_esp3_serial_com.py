import logging

import pytest
import serial
from enocean.protocol.constants import PACKET
from enocean.protocol.packet import Packet

from src import esp3_serial_com


def _build_radio_frame():
    return bytes(
        Packet(
            PACKET.RADIO_ERP1,
            data=[0xF6, 0x30, 0x00, 0x8B, 0x56, 0x9D, 0x30],
            optional=[0x01, 0xFF, 0xFF, 0xFF, 0xFF, 0x45, 0x00],
        ).build()
    )


@pytest.mark.parametrize("first_read", [b"", serial.SerialException("transient read")])
def test_transient_empty_serial_read_does_not_reconnect(monkeypatch, first_read):
    frame = _build_radio_frame()
    reads = [first_read, frame]
    opened = []
    received = []
    communicator = None

    class FakeSerial:
        def __init__(self, *_args, **_kwargs):
            opened.append(self)

        def read(self, _size):
            result = reads.pop(0)
            if isinstance(result, Exception):
                raise result
            return result

        def close(self):
            pass

        def write(self, _data):
            pass

    def callback(packet):
        received.append(packet)
        communicator._stop_flag.set()

    monkeypatch.setattr(esp3_serial_com.serial, "Serial", FakeSerial)
    communicator = esp3_serial_com.ESP3SerialCommunicator(
        filename="/dev/fake",
        callback=callback,
        auto_reconnect=False,
        logger=logging.getLogger("test.serial"),
    )

    communicator.run()

    assert len(opened) == 1
    assert len(received) == 1
    assert received[0].packet_type == PACKET.RADIO

