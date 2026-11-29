# Changelog

## [0.2.24] - 2026-11-29

### Fixed

- Keep the serial reader alive when a consumer callback raises an exception.
- Keep parsing failures from terminating the serial communication thread.
- Distinguish transient serial read errors from a missing serial device.

### Tests

- Add regression coverage for failing callbacks and device-read error handling.
- Add regression coverage for MGW-LAN outgoing RPS telegrams and successful ESP3 ACKs reported by `home-assistant-eltako#185`, `#204`, and `#219`.

## [0.2.23] - 2026-11-29

### Fixed

- [#5](https://github.com/grimmpp/esp2_gateway_adapter/issues/5): preserve incomplete ESP3 frames across TCP reads and clear buffered data when reconnecting.
- [#1](https://github.com/grimmpp/esp2_gateway_adapter/issues/1): include the ESP3 RADIO_ERP1 security-level byte when converting ESP2 radio telegrams.
- [#3](https://github.com/grimmpp/esp2_gateway_adapter/issues/3): convert 4BS teach-in telegrams and safely ignore unsupported MSC/D1 and secured ESP3 radio telegrams.
- [#2](https://github.com/grimmpp/esp2_gateway_adapter/issues/2): tolerate empty and transiently failing serial reads without entering a reconnect loop.
- Validate radio packet lengths and dispatch response conversion only for response packets.
- Share TCP socket handling across ESP2/ESP3 and reset buffered data on reconnect.
- Define the shared TCP communicator interface in its own module.

### Tests

- Add TCP fragmentation, multi-frame, keep-alive, and reconnect regression tests.
- Add ESP2/ESP3 conversion, negative-vector, MSC/D1, and serial-read regression tests.
