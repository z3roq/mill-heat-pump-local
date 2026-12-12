import unittest
from unittest.mock import AsyncMock

from custom_components.mill_heat_pump.protocol import (
    GENERIC,
    Pump,
    decode,
    encode,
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
