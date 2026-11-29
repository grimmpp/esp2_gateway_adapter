import pytest

from eltakobus.message import (
    RPSMessage,
    Regular1BSMessage,
    Regular4BSMessage,
    TeachIn4BSMessage2,
)
from enocean.protocol.constants import PACKET, PARSE_RESULT
from enocean.protocol.packet import Packet

from src.esp3_serial_com import ESP3SerialCommunicator


RADIO_VECTORS = [
    (
        "RPS incoming",
        RPSMessage,
        "a55a0b0530000000ffd630013076",
        "55000707017af630ffd630013000ffffffffff00c9",
    ),
    (
        "RPS outgoing",
        RPSMessage,
        "a55a6b0530000000ffd6300130d6",
        "55000707017af630ffd630013003ffffffffff00af",
    ),
    (
        "1BS incoming",
        Regular1BSMessage,
        "a55a0b0638000000ffd63001307f",
        "55000707017ad538ffd630013000ffffffffff00a9",
    ),
    (
        "1BS outgoing",
        Regular1BSMessage,
        "a55a6b0638000000ffd6300130df",
        "55000707017ad538ffd630013003ffffffffff00cf",
    ),
    (
        "4BS incoming",
        Regular4BSMessage,
        "a55a0b0701020308ffd630013056",
        "55000a0701eba501020308ffd630013000ffffffffff00bf",
    ),
    (
        "4BS outgoing",
        Regular4BSMessage,
        "a55a6b0701020308ffd6300130b6",
        "55000a0701eba501020308ffd630013003ffffffffff00d9",
    ),
]


def _parse_esp3_frame(frame_hex):
    status, remaining, packet = Packet.parse_msg(bytearray.fromhex(frame_hex))
    assert status == PARSE_RESULT.OK
    assert not remaining
    return packet


@pytest.mark.parametrize(
    ("name", "message_type", "esp2_hex", "esp3_hex"), RADIO_VECTORS,
    ids=[vector[0] for vector in RADIO_VECTORS],
)
def test_hardcoded_esp2_radio_vectors_convert_to_expected_esp3(
    name, message_type, esp2_hex, esp3_hex
):
    esp2_frame = bytes.fromhex(esp2_hex)
    message = message_type.parse(esp2_frame)

    packet = ESP3SerialCommunicator.convert_esp2_to_esp3_message(message)

    assert bytes(packet.build()) == bytes.fromhex(esp3_hex), name

    parsed_packet = _parse_esp3_frame(esp3_hex)
    round_trip = ESP3SerialCommunicator.convert_esp3_to_esp2_message(parsed_packet)
    assert round_trip.serialize() == esp2_frame


@pytest.mark.parametrize(
    ("name", "message_type", "esp2_hex", "esp3_hex"), RADIO_VECTORS,
    ids=[vector[0] for vector in RADIO_VECTORS],
)
def test_hardcoded_esp3_radio_vectors_convert_to_expected_esp2(
    name, message_type, esp2_hex, esp3_hex
):
    packet = _parse_esp3_frame(esp3_hex)

    message = ESP3SerialCommunicator.convert_esp3_to_esp2_message(packet)

    assert isinstance(message, message_type), name
    assert message.serialize() == bytes.fromhex(esp2_hex)


@pytest.mark.parametrize(
    ("esp3_hex", "expected_esp2_hex"),
    [
        (
            "5500030002b30001021b",
            "a55a8b9901020000000000000027",
        ),
        (
            "5500050002ce0001020304e3",
            "a55a8b980102030400000000002d",
        ),
        (
            "55002100022600000102030405060708090a0b0c0d0e0f101112131415161718191a1b1c1d1e1f06",
            "a55a8b8c040506070c0d0e0f0063",
        ),
    ],
    ids=["repeater-mode-response", "base-id-response", "version-response"],
)
def test_hardcoded_esp3_responses_convert_to_expected_esp2(
    esp3_hex, expected_esp2_hex
):
    packet = _parse_esp3_frame(esp3_hex)

    message = ESP3SerialCommunicator.convert_esp3_to_esp2_message(packet)

    assert message.serialize() == bytes.fromhex(expected_esp2_hex)


def test_hardcoded_4bs_teach_in_round_trips():
    esp2_hex = "a55a0b0700000087ffd6300130cf"
    esp3_hex = "55000a0701eba500000087ffd630013000ffffffffff0050"

    message = TeachIn4BSMessage2.parse(bytes.fromhex(esp2_hex))
    packet = ESP3SerialCommunicator.convert_esp2_to_esp3_message(message)

    assert bytes(packet.build()) == bytes.fromhex(esp3_hex)
    converted = ESP3SerialCommunicator.convert_esp3_to_esp2_message(
        _parse_esp3_frame(esp3_hex)
    )
    assert isinstance(converted, TeachIn4BSMessage2)
    assert converted.serialize() == bytes.fromhex(esp2_hex)


@pytest.mark.parametrize(
    "frame_hex",
    [
        "55000d0701fdd100d0ff000004f5042d8ecc0003ffffffff2e0032",
        "55000c070196d100d0fe030302042d8ecc0008ffffffff2e0091",
        "55000c070196d100d0fe030300042d8ecc0007ffffffff2e0047",
    ],
    ids=["msc-learn-start", "msc-learn-event", "msc-learn-end"],
)
def test_hardcoded_msc_telegrams_are_ignored_without_conversion(frame_hex):
    packet = _parse_esp3_frame(frame_hex)
    callbacks = []
    communicator = ESP3SerialCommunicator(
        filename=None,
        callback=callbacks.append,
        esp2_translation_enabled=True,
    )

    assert packet.packet_type == PACKET.RADIO
    assert ESP3SerialCommunicator.convert_esp3_to_esp2_message(packet) is None
    communicator._ESP3SerialCommunicator__callback_wrapper(packet)
    assert callbacks == []


def test_hardcoded_vld_telegram_is_not_misconverted_as_esp2():
    packet = _parse_esp3_frame(
        "55000a0701ebd201020304ffd630013000ffffffff2e0076"
    )

    assert ESP3SerialCommunicator.convert_esp3_to_esp2_message(packet) is None
