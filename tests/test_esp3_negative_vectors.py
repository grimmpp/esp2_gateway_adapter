from pathlib import Path

import pytest

from eltakobus.message import (
    ESP2Message,
    ParseError,
    RPSMessage,
    Regular1BSMessage,
    Regular4BSMessage,
)
from enocean.protocol.constants import PARSE_RESULT
from enocean.protocol.packet import Packet

from src.esp3_serial_com import ESP3SerialCommunicator


ESP2_PARSERS = {
    "ESP2Message": ESP2Message,
    "RPSMessage": RPSMessage,
    "Regular1BSMessage": Regular1BSMessage,
    "Regular4BSMessage": Regular4BSMessage,
}

ESP3_PARSE_RESULTS = {
    "INCOMPLETE": PARSE_RESULT.INCOMPLETE,
    "CRC_MISMATCH": PARSE_RESULT.CRC_MISMATCH,
    "OK": PARSE_RESULT.OK,
}


def _read_vectors(filename):
    vector_file = Path(__file__).with_name(filename)
    for line in vector_file.read_text(encoding="ascii").splitlines():
        if line and not line.startswith("#"):
            yield line.split("|")


ESP2_NEGATIVE_VECTORS = tuple(_read_vectors("esp2_negative_vectors.txt"))
ESP3_NEGATIVE_VECTORS = tuple(_read_vectors("esp3_negative_vectors.txt"))


@pytest.mark.parametrize(
    ("name", "parser_name", "frame_hex"),
    ESP2_NEGATIVE_VECTORS,
    ids=[vector[0] for vector in ESP2_NEGATIVE_VECTORS],
)
def test_invalid_esp2_wire_telegrams_are_rejected(name, parser_name, frame_hex):
    parser = ESP2_PARSERS[parser_name]

    with pytest.raises(ParseError):
        parser.parse(bytes.fromhex(frame_hex))


@pytest.mark.parametrize(
    ("name", "expected_result_name", "frame_hex"),
    ESP3_NEGATIVE_VECTORS,
    ids=[vector[0] for vector in ESP3_NEGATIVE_VECTORS],
)
def test_esp3_negative_wire_telegrams_are_rejected_or_ignored(
    name, expected_result_name, frame_hex
):
    expected_result = ESP3_PARSE_RESULTS[expected_result_name]
    status, _remaining, packet = Packet.parse_msg(bytearray.fromhex(frame_hex))

    assert status == expected_result, name
    if expected_result == PARSE_RESULT.OK:
        assert packet is not None, name
        assert ESP3SerialCommunicator.convert_esp3_to_esp2_message(packet) is None
    else:
        assert packet is None, name
