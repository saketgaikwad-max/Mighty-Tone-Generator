#!/usr/bin/env python3
"""Read-only BLE check of which SPCNAM01 build is running (no writes to amp state).

Sends only: version query F0 43 58 00 F7, NP page 0, NP page 1.
  NP 0 == 0x4E4C4B31 ('NLK1')  -> any V5 build (r6+)
  NP 1 == 0x7FF                -> r23 (r9..r22 report 1)
  version [4..11] == SPCNAM01  -> r23 version hook
Usage: python3 fw_check_r23.py   (pip install bleak)
"""
import asyncio, sys
from bleak import BleakScanner, BleakClient

CHAR = "7772E5DB-3868-4112-A1A9-F2669D106BF3"
VERSION = bytes([0xF0, 0x43, 0x58, 0x00, 0xF7])


def np_req(page):
    return bytes([0xF0, 0x43, 0x58, 0x70, 0x04, 0x02, 0x4E, 0x50, page, 0xF7])


def ble_frame(sysex):
    return bytes([0x80, 0x80]) + sysex[:-1] + bytes([0x80, 0xF7])


class Rx:
    """BLE-MIDI 1.0: drop each packet's header byte and every timestamp byte (a byte >= 0x80
    that is followed by a status byte). Reassembles SysEx across notifications."""

    def __init__(self):
        self.stream, self.cur, self.msgs = bytearray(), None, []

    def feed(self, _, data):
        b = bytes(data)[1:]
        i = 0
        while i < len(b):
            x = b[i]
            if x & 0x80 and i + 1 < len(b) and b[i + 1] & 0x80 and x not in (0xF0, 0xF7):
                i += 1
                continue
            if x == 0xF0:
                self.cur = bytearray([x])
            elif self.cur is not None:
                if x & 0x80 and x != 0xF7:
                    pass
                else:
                    self.cur.append(x)
                if x == 0xF7:
                    self.msgs.append(bytes(self.cur)); self.cur = None
            i += 1


def np_value(msgs, page):
    for m in msgs:
        if m[:7] == bytes([0xF0, 0x43, 0x58, 0x70, 0x04, 0x02, 0x01]) and len(m) >= 15 and m[7] == page:
            return m[8], sum(m[9 + i] << (7 * i) for i in range(5))
    return None, None


async def main():
    amp = None
    for d in await BleakScanner.discover(timeout=6.0):
        n = (d.name or "").upper()
        if "MIGHTY" in n or "NUX NGA" in n:
            amp = d; break
    if not amp:
        sys.exit("Amp not found (powered on, not connected to another app?)")
    print(f"Found {amp.name}")
    rx = Rx()
    async with BleakClient(amp) as c:
        await c.start_notify(CHAR, rx.feed)
        await asyncio.sleep(1.0)
        for req in (VERSION, np_req(0), np_req(1)):
            await c.write_gatt_char(CHAR, ble_frame(req), response=False)
            await asyncio.sleep(0.8)
        await c.stop_notify(CHAR)

    ver = next((m for m in rx.msgs if m[:4] == bytes([0xF0, 0x43, 0x58, 0x10])), None)
    tag = ver[4:12].decode('ascii', 'replace') if ver else None
    print(f"version reply: {ver.hex() if ver else 'NONE'}")
    print(f"  [4..11] = {tag!r}  product [36..43] = {ver[36:44].decode('ascii', 'replace')!r}" if ver and len(ver) >= 44 else "")
    e0, v0 = np_value(rx.msgs, 0); e1, v1 = np_value(rx.msgs, 1)
    print(f"NP 0: err={e0} value={'NONE' if v0 is None else hex(v0)}")
    print(f"NP 1: err={e1} value={'NONE' if v1 is None else hex(v1)}")
    if v0 != 0x4E4C4B31:
        print("=> Not V5 (stock firmware, or the N protocol is unreachable)")
    elif v1 == 0x7FF:
        print("=> r23 is running" + ("" if tag == "SPCNAM01" else " (but the version reply did NOT carry SPCNAM01 over BLE)"))
    else:
        print("=> V5 r6..r22 is running; r23 was not written")


asyncio.run(main())
