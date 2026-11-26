#!/usr/bin/env python3
"""
space_patcher.py — NUX Mighty Space firmware patcher for NAM support.

Applies Neural Amp Modeler (NAM) hooks to the NUX Mighty Space V3.0.4 firmware,
following the approach proven by the mighty-nam project on the sibling Mighty Plug Pro.

Both devices use the same NXP MIMXRT1176 (ARM Cortex-M7) chip, the same NUX DFU
container format, and firmware that is 98.95% identical.  The difference is that
all 15 hook points fall in the 173 KB device-specific region, so each address must
be re-mapped for the Space.

CONTAINER FORMAT — NUX DFU v2
----------------------------------------------------------------------
The .bin file is NOT a raw firmware image; it is a stream of 540-byte USB HID
records packed into the BINA section.  There are no MD5/Fletcher-32/CRC-32 fields
in the outer container header — the only integrity field is the 32-bit file-size
word at offset 0x08.  Patching is done in-place: firmware bytes are replaced within
page records; total file size never changes so the size field stays valid.

Layout (all offsets are file offsets):
  0x000-0x007  "NUX DFU\\x02" magic (8 bytes)
  0x008        Total file size, LE u32 — sole container integrity field
  0x00C        Format version = 2, LE u32
  0x010        USB VID = 0x9527, LE u16
  0x012        USB PID = 0xC157, LE u16
  0x014        Device name string, null-padded (256 bytes)
  0x224-0x22B  TEXT section entry: "TEXT" + LE size + LE offset
  0x230-0x23B  BINA section entry: "BINA" + LE size + LE offset  ← firmware
  0x23C-0x247  EXTR section entry: "EXTR" + LE size + LE offset  ← 256 zeros
  ...zeros...
  0x3BC        BINA payload begins — 27 793 HID records × 540 bytes each:
    Record 0 (setup):  byte[2]=0x00, byte[3]=0x01; identity @ +28 (XOR 0xFF);
                       payload size @ +52 (big-endian u32)
    Records 1-27792 (pages):  byte[2]=0x00, byte[3]=0x04; page index @ +12 (BE
                       u32, 0xFFFFFFFF on last); 512 bytes firmware data @ +28
  0xE50598     TEXT payload: 243 bytes of release notes (multilingual)
  0xE5068B     EXTR payload: 256 bytes, all zeros

SPACE IDENTITY  : SPACEDFU20241014
PAYLOAD SIZE    : 14 229 504 bytes = 0xD92000 (27 792 × 512)
PAGE COUNT      : 27 792

HOW TO PATCH
----------------------------------------------------------------------
  1. For firmware payload byte at offset F:
       page_num  = F // 512
       in_page   = F % 512
       file_off  = 0x3BC + (page_num + 1) * 540 + 28 + in_page
  2. Modify container.data[file_off] in place.
  3. Write modified container to output file.  Total size is unchanged.

No outer checksum fields need recalculation.  Per-record structure (opcode,
page index) is preserved because we only touch the 512-byte data region.

Usage:
  python3 space_patcher.py <stock.bin> <hooks.json> <output.bin> [--dry-run]
  python3 space_patcher.py --verify <firmware.bin> [--hooks hooks.json]
"""

import argparse
import hashlib
import json
import struct
import sys
from pathlib import Path

# ─── Container constants ──────────────────────────────────────────────────────

MAGIC                  = b'NUX DFU\x02'
BINA_PAYLOAD_OFFSET    = 0x3BC        # First HID record starts here (file offset)
RECORD_SIZE            = 540          # Bytes per HID record
RECORD_HEADER_SIZE     = 28           # Header within each record
RECORD_DATA_SIZE       = 512          # Firmware data per record (540 − 28)
SETUP_OPCODE           = 0x01         # setup record: byte[3]
PAGE_OPCODE            = 0x04         # page records: byte[3]
IDENTITY_OFFSET        = 28           # In setup record header
IDENTITY_XOR           = 0xFF
IDENTITY_LEN           = 16
PAYLOAD_SIZE_OFFSET    = 52           # In setup record (big-endian u32)
PAGE_INDEX_OFFSET      = 12           # In page record header (big-endian u32)
PAGE_LAST_INDEX        = 0xFFFFFFFF

SPACE_IDENTITY         = b'SPACEDFU20241014'
EXPECTED_PAYLOAD_SIZE  = 14_229_504   # 0xD92000

