import pytest

from eltakobus.message import (
    ESP2Message,
    RPSMessage,
    Regular1BSMessage,
    Regular4BSMessage,
)
from enocean.protocol.constants import PACKET, PARSE_RESULT, RETURN_CODE, RORG
from enocean.protocol.packet import Packet

from src.esp3_serial_com import ESP3SerialCommunicator


ADDRESS = b"\xff\xd6\x30\x01"
STATUS = 0x30


def _decode_esp3_frame(packet):
    status, remaining, decoded = Packet.parse_msg(bytearray(packet.build()))
    assert status == PARSE_RESULT.OK
    assert not remaining
    return decoded


@pytest.mark.parametrize(
    ("message_type", "rorg", "payload"),
    [
        (RPSMessage, RORG.RPS, b"\x30"),
        (Regular1BSMessage, RORG.BS1, b"\x38"),
        (Regular4BSMessage, RORG.BS4, b"\x01\x02\x03\x08"),
    ],
)
@pytest.mark.parametrize("outgoing", [False, True])
def test_esp2_to_esp3_preserves_radio_fields_and_round_trips(
    message_type, rorg, payload, outgoing
):
    message = message_type(ADDRESS, STATUS, payload, outgoing)

    packet = ESP3SerialCommunicator.convert_esp2_to_esp3_message(message)

    assert packet.packet_type == PACKET.RADIO
    assert packet.rorg == rorg
    assert packet.data == [rorg, *payload, *ADDRESS, STATUS]
    assert packet.optional == [
        PACKET.RADIO_SUB_TEL if outgoing else 0,
        0xFF,
        0xFF,
        0xFF,
        0xFF,
        0xFF,
        0x00,
    ]

    decoded_packet = _decode_esp3_frame(packet)
    converted_message = ESP3SerialCommunicator.convert_esp3_to_esp2_message(
        decoded_packet
    )

    assert type(converted_message) is message_type
    assert converted_message.serialize() == message.serialize()


@pytest.mark.parametrize(
    ("rorg", "data"),
    [
        (RORG.RPS, [RORG.RPS, 0x30, *ADDRESS, STATUS]),
        (RORG.BS1, [RORG.BS1, 0x38, *ADDRESS, STATUS]),
        (RORG.BS4, [RORG.BS4, 0x01, 0x02, 0x03, 0x08, *ADDRESS, STATUS]),
    ],
)
@pytest.mark.parametrize("subtelegram", [0, PACKET.RADIO_SUB_TEL])
def test_esp3_to_esp2_converts_supported_radio_types(rorg, data, subtelegram):
    packet = _decode_esp3_frame(
        Packet(
            PACKET.RADIO,
            data=data,
            optional=[subtelegram, 0xFF, 0xFF, 0xFF, 0xFF, 0xFF, 0x00],
        )
    )

    message = ESP3SerialCommunicator.convert_esp3_to_esp2_message(packet)

    assert message is not None
    assert message.org == {
        RORG.RPS: 0x05,
        RORG.BS1: 0x06,
        RORG.BS4: 0x07,
    }[rorg]
    assert message.address == ADDRESS
    assert message.status == STATUS
    assert message.outgoing is (subtelegram == PACKET.RADIO_SUB_TEL)


@pytest.mark.parametrize(
    ("response_data_length", "expected_org", "expected_body"),
    [
        (2, 0x99, bytes([0x8B, 0x99, 0, 1, 0, 0, 0, 0, 0, 0, 0])),
        (4, 0x98, bytes([0x8B, 0x98, 0, 1, 2, 3, 0, 0, 0, 0, 0])),
        (32, 0x8C, bytes([0x8B, 0x8C, 4, 5, 6, 7, 12, 13, 14, 15, 0])),
    ],
)
def test_esp3_to_esp2_converts_supported_responses(
    response_data_length, expected_org, expected_body
):
    packet = _decode_esp3_frame(
        Packet(
            PACKET.RESPONSE,
            data=[RETURN_CODE.OK, *range(response_data_length)],
        )
    )

    message = ESP3SerialCommunicator.convert_esp3_to_esp2_message(packet)

    assert message is not None
    assert message.org == expected_org
    assert message.serialize()[2:13] == expected_body


