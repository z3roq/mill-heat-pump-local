import unittest
from unittest.mock import AsyncMock

from custom_components.mill_heat_pump.protocol import (
    GENERIC,
    Pump,
    decode,
    decode_v2,
    encode,
    encode_v2,
    parse,
)


class TestProtocol(unittest.IsolatedAsyncioTestCase):
    def test_cipher(self):
        data = {"Pow": 1}
        self.assertEqual(decode({"pack": encode(data, GENERIC)}, GENERIC), data)

    def test_malformed(self):
        for cols in [[], ["Pow", "Pow"], ["Pow", "Mod"]]:
            with self.assertRaises(ValueError):
                parse({"r": 200, "cols": cols, "dat": [1]}, ["Pow", "Mod"])

    async def test_confirmation(self):
        p = Pump("localhost")
        p.snapshot = {"Pow": 0, "TemSen": 60}
        p.key = GENERIC
        p.request = AsyncMock(
            side_effect=[
                {},
                {"r": 200, "cols": ["Pow"], "dat": [1]},
                {},
                {"r": 200, "cols": ["Pow"], "dat": [1]},
            ]
        )
        for bad in [{"TemSen": 0}, {"Pow": 2}, {"Mod": 1}, {}]:
            with self.assertRaises(ValueError):
                await p.write(bad)
        p.request.assert_not_called()
        await p.write({"Pow": 1})
        self.assertEqual(p.snapshot["Pow"], 1)
        with self.assertRaises(ValueError):
            await p.write({"Pow": 0})

    async def test_timeout_retry(self):
        p = Pump("localhost")
        p.request = AsyncMock(
            side_effect=[TimeoutError(), {"r": 200, "cols": ["Pow"], "dat": [1]}]
        )
        self.assertEqual(await p.read(["Pow"]), {"Pow": 1})
        self.assertEqual(p.request.await_count, 2)

    def test_v2_authentication(self):
        data = {"t": "status", "cols": ["Pow"]}
        packet = encode_v2(data, GENERIC)
        self.assertEqual(decode_v2(packet, GENERIC), data)
        for tag in ("", "AAAAAAAAAAAAAAAAAAAAAA=="):
            with self.assertRaises(ValueError):
                decode_v2({**packet, "tag": tag}, GENERIC)

    async def test_protocol_selection(self):
        pump = Pump("localhost")
        for version, v2 in (("V3.4.M", True), ("V3.0.0", False)):
            pump.request = AsyncMock(
                side_effect=[
                    {"mac": "112233445566", "ver": version},
                    {"key": "0123456789abcdef"},
                ]
            )
            await pump.connect()
            self.assertEqual(pump.v2, v2)
