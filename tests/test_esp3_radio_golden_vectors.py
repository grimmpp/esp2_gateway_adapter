from pathlib import Path

import pytest

from eltakobus.message import RPSMessage, Regular1BSMessage, Regular4BSMessage
from enocean.protocol.constants import PARSE_RESULT
from enocean.protocol.packet import Packet

from src.esp3_serial_com import ESP3SerialCommunicator


MESSAGE_TYPES = {
    "rps": RPSMessage,
    "1bs": Regular1BSMessage,
    "4bs": Regular4BSMessage,
}


def _load_vectors():
    vector_file = Path(__file__).with_name("esp3_radio_golden_vectors.txt")
    vectors = []
    for line in vector_file.read_text(encoding="ascii").splitlines():
        if not line or line.startswith("#"):
            continue
        name, esp2_hex, esp3_hex = line.split("|")
        vectors.append(
            (name, MESSAGE_TYPES[name.split("-", 1)[0]], esp2_hex, esp3_hex)
        )
    return vectors


RADIO_VECTORS = _load_vectors()


def _parse_esp3_frame(frame_hex):
    status, remaining, packet = Packet.parse_msg(bytearray.fromhex(frame_hex))
    assert status == PARSE_RESULT.OK
    assert not remaining
    return packet


def test_golden_vectors_expand_radio_coverage_by_at_least_twenty_times():
    # The previous golden suite contained 14 literal wire telegrams.
    assert len(RADIO_VECTORS) * 2 >= 20 * 14


def test_golden_vectors_cover_boundaries_and_both_directions():
    messages = [
        message_type.parse(bytes.fromhex(esp2_hex))
        for _, message_type, esp2_hex, _ in RADIO_VECTORS
    ]

    assert {message.address for message in messages} == {
        bytes.fromhex(value)
        for value in (
            "00000000",
            "ffffffff",
            "ffd63001",
            "01020304",
            "8000007f",
            "7f80ff00",
            "00000001",
            "feff00ff",
        )
    }
    assert {message.status for message in messages} == {
        0x00,
        0x20,
        0x30,
        0xFF,
        0x10,
        0x70,
        0x80,
        0x7F,
    }
    assert {message.outgoing for message in messages} == {False, True}
    for message_type in MESSAGE_TYPES.values():
        payloads = [message.data for message in messages if type(message) is message_type]
        if message_type is Regular1BSMessage:
            assert b"\x08" in payloads
        else:
            assert any(0x00 in payload for payload in payloads)
        assert any(0xFF in payload for payload in payloads)


@pytest.mark.parametrize(
    ("name", "message_type", "esp2_hex", "esp3_hex"),
    RADIO_VECTORS,
    ids=[vector[0] for vector in RADIO_VECTORS],
)
def test_fixed_esp2_radio_vectors_produce_expected_esp3_bytes(
    name, message_type, esp2_hex, esp3_hex
):
    message = message_type.parse(bytes.fromhex(esp2_hex))

    packet = ESP3SerialCommunicator.convert_esp2_to_esp3_message(message)

    assert bytes(packet.build()) == bytes.fromhex(esp3_hex), name


@pytest.mark.parametrize(
    ("name", "message_type", "esp2_hex", "esp3_hex"),
    RADIO_VECTORS,
    ids=[vector[0] for vector in RADIO_VECTORS],
)
def test_fixed_esp3_radio_vectors_produce_expected_esp2_bytes(
    name, message_type, esp2_hex, esp3_hex
):
    packet = _parse_esp3_frame(esp3_hex)

    message = ESP3SerialCommunicator.convert_esp3_to_esp2_message(packet)

    assert isinstance(message, message_type), name
    assert message.serialize() == bytes.fromhex(esp2_hex)