@pytest.mark.parametrize(
    ("response_code", "response_data"),
    [
        (RETURN_CODE.ERROR, [0x01, 0x02]),
        (RETURN_CODE.OK, []),
        (RETURN_CODE.OK, [0x01]),
        (RETURN_CODE.OK, [0x01, 0x02, 0x03]),
        (RETURN_CODE.OK, [0x01, 0x02, 0x03, 0x04, 0x05]),
    ],
)
def test_esp3_to_esp2_rejects_unsupported_response(
    response_code, response_data
):
    packet = _decode_esp3_frame(
        Packet(PACKET.RESPONSE, data=[response_code, *response_data])
    )

    assert ESP3SerialCommunicator.convert_esp3_to_esp2_message(packet) is None


def test_esp3_to_esp2_rejects_response_without_return_code():
    packet = Packet(PACKET.RESPONSE, data=[])

    assert ESP3SerialCommunicator.convert_esp3_to_esp2_message(packet) is None


@pytest.mark.parametrize(
    ("message_type", "payload"),
    [
        (RPSMessage, b""),
        (Regular1BSMessage, b"\x01\x02"),
        (Regular4BSMessage, b"\x01\x02\x03"),
    ],
)
def test_esp2_to_esp3_rejects_invalid_radio_payload_length(message_type, payload):
    message = message_type(ADDRESS, STATUS, payload, False)

    assert ESP3SerialCommunicator.convert_esp2_to_esp3_message(message) is None


def test_esp2_to_esp3_rejects_invalid_address_length():
    message = RPSMessage(b"\x01\x02\x03", STATUS, b"\x30", False)

    assert ESP3SerialCommunicator.convert_esp2_to_esp3_message(message) is None


@pytest.mark.parametrize(
    ("rorg", "data"),
    [
        (RORG.RPS, [RORG.RPS, 0x30, *ADDRESS]),
        (RORG.BS1, [RORG.BS1, 0x38, *ADDRESS, STATUS, 0x00]),
        (RORG.BS4, [RORG.BS4, 0x01, 0x02, 0x03, 0x08, *ADDRESS, STATUS, 0x00]),
    ],
)
def test_esp3_to_esp2_rejects_invalid_radio_payload_length(rorg, data):
    packet = _decode_esp3_frame(Packet(PACKET.RADIO, data=data))

    assert ESP3SerialCommunicator.convert_esp3_to_esp2_message(packet) is None


def test_esp3_to_esp2_returns_none_for_unknown_rorg():
    packet = _decode_esp3_frame(
        Packet(PACKET.RADIO, data=[0x01, 0x02, *ADDRESS, STATUS])
    )

    assert ESP3SerialCommunicator.convert_esp3_to_esp2_message(packet) is None


def test_esp3_to_esp2_treats_missing_optional_data_as_incoming():
    packet = _decode_esp3_frame(
        Packet(PACKET.RADIO, data=[RORG.RPS, 0x30, *ADDRESS, STATUS], optional=[])
    )

    message = ESP3SerialCommunicator.convert_esp3_to_esp2_message(packet)

    assert message is not None
    assert message.outgoing is False


def test_esp2_to_esp3_returns_none_for_generic_esp2_message():
    assert (
        ESP3SerialCommunicator.convert_esp2_to_esp3_message(ESP2Message(b""))
        is None
    )


def test_mgw_lan_rps_command_from_home_assistant_issue_219_is_esp3_radio():
    """Regression test for grimmpp/home-assistant-eltako#219."""
    message = RPSMessage(
        b"\xfe\xca\x78\xe8",
        0x30,
        b"\x70",
        True,
    )

    packet = ESP3SerialCommunicator.convert_esp2_to_esp3_message(message)

    assert packet.packet_type == PACKET.RADIO
    assert packet.data == [RORG.RPS, 0x70, 0xFE, 0xCA, 0x78, 0xE8, 0x30]
    assert packet.optional == [
        PACKET.RADIO_SUB_TEL,
        0xFF,
        0xFF,
        0xFF,
        0xFF,
        0xFF,
        0x00,
    ]


def test_successful_esp3_ack_is_not_reported_as_conversion_error(caplog):
    """Regression test for the benign ACK warning in home-assistant-eltako#185/#204."""
    callbacks = []
    communicator = ESP3SerialCommunicator(
        filename=None,
        callback=callbacks.append,
        esp2_translation_enabled=True,
    )
    packet = _decode_esp3_frame(Packet(PACKET.RESPONSE, data=[RETURN_CODE.OK]))

    communicator._ESP3SerialCommunicator__callback_wrapper(packet)

    assert callbacks == []
    assert "Cannot convert to esp2 message" not in caplog.text
