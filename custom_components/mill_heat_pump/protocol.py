"""Local Gree V1/V2 client for the Mill MHP7400."""

import asyncio
import base64
import json
import re
import socket

from cryptography.exceptions import InvalidTag
from cryptography.hazmat.primitives.ciphers import Cipher, algorithms, modes
from cryptography.hazmat.primitives.ciphers.aead import AESGCM
from cryptography.hazmat.primitives.padding import PKCS7

from .fields import FIELDS

GENERIC = b"a3K8Bx%2r8Y7#xDh"
# Fixed wire parameters required by the Gree V2 firmware.
V2_GENERIC = b"{yxAHAY_Lm6pbC/<"
IV = b"\x54\x40\x78\x44\x49\x67\x5a\x51\x6c\x5e\x63\x13"
AAD = b"qualcomm-test"
FAST = "Pow Mod WdSpd SetTem TemSen EnvTem DFPoint TemsSenOut Defrost FaultDisplay AllErr ElcP CompressorFqy CompressorTem InEvaTem OutEvaTem mode".split()
SWITCHES = {
    "Lig": 1,
    "Air": 1,
    "Health": 1,
    "Blo": 1,
    "Quiet": 2,
    "Tur": 1,
    "SvSt": 1,
    "StHt": 1,
    "SwhSlp": 1,
    "Buzzer_ON_OFF": 0,
    "LigSen": 1,
    "UvcControl": 1,
    "AntiDirectBlow": 1,
    "ChildLock": 1,
    "AutoClean": 1,
}
LIMITS = {k: range(2) for k in SWITCHES}
LIMITS.update(
    Pow=range(2),
    Mod=range(5),
    WdSpd=range(6),
    SetTem=range(16, 31),
    TemUn=range(1),
    TemRec=range(1),
    SwingLfRig=range(7),
    SwUpDn=range(12),
    SlpMod=range(2),
    SwhSlp=range(4),
    Quiet=(0, 2),
    AssHt=range(3),
    Dmod=(0, 1, 2, 15),
    Dwet=range(14),
)


def encode(data, key):
    pad = PKCS7(128).padder()
    enc = Cipher(algorithms.AES(key), modes.ECB()).encryptor()
    raw = json.dumps(data, separators=(",", ":")).encode()
    return base64.b64encode(
        enc.update(pad.update(raw) + pad.finalize()) + enc.finalize()
    ).decode()


def decode(packet, key):
    dec = Cipher(algorithms.AES(key), modes.ECB()).decryptor()
    pad = PKCS7(128).unpadder()
    raw = dec.update(base64.b64decode(packet["pack"])) + dec.finalize()
    return json.loads(pad.update(raw) + pad.finalize())


def encode_v2(data, key):
    raw = json.dumps(data, separators=(",", ":")).encode()
    sealed = AESGCM(key).encrypt(IV, raw, AAD)
    return {
        "pack": base64.b64encode(sealed[:-16]).decode(),
        "tag": base64.b64encode(sealed[-16:]).decode(),
    }


def decode_v2(packet, key):
    payload = base64.b64decode(packet["pack"], validate=True)
    tag = base64.b64decode(packet.get("tag", ""), validate=True)
    if len(tag) != 16:
        raise ValueError("Invalid Gree V2 tag length")
    try:
        return json.loads(AESGCM(key).decrypt(IV, payload + tag, AAD))
    except InvalidTag as exc:
        raise ValueError("Invalid Gree V2 response") from exc


def parse(data, cols):
    names, values = data["cols"], data["dat"]
    if (
        data.get("r") != 200
        or "Pow" not in names
        or not set(names) <= set(cols)
        or len(names) != len(set(names))
    ):
        raise ValueError("Invalid status")
    return dict(zip(names, values, strict=True))


class Pump:
    def __init__(self, host, mac=None):
        self.host, self.mac, self.key = host, mac, None
        self.lock = asyncio.Lock()
        self.snapshot = {}
        self.v2 = False

    async def request(self, body=None):
        # Discovery still uses V1 even on V2 controllers.
        v2 = body is not None and self.v2
        key = self.key or (V2_GENERIC if v2 else GENERIC)
        packet = {"t": "scan"}
        if body is not None:
            data = {**body, "mac": self.mac}
            if v2 and body["t"] == "bind":
                data["cid"] = self.mac
            packet = {
                "cid": "app",
                "uid": 0,
                "i": int(self.key is None),
                "tcid": self.mac,
                "t": "pack",
            }
            packet.update(encode_v2(data, key) if v2 else {"pack": encode(data, key)})
        loop = asyncio.get_running_loop()
        with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as sock:
            sock.setblocking(False)
            await loop.sock_connect(sock, (self.host, 7000))
            await loop.sock_sendall(sock, json.dumps(packet).encode())
            raw = await asyncio.wait_for(loop.sock_recv(sock, 8192), 3)
        data = (decode_v2 if v2 else decode)(json.loads(raw), key)
        if self.mac and data.get("mac", self.mac).lower() != self.mac:
            raise ValueError("Device mismatch")
        return data

    async def connect(self):
        self.key = None
        info = await self.request()
        mac = info["mac"].lower()
        if not re.fullmatch("[0-9a-f]{12}", mac) or self.mac and self.mac != mac:
            raise ValueError("Unexpected device")
        self.mac = mac
        self.v2 = info.get("ver") == "V3.4.M" or str(info.get("hid", "")).endswith(
            "U-WB05RT13V1.45.bin"
        )
        self.key = (await self.request({"t": "bind", "uid": 0}))["key"].encode()

    async def read(self, cols):
        for attempt in range(2):
            try:
                return parse(await self.request({"t": "status", "cols": cols}), cols)
            except TimeoutError:
                if attempt:
                    raise

    async def poll(self, full):
        async with self.lock:
            try:
                if not self.key:
                    await self.connect()
                result = await self.read(FAST)
                if full:
                    rest = [k for k in FIELDS if k not in FAST]
                    for i in range(0, len(rest), 16):
                        await asyncio.sleep(0.2)
                        result.update(await self.read(["Pow", *rest[i : i + 16]]))
                # Never mix a cached fraction or temperature with a new sample.
                previous = (
                    {}
                    if full
                    else {
                        k: v
                        for k, v in self.snapshot.items()
                        if k not in {"TemSen", "EnvTem", "DFPoint", "mode"}
                    }
                )
                self.snapshot = {**previous, **result}
                return self.snapshot
            except Exception:
                self.key = None
                raise

    async def write(self, changes):
        async with self.lock:
            if (
                not self.key
                or not changes
                or any(
                    k not in self.snapshot
                    or v not in LIMITS.get(k, ())
                    or type(v) is not int
                    for k, v in changes.items()
                )
            ):
                raise ValueError("Unsupported setting")
            try:
                await self.request(
                    {
                        "t": "cmd",
                        "sub": self.mac,
                        "opt": list(changes),
                        "p": list(changes.values()),
                    }
                )
            except TimeoutError:
                pass
            await asyncio.sleep(0.7)
            state = await self.read(list(dict.fromkeys(["Pow", *changes])))
            self.snapshot = {**self.snapshot, **state}
            if any(state.get(k) != v for k, v in changes.items()):
                raise ValueError("Device did not confirm setting")