# Section directory positions in the file header
TEXT_DIR_OFFSET        = 0x224
BINA_DIR_OFFSET        = 0x230
EXTR_DIR_OFFSET        = 0x23C

# Confidence levels eligible for patching
PATCH_CONFIDENCES      = {'HIGH', 'VERIFIED', 'MEDIUM-HIGH'}

# Stock SHA-256 for verification reference
STOCK_CONTAINER_SHA256 = '6694103e6d8dd5c98bc2cfae39a7132ed5d6e80a4f9a924da2082fd416d4e2c7'
STOCK_PAYLOAD_SHA256   = '29f0fa18c68ceadc75deff77b9203744869b7352dfec1dd3235cd96eabb9e930'


# ─── Container parser / writer ────────────────────────────────────────────────

class ContainerError(Exception):
    pass


class NuxContainer:
    """
    Parses and writes NUX DFU firmware containers.

    After parsing, the full file is in self.data (bytearray).  Callers may
    modify self.data in place or use write_payload() to update firmware bytes,
    then call save() to write the result.
    """

    def __init__(self, path: Path):
        self.path = path
        self.data  = bytearray(path.read_bytes())
        self._parse()

    # ── parsing ──────────────────────────────────────────────────────────────

    def _parse(self):
        d = self.data

        # Magic
        if d[:8] != MAGIC:
            raise ContainerError(f"Bad magic: {d[:8]!r} (expected {MAGIC!r})")

        # File size (the only outer integrity field)
        self.total_size = struct.unpack_from('<I', d, 8)[0]
        if self.total_size != len(d):
            raise ContainerError(
                f"File size mismatch: header says {self.total_size}, "
                f"actual {len(d)}"
            )

        self.format_version = struct.unpack_from('<I', d, 0xC)[0]
        self.usb_vid        = struct.unpack_from('<H', d, 0x10)[0]
        self.usb_pid        = struct.unpack_from('<H', d, 0x12)[0]
        self.device_name    = (
            d[0x14:0x114].split(b'\x00')[0].decode('ascii', errors='replace')
        )

        # Section directory — each entry is: 4-byte tag + LE-u32 size + LE-u32 offset
        self.text_section = self._parse_section(TEXT_DIR_OFFSET, b'TEXT')
        self.bina_section = self._parse_section(BINA_DIR_OFFSET, b'BINA')
        self.extr_section = self._parse_section(EXTR_DIR_OFFSET, b'EXTR')

        # BINA payload
        boff  = self.bina_section['offset']
        bsize = self.bina_section['size']

        if boff != BINA_PAYLOAD_OFFSET:
            raise ContainerError(f"BINA at unexpected file offset {boff:#x}")
        if bsize % RECORD_SIZE != 0:
            raise ContainerError(
                f"BINA size {bsize} is not divisible by record size {RECORD_SIZE}"
            )

        self.num_records = bsize // RECORD_SIZE

        # Setup record (record 0)
        setup = d[BINA_PAYLOAD_OFFSET : BINA_PAYLOAD_OFFSET + RECORD_SIZE]
        if setup[2] != 0x00 or setup[3] != SETUP_OPCODE:
            raise ContainerError(
                f"Bad setup record opcode bytes: {setup[2]:#04x} {setup[3]:#04x}"
            )

        identity_raw  = bytes(setup[IDENTITY_OFFSET : IDENTITY_OFFSET + IDENTITY_LEN])
        self.identity = bytes(b ^ IDENTITY_XOR for b in identity_raw)

        self.payload_size = struct.unpack_from('>I', setup, PAYLOAD_SIZE_OFFSET)[0]

        expected_pages = self.payload_size // RECORD_DATA_SIZE
        if self.num_records != expected_pages + 1:
            raise ContainerError(
                f"Record count {self.num_records} inconsistent with payload size "
                f"{self.payload_size} bytes (expected {expected_pages + 1} records)"
            )
        self.page_count = expected_pages

    def _parse_section(self, pos: int, expected_tag: bytes) -> dict:
        d   = self.data
        tag = bytes(d[pos : pos + 4])
        if tag != expected_tag:
            raise ContainerError(
                f"Expected section tag {expected_tag!r} at 0x{pos:x}, found {tag!r}"
            )
        size   = struct.unpack_from('<I', d, pos + 4)[0]
        offset = struct.unpack_from('<I', d, pos + 8)[0]
        return {'tag': tag, 'size': size, 'offset': offset}

    # ── payload extraction / repacking ────────────────────────────────────────

    def extract_payload(self) -> bytearray:
        """
        Extract the 14 229 504-byte firmware payload from page records.

        Each page record is 540 bytes: 28-byte header + 512 bytes firmware data.
        Records are numbered 1..page_count in the BINA section (record 0 is setup).
        """
        d       = self.data
        payload = bytearray(self.payload_size)
        for i in range(self.page_count):
            rec_off = BINA_PAYLOAD_OFFSET + (i + 1) * RECORD_SIZE
            src     = rec_off + RECORD_HEADER_SIZE
            payload[i * RECORD_DATA_SIZE : (i + 1) * RECORD_DATA_SIZE] = (
                d[src : src + RECORD_DATA_SIZE]
            )
        return payload

    def write_payload(self, payload: (bytes, bytearray)):
        """
        Write a patched payload back into the page records (in-place).

        Total file size is unchanged; the file-size header field stays valid.
        No outer checksum fields need recalculation — there are none.
        """
        if len(payload) != self.payload_size:
            raise ValueError(
                f"Payload size mismatch: got {len(payload)}, "
                f"expected {self.payload_size}"
            )
        d = self.data
        for i in range(self.page_count):
            rec_off = BINA_PAYLOAD_OFFSET + (i + 1) * RECORD_SIZE
            dst     = rec_off + RECORD_HEADER_SIZE
            src_off = i * RECORD_DATA_SIZE
            d[dst : dst + RECORD_DATA_SIZE] = (
                payload[src_off : src_off + RECORD_DATA_SIZE]
            )

    # ── convenience ──────────────────────────────────────────────────────────

    @staticmethod
    def payload_offset_to_file(payload_off: int) -> int:
        """Convert a firmware payload byte offset → file offset."""
        page_num     = payload_off // RECORD_DATA_SIZE
        byte_in_page = payload_off % RECORD_DATA_SIZE
        return (
            BINA_PAYLOAD_OFFSET
            + (page_num + 1) * RECORD_SIZE
            + RECORD_HEADER_SIZE
            + byte_in_page
        )

    def patch_bytes(self, payload_off: int, data: bytes):
        """Patch bytes at a payload offset directly into self.data (no extract/repack)."""
        for i, b in enumerate(data):
            file_off = self.payload_offset_to_file(payload_off + i)
            self.data[file_off] = b

    def read_bytes_at(self, payload_off: int, length: int) -> bytes:
        """Read bytes from the payload (via page records) without full extraction."""
        result = bytearray(length)
        for i in range(length):
            file_off   = self.payload_offset_to_file(payload_off + i)
            result[i]  = self.data[file_off]
        return bytes(result)

    def save(self, out_path: Path):
        out_path.write_bytes(self.data)

    def sha256_container(self) -> str:
        return hashlib.sha256(self.data).hexdigest()

    def sha256_payload(self) -> str:
        """SHA-256 of the extracted payload (slow — extracts all pages)."""
        return hashlib.sha256(self.extract_payload()).hexdigest()


# ─── Hook application (stub mode) ─────────────────────────────────────────────

# Hook stub sizes (bytes) — matches mighty-nam Plug Pro sizes; will be used to
# size the BL/B.W instructions once target addresses are known.
_HOOK_SIZES = {
    'amp_process':     8,
    'amp_init':        10,
    'bank_service':    8,
    'codec_startup':   4,
    'active_dispatch': 8,
    'audio_callback':  8,
    'version_resp':    8,
    'cmd_dispatch':    4,
    'irq_trampoline':  4,
    'color_cycling':   8,
    'dwt_reset':       4,
    'button_handler':  10,
    'preset_select':   8,
}

def _thumb2_nop_fill(size: int) -> bytes:
    """
    ARM Thumb-2 NOP fill.  16-bit NOP = 0x00 0xBF (LE half-word BF00).
    For odd sizes (shouldn't happen with Thumb-2) pad with 0x00.
    WARNING: writing NOPs at critical hooks will hang the firmware.
             Stub mode currently preserves original bytes — see apply_hooks_stub().
    """
    if size % 2 != 0:
        raise ValueError(f"Hook size {size} is not 16-bit aligned")
    return b'\x00\xBF' * (size // 2)


def apply_hooks_stub(
    container: NuxContainer,
    hooks: dict,
    dry_run: bool = False,
) -> list:
    """
    Framework stub: logs hook locations and original bytes.  Does NOT modify
    the firmware — real ARM Thumb-2 BL/B.W instructions will be inserted here
    once injection-region target addresses are confirmed.

    Returns a list of patch records for the caller to log / store.
    """
    patches = []

    for name, hook in hooks.items():
        confidence = hook.get('confidence', '')
        space_off  = int(hook['sp_offset'], 16)
        size       = _HOOK_SIZES.get(name, 4)

        if confidence not in PATCH_CONFIDENCES:
            patches.append({
                'name':       name,
                'offset':     space_off,
                'size':       size,
                'confidence': confidence,
                'action':     'SKIPPED',
                'reason':     f'confidence={confidence} not in {PATCH_CONFIDENCES}',
                'original':   container.read_bytes_at(space_off, size).hex(),
            })
            continue

        orig = container.read_bytes_at(space_off, size)

        # TODO: when injection regions are populated with NAM engine code,
        # replace the stub below with the actual ARM Thumb-2 encoding:
        #
        #   For a 4-byte BL/B.W (Thumb-2 32-bit branch):
        #     target_flash = 0x30040000 + injection_region_start
        #     imm = target_flash - (hook_flash + 4)  # PC-relative, +4 for pipeline
        #     encode as T1 BL (two 16-bit half-words)
        #
        # For now: preserve original bytes (non-destructive stub).
        stub = orig   # NO-OP: keeps firmware runnable and stock-identical

        if not dry_run:
            # container.patch_bytes(space_off, stub)  # Uncomment when stub != orig
            pass

        patches.append({
            'name':       name,
            'offset':     space_off,
            'offset_hex': f'0x{space_off:08X}',
            'size':       size,
            'confidence': confidence,
            'action':     'STUB_LOGGED' if dry_run else 'STUB_APPLIED',
            'original':   orig.hex(),
            'stub':       stub.hex(),
            'notes':      hook.get('notes', ''),
        })

        status = "DRY-RUN" if dry_run else "STUB"
        print(
            f"  [{status}] {name:20s} @{space_off:#010x} "
            f"size={size}B conf={confidence}: orig={orig.hex()}"
        )

    return patches


def mark_injection_regions(
    container: NuxContainer,
    injection_regions: dict,
    dry_run: bool = False,
) -> list:
    """
    Mark injection regions with a distinctive fill so a hex editor shows them
    clearly.  Real NAM engine code will overwrite these bytes during the full
    build.  Uses 0xDE 0xAD repeated (not valid Thumb-2 — will fault if reached).

    In stock firmware these regions contain retired NUX amp model code (dead
    code that's never called).  Marking them makes the patch boundaries visible.
    """
    MARKER = b'\xDE\xAD'
    marks  = []

    for name, region in injection_regions.items():
        start = int(region['sp_start'], 16)
        end   = int(region['sp_end'], 16)
        size  = end - start

        orig_sample = container.read_bytes_at(start, min(8, size))

        fill = (MARKER * ((size + 1) // 2))[:size]
        if not dry_run:
            container.patch_bytes(start, fill)

        status = "DRY-RUN" if dry_run else "MARKED"
        print(
            f"  [{status}] {name:20s} @{start:#010x}-{end:#010x} "
            f"({size} bytes): first 8 orig bytes = {orig_sample.hex()}"
        )

        marks.append({
            'name':    name,
            'start':   start,
            'end':     end,
            'size':    size,
            'action':  'MARK_LOGGED' if dry_run else 'MARK_APPLIED',
            'fill':    MARKER.hex() + '...',
            'orig_sample': orig_sample.hex(),
        })

    return marks


# ─── Verification ─────────────────────────────────────────────────────────────

class CheckResult:
    PASS = 'PASS'
    FAIL = 'FAIL'
    WARN = 'WARN'
    INFO = 'INFO'


def _check(label: str, value: str, status: str) -> dict:
    return {'label': label, 'value': value, 'status': status}


def verify_container(
    container: NuxContainer,
    hooks: dict     = None,
    injection_regions: dict = None,
    expect_stock: bool = True,
) -> tuple[list, list, list]:
    """
    Validate a firmware container.

    Returns (checks, errors, warnings).  'checks' is a list of dicts with
    keys label/value/status.  'errors' and 'warnings' are plain strings.

    expect_stock=True  → injection regions should contain original code,
                          hook sites should have original ARM instructions.
    expect_stock=False → injection regions may contain NAM code or fill,
                          hook sites should have branch instructions.
    """
    checks   = []
    errors   = []
    warnings = []

    # 1. Magic & format
    checks.append(_check("Magic", MAGIC.decode('latin-1'), CheckResult.PASS))

    # 2. File size (the only outer integrity field)
    if container.total_size == len(container.data):
        checks.append(_check(
            "File size",
            f"{container.total_size:,} bytes ({container.total_size:#x})",
            CheckResult.PASS,
        ))
    else:
        errors.append(
            f"File size field {container.total_size} != actual {len(container.data)}"
        )
        checks.append(_check("File size", "MISMATCH", CheckResult.FAIL))

    # 3. Device identity
    if container.identity == SPACE_IDENTITY:
        checks.append(_check(
            "Identity", container.identity.decode(), CheckResult.PASS
        ))
    else:
        warnings.append(
            f"Identity {container.identity!r} ≠ {SPACE_IDENTITY!r}"
        )
        checks.append(_check(
            "Identity",
            container.identity.decode('ascii', errors='replace'),
            CheckResult.WARN,
        ))

    # 4. Payload size
    if container.payload_size == EXPECTED_PAYLOAD_SIZE:
        checks.append(_check(
            "Payload size",
            f"{container.payload_size:,} bytes ({container.payload_size:#x})",
            CheckResult.PASS,
        ))
    else:
        errors.append(
            f"Payload size {container.payload_size} ≠ {EXPECTED_PAYLOAD_SIZE}"
        )
        checks.append(_check("Payload size", "WRONG", CheckResult.FAIL))

    # 5. Page count
    checks.append(_check(
        "Page count",
        f"{container.page_count} pages = "
        f"{container.page_count * RECORD_DATA_SIZE / 1024 / 1024:.2f} MB",
        CheckResult.PASS,
    ))

    # 6. EXTR section (should be all zeros per spec)
    extr     = container.extr_section
    extr_data = container.data[extr['offset'] : extr['offset'] + extr['size']]
    if all(b == 0 for b in extr_data):
        checks.append(_check(
            "EXTR section", f"256 bytes, all zeros", CheckResult.PASS
        ))
    else:
        warnings.append("EXTR section is not all zeros")
        checks.append(_check("EXTR section", "not all zeros", CheckResult.WARN))

    # 7. USB identifiers
    vid_ok = container.usb_vid == 0x9527
    pid_ok = container.usb_pid == 0xC157
    if vid_ok and pid_ok:
        checks.append(_check(
            "USB VID/PID",
            f"VID=0x{container.usb_vid:04X} PID=0x{container.usb_pid:04X}",
            CheckResult.PASS,
        ))
    else:
        warnings.append(
            f"Unexpected USB IDs: VID={container.usb_vid:#06x} PID={container.usb_pid:#06x}"
        )
        checks.append(_check("USB VID/PID", "unexpected", CheckResult.WARN))

    # 8. Sample page record structure
    sample_errors = 0
    for i in [0, 100, 1000, container.page_count - 1]:
        rec_off  = BINA_PAYLOAD_OFFSET + (i + 1) * RECORD_SIZE
        rec      = container.data[rec_off : rec_off + RECORD_SIZE]
        if rec[2] != 0x00 or rec[3] != PAGE_OPCODE:
            sample_errors += 1
        expected_idx = PAGE_LAST_INDEX if i == container.page_count - 1 else i
        actual_idx   = struct.unpack_from('>I', rec, PAGE_INDEX_OFFSET)[0]
        if actual_idx != expected_idx:
            sample_errors += 1
    if sample_errors == 0:
        checks.append(_check(
            "Page record structure", "sampled 4 records — all valid", CheckResult.PASS
        ))
    else:
        errors.append(f"{sample_errors} page record header errors detected")
        checks.append(_check(
            "Page record structure", f"{sample_errors} errors", CheckResult.FAIL
        ))

    # 9. SHA-256 against known stock values
    sha = container.sha256_container()
    if sha == STOCK_CONTAINER_SHA256:
        checks.append(_check(
            "Container SHA-256", sha[:16] + "… [stock]", CheckResult.PASS
        ))
    else:
        checks.append(_check(
            "Container SHA-256",
            sha[:16] + "… [not stock — patched or different version]",
            CheckResult.INFO,
        ))

    # 10. Hook and injection-region checks (optional)
    if hooks and injection_regions:
        for region_name, region in injection_regions.items():
            start = int(region['sp_start'], 16)
            end   = int(region['sp_end'],   16)
            size  = end - start
            sample = container.read_bytes_at(start, min(size, 32))
            all_z  = all(b == 0x00  for b in sample)
            all_f  = all(b == 0xFF  for b in sample)
            is_de_ad = sample[:2] == b'\xDE\xAD'

            if expect_stock:
                # Stock: region should have original retired code (not blank, not markers)
                if not all_z and not all_f and not is_de_ad:
                    checks.append(_check(
                        f"Region {region_name}",
                        f"contains original retired code ({size} bytes) ✓",
                        CheckResult.PASS,
                    ))
                else:
                    warnings.append(
                        f"Region {region_name} looks patched/cleared in what claims to be stock"
                    )
                    checks.append(_check(
                        f"Region {region_name}",
                        "not original retired code — already patched?",
                        CheckResult.WARN,
                    ))
            else:
                # Patched: region should contain injected ARM code or fill markers
                if not all_z and not all_f:
                    label = "NAM code" if not is_de_ad else "stub fill marker (DE AD)"
                    checks.append(_check(
                        f"Region {region_name}",
                        f"contains {label} ({size} bytes)",
                        CheckResult.INFO,
                    ))
                else:
                    warnings.append(
                        f"Region {region_name}: still empty — NAM code not yet injected"
                    )
                    checks.append(_check(
                        f"Region {region_name}", "empty — NAM code not injected", CheckResult.WARN
                    ))

        for name, hook in hooks.items():
            conf   = hook.get('confidence', '')
            method = hook.get('method', '')
            if conf not in PATCH_CONFIDENCES:
                continue
            off  = int(hook['sp_offset'], 16)
            size = _HOOK_SIZES.get(name, 4)
            b    = container.read_bytes_at(off, size)
            all_z = all(x == 0 for x in b)
            all_f = all(x == 0xFF for x in b)

            # Determine if this is a byte-table entry vs ARM code.
            # Thumb-2 instructions are always 2-byte aligned; odd offsets are table data.
            # context_pattern matches also land in tables, not guaranteed code.
            is_table_entry = (off % 2 != 0) or (method == 'context_pattern')

            if expect_stock:
                if not all_z and not all_f:
                    checks.append(_check(
                        f"Hook {name}",
                        f"@{off:#010x}: {b.hex()} (original)",
                        CheckResult.PASS,
                    ))
                elif is_table_entry:
                    # Zeros are plausible in a command dispatch table
                    warnings.append(
                        f"Hook {name} @{off:#x} is all-zero — table entry may be "
                        f"empty or offset needs Ghidra verification"
                    )
                    checks.append(_check(
                        f"Hook {name}",
                        f"@{off:#010x}: {b.hex()} (table entry — zeros plausible)",
                        CheckResult.WARN,
                    ))
                else:
                    errors.append(
                        f"Hook {name} @{off:#x} has unexpected zero/FF bytes in stock firmware"
                    )
                    checks.append(_check(
                        f"Hook {name}", "empty in stock firmware?!", CheckResult.FAIL
                    ))
            else:
                checks.append(_check(
                    f"Hook {name}",
                    f"@{off:#010x}: {b.hex()}",
                    CheckResult.INFO,
                ))

    return checks, errors, warnings


def _print_report(checks: list, errors: list, warnings: list):
    col = {
        CheckResult.PASS: '\033[32m',
        CheckResult.FAIL: '\033[31m',
        CheckResult.WARN: '\033[33m',
        CheckResult.INFO: '\033[36m',
    }
    reset = '\033[0m'

    print()
    print("=" * 70)
    print("  VERIFICATION REPORT")
    print("=" * 70)
    for c in checks:
        s   = c['status']
        clr = col.get(s, '')
        print(f"  {clr}[{s:4s}]{reset}  {c['label']}: {c['value']}")
    print("-" * 70)

    if errors:
        print(f"\n  {col[CheckResult.FAIL]}ERRORS ({len(errors)}):{reset}")
        for e in errors:
            print(f"    • {e}")

    if warnings:
        print(f"\n  {col[CheckResult.WARN]}WARNINGS ({len(warnings)}):{reset}")
        for w in warnings:
            print(f"    • {w}")

    if not errors and not warnings:
        print(f"\n  {col[CheckResult.PASS]}All checks passed. Container is valid.{reset}")
    elif not errors:
        print(f"\n  {col[CheckResult.WARN]}No hard errors; {len(warnings)} warning(s).{reset}")
    else:
        print(
            f"\n  {col[CheckResult.FAIL]}{len(errors)} error(s), {len(warnings)} warning(s).{reset}"
        )

    print("=" * 70)
    print()
    return len(errors) == 0


# ─── CLI ──────────────────────────────────────────────────────────────────────

def cmd_patch(args):
    stock_path  = Path(args.stock)
    hooks_path  = Path(args.hooks)
    out_path    = Path(args.output)
    dry_run     = args.dry_run

    if not stock_path.exists():
        sys.exit(f"ERROR: stock firmware not found: {stock_path}")
    if not hooks_path.exists():
        sys.exit(f"ERROR: hooks file not found: {hooks_path}")

    print(f"\nNUX Mighty Space Firmware Patcher")
    print(f"  Stock    : {stock_path}")
    print(f"  Hooks    : {hooks_path}")
    print(f"  Output   : {out_path}")
    print(f"  Mode     : {'DRY-RUN (no file written)' if dry_run else 'PATCH'}")
    print()

    # Load and validate stock container
    print("Parsing stock container …")
    try:
        container = NuxContainer(stock_path)
    except ContainerError as e:
        sys.exit(f"ERROR: {e}")

    print(f"  Identity : {container.identity.decode()}")
    print(f"  Payload  : {container.payload_size:,} bytes, {container.page_count} pages")
    print(f"  Device   : {container.device_name}")

    # Load hooks — the JSON may be a flat dict (hooks + injection regions mixed,
    # injection regions keyed with '_inject_' prefix) or a nested dict with
    # 'hooks' and 'injection_regions' sub-dicts.
    with hooks_path.open() as f:
        hook_data = json.load(f)

    if 'hooks' in hook_data:
        hooks             = hook_data['hooks']
        injection_regions = hook_data.get('injection_regions', {})
        metadata          = hook_data.get('metadata', {})
    else:
        hooks             = {k: v for k, v in hook_data.items() if not k.startswith('_inject_')}
        injection_regions = {k: v for k, v in hook_data.items() if k.startswith('_inject_')}
        metadata          = {}

    print(f"\nHooks loaded: {len(hooks)} total")
    eligible = {n: h for n, h in hooks.items() if h.get('confidence') in PATCH_CONFIDENCES}
    print(f"  Eligible (confidence in {PATCH_CONFIDENCES}): {len(eligible)}")

    # Apply hook stubs
    print(f"\nApplying hook stubs …")
    patches = apply_hooks_stub(container, hooks, dry_run=dry_run)

    # Mark injection regions
    print(f"\nMarking injection regions …")
    marks = mark_injection_regions(container, injection_regions, dry_run=dry_run)

    # Write output
    if not dry_run:
        container.save(out_path)
        out_sha = hashlib.sha256(out_path.read_bytes()).hexdigest()
        print(f"\nWritten: {out_path} ({out_path.stat().st_size:,} bytes)")
        print(f"  SHA-256: {out_sha}")
    else:
        print(f"\nDRY-RUN complete — no file written.")

    # Summary
    applied  = sum(1 for p in patches if p['action'] not in ('SKIPPED', 'STUB_LOGGED'))
    skipped  = sum(1 for p in patches if p['action'] == 'SKIPPED')
    print(f"\nSummary:")
    print(f"  Hooks applied : {applied}")
    print(f"  Hooks skipped : {skipped}")
    print(f"  Regions marked: {len(marks)}")
    print()
    print("NOTE: This is framework mode — hook stubs preserve original bytes.")
    print("      Next step: populate injection regions with compiled NAM engine,")
    print("      then update apply_hooks_stub() with actual BL/B.W encodings.")

    return 0


def cmd_verify(args):
    fw_path = Path(args.firmware)
    if not fw_path.exists():
        sys.exit(f"ERROR: firmware file not found: {fw_path}")

    hooks             = None
    injection_regions = None

    if args.hooks:
        hp = Path(args.hooks)
        if hp.exists():
            with hp.open() as f:
                hook_data = json.load(f)
            if 'hooks' in hook_data:
                hooks             = hook_data['hooks']
                injection_regions = hook_data.get('injection_regions', {})
            else:
                hooks             = {k: v for k, v in hook_data.items() if not k.startswith('_inject_')}
                injection_regions = {k: v for k, v in hook_data.items() if k.startswith('_inject_')}
        else:
            print(f"WARNING: hooks file {hp} not found — skipping hook/region checks")

    print(f"\nNUX Mighty Space Firmware Verifier")
    print(f"  File     : {fw_path}  ({fw_path.stat().st_size:,} bytes)")
    sha_on_disk = hashlib.sha256(fw_path.read_bytes()).hexdigest()
    print(f"  SHA-256  : {sha_on_disk}")

    stock_flag = sha_on_disk == STOCK_CONTAINER_SHA256
    if stock_flag:
        print(f"  Recognized as: STOCK V3.0.4")
        expect_stock = True
    else:
        print(f"  Recognized as: PATCHED or UNKNOWN")
        expect_stock = not getattr(args, 'patched', False)
        # Default: if SHA doesn't match stock, treat as patched
        expect_stock = False

    # Allow explicit override
    if getattr(args, 'expect_stock', None) is not None:
        expect_stock = args.expect_stock

    print()

    try:
        container = NuxContainer(fw_path)
    except ContainerError as e:
        print(f"\nFATAL: Container parse failed: {e}")
        sys.exit(1)

    print(f"  Identity : {container.identity.decode('ascii', errors='replace')}")
    print(f"  Payload  : {container.payload_size:,} bytes, {container.page_count} pages")

    checks, errors, warnings = verify_container(
        container,
        hooks=hooks,
        injection_regions=injection_regions,
        expect_stock=expect_stock,
    )

    ok = _print_report(checks, errors, warnings)
    return 0 if ok else 1


def main():
    # Two modes, dispatched by --verify flag presence.
    #
    #   Verify mode:
    #     space_patcher.py --verify <firmware.bin> [--hooks space-hooks.json]
    #
    #   Patch mode:
    #     space_patcher.py <stock.bin> <hooks.json> <output.bin> [--dry-run]

    if '--verify' in sys.argv:
        p = argparse.ArgumentParser(
            prog='space_patcher.py --verify',
            description='Verify a NUX Mighty Space firmware container.',
        )
        p.add_argument('--verify',  metavar='FIRMWARE', required=True,
                       help='Firmware .bin to verify')
        p.add_argument('--hooks',   metavar='HOOKS_JSON',
                       help='Hook address JSON for region/hook checks (optional)')
        args = p.parse_args()

        class VerifyArgs:
            firmware     = args.verify
            hooks        = args.hooks
            expect_stock = None   # auto-detect from SHA-256

        return cmd_verify(VerifyArgs())

    # Patch mode
    p = argparse.ArgumentParser(
        description='Patch NUX Mighty Space firmware for NAM support.',
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
Examples:
  # Verify stock firmware (all structure checks should pass):
  python3 space_patcher.py --verify NGA30W_V3.0.4.bin --hooks space-hooks.json

  # Dry-run patch — parse and log, write nothing:
  python3 space_patcher.py NGA30W_V3.0.4.bin space-hooks.json patched.bin --dry-run

  # Patch and write output:
  python3 space_patcher.py NGA30W_V3.0.4.bin space-hooks.json patched.bin
""",
    )
    p.add_argument('stock',   help='Stock NGA30W_V3.0.4.bin')
    p.add_argument('hooks',   help='Hook address JSON (space-hooks.json)')
    p.add_argument('output',  help='Output patched .bin path')
    p.add_argument('--dry-run', action='store_true',
                   help='Parse and log patches but do not write any file')

    if len(sys.argv) == 1:
        p.print_help()
        print()
        print("Quick verify: python3 space_patcher.py --verify <firmware.bin>")
        sys.exit(0)

    args = p.parse_args()
    return cmd_patch(args)


if __name__ == '__main__':
    sys.exit(main() or 0)
