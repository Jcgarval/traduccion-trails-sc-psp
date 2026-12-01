"""Extract and reinsert dialogue/text from ED6 SC scena scripts (.bin in map4 containers).

Work-in-progress: currently supports header parsing and extraction of text-bearing
opcodes (ChrTalk, NpcTalk, AnonymousTalk, Menu, SetChrName) by scanning the code
region from function entry points. No-op reinsertion verifies byte-identical output.

This is a pragmatic tool, not a full ED6SC disassembler. It relies on the known
operand formats from ED6SC (ZhenjianYang/EDDecompiler) for most opcodes.
"""

from __future__ import annotations

import argparse
import json
import struct
import sys
from dataclasses import asdict, dataclass
from pathlib import Path

from common import iter_container_payloads, parse_container_header
from lz import LzError, compress_entry, decompress_entry

SCN_INFO_MAXIMUM = 6

# Opcode names from ED6SC
OP_EXIT_THREAD = 0x00
OP_RETURN = 0x01
OP_JC = 0x02
OP_JUMP = 0x03
OP_SWITCH = 0x04
OP_CALL = 0x05
OP_NEW_SCENE = 0x06
OP_ANONYMOUS_TALK = 0x54
OP_CHR_TALK = 0x5B
OP_NPC_TALK = 0x5C
OP_MENU = 0x5D
OP_SET_CHR_NAME = 0x60

OP_SIZES = {
    "B": 1, "b": 1, "C": 1, "c": 1,
    "W": 2, "H": 2, "h": 2, "w": 2,
    "I": 4, "L": 4, "i": 4, "l": 4,
    "O": 2,  # offset
}

# ED6SC opcode -> operand format string, or None for special handler.
OP_TABLE: dict[int, str | None] = {
    0x00: '', 0x01: '', 0x02: None, 0x03: 'O', 0x04: None, 0x05: 'CH',
    0x06: None, 0x07: '', 0x08: 'I', 0x09: 'L', 0x0A: 'L', 0x0B: 'iic',
    0x0C: 'ii', 0x0D: '', 0x0E: 'I', 0x0F: 'LLBWB', 0x10: 'BB', 0x11: 'BBBLLL',
    0x12: 'LLL', 0x13: 'W', 0x14: 'LLLBL', 0x15: 'L', 0x16: None, 0x17: '',
    0x18: '', 0x19: 'B', 0x1A: 'B', 0x1B: 'BBW', 0x1C: 'BBW', 0x1D: 'B',
    0x1E: '', 0x1F: 'BL', 0x20: 'L', 0x21: '', 0x22: 'WBB', 0x23: 'W',
    0x24: 'WB', 0x25: 'WLLLLLBL', 0x26: 'H', 0x27: '', 0x28: None, 0x29: None,
    0x2A: None, 0x2B: 'WW', 0x2C: 'WW', 0x2D: 'BBB', 0x2E: 'BB', 0x2F: '',
    0x30: 'B', 0x31: 'BBW', 0x32: 'BW', 0x33: 'BW', 0x34: 'BW', 0x35: 'BW',
    0x36: 'BW', 0x37: None, 0x38: 'BW', 0x39: 'BW', 0x3A: 'H', 0x3B: 'H',
    0x3C: 'H', 0x3D: 'H', 0x3E: 'Wh', 0x3F: 'Wh', 0x40: 'WB', 0x41: 'BWB',
    0x42: 'B', 0x43: 'WBBW', 0x44: 'WB', 0x45: None, 0x46: None, 0x47: 'WW',
    0x48: '', 0x49: 'CH', 0x4A: 'WC', 0x4B: 'WC', 0x4C: '', 0x4D: None,
    0x4E: '', 0x4F: None, 0x50: '', 0x51: None, 0x52: 'W', 0x53: 'W',
    0x54: 'S', 0x55: '', 0x56: 'B', 0x57: 'WWWS', 0x58: '', 0x59: '',
    0x5A: 'hhhh', 0x5B: 'WS', 0x5C: 'WSS', 0x5D: 'hhhcS', 0x5E: 'W',
    0x5F: 'W', 0x60: 'S', 0x61: 'W', 0x62: 'WLIBBLB', 0x63: 'W', 0x64: 'BW',
    0x65: 'BW', 0x66: 'W', 0x67: 'iiii', 0x68: 'W', 0x69: 'WL', 0x6A: 'W',
    0x6B: 'ii', 0x6C: 'ii', 0x6D: 'iiii', 0x6E: 'ii', 0x6F: 'Wi', 0x70: 'WL',
    0x71: 'WW', 0x72: 'WW', 0x73: 'W', 0x74: 'WLW', 0x75: 'BLB',
    0x76: 'WLWLLLBB', 0x77: 'BBBBL', 0x78: 'BBB', 0x79: 'BW', 0x7A: 'BW',
    0x7B: '', 0x7C: 'LLLL', 0x7D: 'BWWW', 0x7E: 'WWWBL', 0x7F: 'BS',
    0x80: 'BBWiiihhhiiiwiiii', 0x81: 'BBBSLLLWWWLLLL', 0x82: 'BB', 0x83: 'BB',
    0x84: 'B', 0x85: 'W', 0x86: 'WH', 0x87: 'WH', 0x88: 'Wiiih', 0x89: 'Wiiih',
    0x8A: 'WWH', 0x8B: 'WLLW', 0x8C: 'Whh', 0x8D: 'Wiiiii', 0x8E: 'WLLLLB',
    0x8F: 'WLLLLB', 0x90: 'WLLLLB', 0x91: 'WLLLLB', 0x92: 'WWLLB',
    0x93: 'WWLLB', 0x94: 'BWWLLB', 0x95: 'WLLLLL', 0x96: 'WLLLLL',
    0x97: 'WLLLLW', 0x98: None, 0x99: 'WBBL', 0x9A: 'WW', 0x9B: 'WW',
    0x9C: 'WW', 0x9D: 'WW', 0x9E: 'WLLLL', 0x9F: 'WBBBBL', 0xA0: 'WBBBL',
    0xA1: 'WW', 0xA2: 'W', 0xA3: 'W', 0xA4: 'BB', 0xA5: 'W', 0xA6: 'W',
    0xA7: 'WW', 0xA8: 'BBBBB', 0xA9: 'B', 0xAA: '', 0xAB: '', 0xAC: 'W',
    0xAD: 'LWWL', 0xAE: 'L', 0xAF: 'BW', 0xB0: 'WB', 0xB1: 'S', 0xB2: 'BBW',
    0xB3: 'BSWW', 0xB4: 'B', 0xB5: 'B', 0xB6: 'WB', 0xB7: 'B', 0xB8: 'WW',
    0xB9: 'BW', 0xBA: 'BB', 0xBB: 'BBL', 0xBC: 'BBW', 0xBD: '', 0xBE: 'BBWWWBiiiiii',
    0xBF: 'BBHH', 0xC0: 'BLLLLLLLL', 0xC1: 'BBL', 0xC2: '', 0xC3: 'W',
    0xC4: 'BL', 0xC5: 'BWWWWWWWWWWWWLBS', 0xC6: 'BBiii', 0xC7: 'BBB',
    0xC8: 'WWSBW', 0xC9: None, 0xCA: 'BBL', 0xCB: 'B', 0xCC: None, 0xCD: 'W',
    0xCE: None, 0xCF: 'WBS', 0xD0: 'ii', 0xD1: 'hiiii', 0xD2: 'LLB',
    0xD3: 'B', 0xD4: 'BB', 0xD5: 'BB', 0xD6: 'B', 0xD7: 'Bih', 0xD8: 'BW',
    0xD9: None, 0xDA: '', 0xDB: '', 0xDC: '', 0xDD: '', 0xDE: 'S', 0xDF: 'S',
    0xE0: 'BBBBBBBBBBBBB', 0xE1: 'BB', 0xE2: 'BBB', 0xE3: 'BBBB',
    0xE4: 'BBB', 0xE5: 'BBB', 0xE6: 'B', 0xE7: 'BSBL', 0xE8: 'BBBB',
    0xE9: 'B', 0xEA: 'BBBB', 0xEB: 'BB',
}


@dataclass
class ScnHeader:
    map_name: str
    location: str
    map_index: int
    map_default_bgm: int
    flags: int
    entry_function_index: int
    included_scenario: list[int]
    reserved: int
    scn_info: list[tuple[int, int]]
    string_table_offset: int
    header_end_offset: int
    func_table_offset: int
    func_table_size: int


def _read_cstr(data: bytes, offset: int, length: int) -> str:
    raw = data[offset : offset + length]
    return raw.split(b"\x00", 1)[0].decode("ascii", "replace")


def parse_header(data: bytes) -> ScnHeader:
    if len(data) < 0x64:
        raise ValueError("script too short for header")
    map_name = _read_cstr(data, 0x00, 10)
    location = _read_cstr(data, 0x0A, 14)
    map_index, map_bgm, flags, entry_func = struct.unpack_from("<HHHH", data, 0x18)
    included = list(struct.unpack_from("<8I", data, 0x20))
    reserved = struct.unpack_from("<H", data, 0x40)[0]
    scn_info = []
    for i in range(SCN_INFO_MAXIMUM):
        off, sz = struct.unpack_from("<HH", data, 0x42 + i * 4)
        scn_info.append((off, sz))
    str_off = struct.unpack_from("<H", data, 0x5A)[0]
    hdr_end = struct.unpack_from("<I", data, 0x5C)[0]
    func_off = struct.unpack_from("<H", data, 0x60)[0]
    func_sz = struct.unpack_from("<H", data, 0x62)[0]
    return ScnHeader(
        map_name, location, map_index, map_bgm, flags, entry_func,
        included, reserved, scn_info, str_off, hdr_end, func_off, func_sz,
    )


def function_offsets(data: bytes, hdr: ScnHeader) -> list[int]:
    count = hdr.func_table_size // 2
    return [struct.unpack_from("<H", data, hdr.func_table_offset + i * 2)[0] for i in range(count)]


# --- ScpString parsing ---

# Control codes with extra data bytes (beyond the code byte itself)
SCP_EXTRA = {
    0x07: 1,  # COLOR: 1 byte
    0x1F: 2,  # ITEM: u16
}


def parse_scp_string(data: bytes, pos: int) -> tuple[bytes, str]:
    """Read ScpString at pos, return (raw_bytes_including_nul, decoded_text).

    Decoded text keeps printable ASCII/latin1 as-is and encodes control codes as
    <0xNN> / <0xNN:HH> / <0x1F:HHHH> tokens so round-trip is unambiguous.
    """
    start = pos
    parts: list[str] = []
    while pos < len(data):
        b = data[pos]
        pos += 1
        if b == 0x00:
            break
        if b < 0x20:
            extra = SCP_EXTRA.get(b, 0)
            if pos + extra > len(data):
                raise ValueError(f"truncated ScpString control 0x{b:02x} at {pos-1:#x}")
            arg = data[pos : pos + extra]
            pos += extra
            if extra == 0:
                parts.append(f"<0x{b:02X}>")
            else:
                parts.append(f"<0x{b:02X}:{arg.hex().upper()}>")
        else:
            # Keep printable bytes; preserve high bytes as hex tokens to be safe.
            if 0x20 <= b <= 0x7E or b in (0x09,):  # 0x09 handled above (<0x20)
                parts.append(chr(b))
            else:
                parts.append(f"<0x{b:02X}>")
    raw = data[start:pos]
    return raw, "".join(parts)


def encode_scp_text(text: str) -> bytes:
    """Encode decoded text back to ScpString bytes (including trailing NUL)."""
    out = bytearray()
    i = 0
    while i < len(text):
        ch = text[i]
        if ch == "<" and text.startswith("<0x", i):
            end = text.index(">", i)
            token = text[i + 1 : end]  # 0xNN or 0xNN:HHHH
            if ":" in token:
                code_s, arg_s = token.split(":", 1)
                out.append(int(code_s, 16))
                out.extend(bytes.fromhex(arg_s))
            else:
                out.append(int(token, 16))
            i = end + 1
        else:
            out.append(ord(ch) & 0xFF)
            i += 1
    if not out or out[-1] != 0x00:
        out.append(0x00)
    return bytes(out)


# --- Expression parsing (minimal skipper) ---

EXPR_END = 0x01
EXPR_PUSH_LONG = 0x00
EXPR_TEST_SCENA_FLAGS = 0x1E
EXPR_GET_RESULT = 0x1F
EXPR_PUSH_VALUE_INDEX = 0x20
EXPR_GET_CHR_WORK = 0x21
EXPR_RAND = 0x22
EXPR_23 = 0x23
EXPR_EXEC_OP = 0x1C


class ScriptWalkError(ValueError):
    pass


def skip_expression(data: bytes, pos: int) -> int:
    while pos < len(data):
        op = data[pos]
        pos += 1
        if op == EXPR_END:
            return pos
        if op == EXPR_PUSH_LONG:
            pos += 4
        elif op in (EXPR_TEST_SCENA_FLAGS, EXPR_GET_RESULT):
            pos += 2
        elif op in (EXPR_PUSH_VALUE_INDEX, EXPR_23):
            pos += 1
        elif op == EXPR_GET_CHR_WORK:
            pos += 3  # u16 + u8
        elif op == EXPR_RAND:
            pass
        elif op == EXPR_EXEC_OP:
            # inline instruction
            pos = skip_instruction(data, pos)
        else:
            # Most ops are stack-only (no inline args)
            if op > 0x23:
                raise ScriptWalkError(f"unknown expr op 0x{op:02x} at {pos-1:#x}")
    raise ScriptWalkError("unterminated expression")


def skip_scp_string(data: bytes, pos: int) -> int:
    raw, _ = parse_scp_string(data, pos)
    return pos + len(raw)


def _read_u16(data: bytes, pos: int) -> int:
    return struct.unpack_from("<H", data, pos)[0]


def skip_instruction(data: bytes, pos: int) -> int:
    """Advance past one instruction starting at pos. Returns new pos."""
    if pos >= len(data):
        raise ScriptWalkError(f"walk past end at {pos:#x}")
    opcode = data[pos]
    pos += 1
    fmt = OP_TABLE.get(opcode)
    if fmt is None:
        return _skip_special(data, pos, opcode)
    return _skip_format(data, pos, fmt, opcode)


def _skip_format(data: bytes, pos: int, fmt: str, opcode: int) -> int:
    for ch in fmt:
        if ch == 'S':
            pos = skip_scp_string(data, pos)
        elif ch in OP_SIZES:
            pos += OP_SIZES[ch]
        else:
            raise ScriptWalkError(f"unknown format char {ch!r} in op 0x{opcode:02x}")
    return pos


def _skip_special(data: bytes, pos: int, opcode: int) -> int:
    # pos is after opcode byte
    if opcode == 0x02:  # Jc: E, O
        pos = skip_expression(data, pos)
        pos += 2  # offset
    elif opcode == 0x04:  # Switch: E, W count, (W,W)*count, W default
        pos = skip_expression(data, pos)
        count = _read_u16(data, pos); pos += 2
        pos += count * 4  # optionid u16, offset u16
        pos += 2  # default offset
    elif opcode == 0x06:  # NewScene: L C C C (ED6SC: "LCCC")
        pos += 4 + 1 + 1 + 1
    elif opcode == 0x16:  # scp_16: B, if 2 then LLLL
        opr1 = data[pos]; pos += 1
        if opr1 == 2:
            pos += 16
    elif opcode == 0x28:  # scp_28: WB + var
        pos += 2  # W
        opr2 = data[pos]; pos += 1
        if opr2 in (1, 2): pos += 2
        elif opr2 in (3, 4): pos += 1
    elif opcode == 0x29:  # scp_29: WB + var
        pos += 2
        opr2 = data[pos]; pos += 1
        pos += 2 if opr2 == 1 else 1
    elif opcode == 0x2A:  # scp_2a: W... until 0xFFFF or 0xC entries
        for _ in range(0xC):
            v = _read_u16(data, pos); pos += 2
            if v == 0xFFFF:
                break
    elif opcode == 0x37:  # scp_37: BB + maybe B
        pos += 1  # B
        opr2 = data[pos]; pos += 1
        if 0x7F <= opr2 <= 0x87:
            pos += 1
    elif opcode in (0x45, 0x46):  # QueueWorkItem / QueueWorkItem2: WWB + block
        pos += 2 + 2  # target, tid
        length = data[pos]; pos += 1
        if length != 0:
            extra = 1 if opcode == 0x45 else 4  # ExitThread / Yield+Jump
            pos += length + extra
    elif opcode == 0x4D:  # RunExpression: W E
        pos += 2
        pos = skip_expression(data, pos)
    elif opcode == 0x4F:  # scp_4f: B E
        pos += 1
        pos = skip_expression(data, pos)
    elif opcode == 0x51:  # scp_51: W B E
        pos += 2 + 1
        pos = skip_expression(data, pos)
    elif opcode == 0x98:  # scp_98: B + var
        opr1 = data[pos]; pos += 1
        if opr1 == 0: pos += 2
        elif opr1 == 1: pos += 12
        else: pos += 7  # WLB
    elif opcode == 0xC9:  # scp_c9: BB, W*opr2, then W... until FFFF
        pos += 1
        opr2 = data[pos]; pos += 1
        pos += 2 * opr2
        while True:
            v = _read_u16(data, pos); pos += 2
            if v == 0xFFFF:
                break
    elif opcode == 0xCC:  # scp_cc: BB + var
        opr1 = data[pos]; pos += 1
        pos += 1  # second B
        if opr1 == 0: pos += 5  # WWB
        elif opr1 == 1: pos = skip_scp_string(data, pos)
    elif opcode == 0xCE:  # scp_ce: B E
        pos += 1
        pos = skip_expression(data, pos)
    elif opcode == 0xD9:  # scp_d9: B, maybe S
        opr1 = data[pos]; pos += 1
        if opr1 == 0:
            pos = skip_scp_string(data, pos)
    else:
        raise ScriptWalkError(f"unhandled special opcode 0x{opcode:02x} at {pos-1:#x}")
    return pos


# --- Text extraction ---

TEXT_OP_NAMES = {
    0x54: 'AnonymousTalk',
    0x57: 'OP_57',  # WWWS
    0x5B: 'ChrTalk',
    0x5C: 'NpcTalk',
    0x5D: 'Menu',
    0x60: 'SetChrName',
    0x7F: 'LoadEffect',  # BS
    0xB1: 'OP_B1',
    0xB3: 'PlayMovie',  # BSWW
    0xC5: 'OP_C5',
    0xCF: 'OP_CF',
    0xDE: 'OP_DE',
    0xDF: 'OP_DF',
    0xE7: 'OP_E7',
}


def _fmt_has_s(fmt: str | None) -> bool:
    return bool(fmt and 'S' in fmt)


def extract_text(data: bytes, hdr: ScnHeader) -> list[dict]:
    entries: list[dict] = []
    funcs = function_offsets(data, hdr)
    # Walk code region by following function starts in file order; also scan linearly
    # between HeaderEndOffset and FuncTableOffset to catch any gaps? Safer: walk
    # sequentially from HeaderEndOffset to FuncTableOffset, but we need to be able
    # to parse all opcodes. We'll walk by function boundaries.
    code_end = hdr.func_table_offset
    # Build ordered unique function starts within code range
    starts = sorted(set(f for f in funcs if hdr.header_end_offset <= f < code_end))
    if not starts or starts[0] != hdr.header_end_offset:
        starts = [hdr.header_end_offset] + [s for s in starts if s != hdr.header_end_offset]
    # Add code_end as sentinel
    boundaries = starts + [code_end]
    for i in range(len(boundaries) - 1):
        pos = boundaries[i]
        end = boundaries[i + 1]
        if pos >= end:
            continue
        _walk_region(data, pos, end, entries)
    return entries


def _walk_region(data: bytes, pos: int, end: int, entries: list[dict]) -> None:
    while pos < end:
        op_pos = pos
        opcode = data[pos]
        pos += 1
        fmt = OP_TABLE.get(opcode)
        try:
            if fmt is None:
                pos = _extract_special(data, pos, opcode, op_pos, entries)
            else:
                pos = _extract_format(data, pos, fmt, opcode, op_pos, entries)
        except ScriptWalkError as e:
            # Record failure and stop this region - better loud than corrupt
            entries.append({
                '_error': str(e), 'opcode': opcode, 'offset': op_pos,
            })
            return
        if pos <= op_pos:
            entries.append({'_error': f'no progress at {op_pos:#x} op 0x{opcode:02x}', 'offset': op_pos})
            return


def _extract_format(data: bytes, pos: int, fmt: str, opcode: int, op_pos: int, entries: list[dict]) -> int:
    strings: list[dict] = []
    for ch in fmt:
        if ch == 'S':
            s_start = pos
            raw, text = parse_scp_string(data, pos)
            pos += len(raw)
            strings.append({'offset': s_start, 'length': len(raw), 'raw_hex': raw.hex(), 'text': text})
        elif ch in OP_SIZES:
            pos += OP_SIZES[ch]
        else:
            raise ScriptWalkError(f"unknown fmt char {ch!r} op 0x{opcode:02x} at {op_pos:#x}")
    if strings:
        entries.append({
            'opcode': f'0x{opcode:02X}',
            'name': TEXT_OP_NAMES.get(opcode, f'OP_{opcode:02X}'),
            'offset': op_pos,
            'end_offset': pos,
            'instruction_hex': data[op_pos:pos].hex(),
            'strings': strings,
        })
    return pos


def _extract_special(data: bytes, pos: int, opcode: int, op_pos: int, entries: list[dict]) -> int:
    # For special handlers, we skip but also capture S in CC/D9
    if opcode == 0xCC:
        opr1 = data[pos]; pos += 1
        pos += 1
        if opr1 == 1:
            s_start = pos
            raw, text = parse_scp_string(data, pos)
            pos += len(raw)
            entries.append({
                'opcode': f'0x{opcode:02X}', 'name': 'OP_CC', 'offset': op_pos,
                'end_offset': pos, 'instruction_hex': data[op_pos:pos].hex(),
                'strings': [{'offset': s_start, 'length': len(raw), 'raw_hex': raw.hex(), 'text': text}],
            })
            return pos
        if opr1 == 0: pos += 5
        return pos
    if opcode == 0xD9:
        opr1 = data[pos]; pos += 1
        if opr1 == 0:
            s_start = pos
            raw, text = parse_scp_string(data, pos)
            pos += len(raw)
            entries.append({
                'opcode': f'0x{opcode:02X}', 'name': 'OP_D9', 'offset': op_pos,
                'end_offset': pos, 'instruction_hex': data[op_pos:pos].hex(),
                'strings': [{'offset': s_start, 'length': len(raw), 'raw_hex': raw.hex(), 'text': text}],
            })
            return pos
        return pos
    # No other special handler currently emits text; just skip
    return _skip_special(data, pos, opcode)


# --- Reinsertion ---


def _gather_replacements(entries: list[dict]) -> list[tuple[int, int, bytes]]:
    replacements = []
    for e in entries:
        if '_error' in e:
            continue
        for s in e.get('strings', []):
            raw = bytes.fromhex(s['raw_hex'])
            _dec_raw, decoded_text = parse_scp_string(raw, 0)
            if s['text'] != decoded_text:
                raw = encode_scp_text(s['text'])
            replacements.append((s['offset'], s['length'], raw))
    replacements.sort(key=lambda r: r[0])
    return replacements


def reinsert_text(data: bytes, entries: list[dict], *, allow_length_change: bool = False) -> bytes:
    replacements = _gather_replacements(entries)
    # fast path: identical
    same = all(len(r[2]) == r[1] and data[r[0]:r[0]+r[1]] == r[2] for r in replacements)
    if same:
        return bytes(data)
    any_len_change = any(len(r[2]) != r[1] for r in replacements)
    if any_len_change and not allow_length_change:
        for off, orig_len, new_raw in replacements:
            if len(new_raw) != orig_len:
                raise ScriptWalkError(
                    f"length change at {off:#x}: {orig_len} -> {len(new_raw)} bytes. "
                    "Offset fixup not implemented; pass allow_length_change/fixup mode."
                )
    if not any_len_change:
        out = bytearray(data)
        for off, orig_len, new_raw in replacements:
            out[off:off+orig_len] = new_raw
        return bytes(out)
    return _reinsert_with_fixup(data, entries, replacements)


def _reinsert_with_fixup(data: bytes, entries: list[dict], replacements: list[tuple[int,int,bytes]]) -> bytes:
    hdr = parse_header(data)
    refs = collect_offsets(data, hdr)
    # Build shift map: for each byte position, how many bytes added before it.
    # replacements are sorted by offset, non-overlapping expected.
    delta_at = []  # (boundary, cumulative_delta) after applying replacements before boundary
    cum = 0
    for off, orig_len, new_raw in replacements:
        delta_at.append((off, cum))  # delta for bytes at off (before replacement)
        cum += len(new_raw) - orig_len
        delta_at.append((off + orig_len, cum))  # after replacement
    total_delta = cum

    def map_off(old: int) -> int:
        # find cumulative delta for old offset
        d = 0
        for off, orig_len, new_raw in replacements:
            if old < off:
                break
            if old < off + orig_len:
                # inside a replaced region: map relative to replacement start
                d += 0  # delta before this replacement
                # position inside replaced region - ambiguous; callers shouldn't point here except string start
                return off + (old - off) + d
            d += len(new_raw) - orig_len
        # old is at or after all relevant replacements
        d = 0
        for off, orig_len, new_raw in replacements:
            if old >= off + orig_len:
                d += len(new_raw) - orig_len
            elif old >= off:
                return off + d + (old - off)
            else:
                break
        return old + d

    # Simpler: precompute delta for any offset not inside replacement
    def shift(old: int) -> int:
        d = 0
        for off, orig_len, new_raw in replacements:
            if old >= off + orig_len:
                d += len(new_raw) - orig_len
            elif old > off:
                # inside replacement - invalid as offset target
                raise ScriptWalkError(f'offset {old:#x} points inside replaced region {off:#x}')
            else:
                break
        return old + d

    # Rebuild byte array
    out = bytearray()
    cursor = 0
    for off, orig_len, new_raw in replacements:
        if off < cursor:
            raise ScriptWalkError(f'overlapping replacements at {off:#x}')
        out.extend(data[cursor:off])
        out.extend(new_raw)
        cursor = off + orig_len
    out.extend(data[cursor:])

    # Fix offset refs
    for ref in refs:
        # compute new location of the ref field itself
        new_where = shift(ref.where)
        old_target = ref.target
        # target 0xFFFF or special sentinels
        if old_target == 0xFFFF:
            continue
        new_target = shift(old_target)
        if ref.size == 2:
            if not (0 <= new_target <= 0xFFFF):
                raise ScriptWalkError(f'offset overflow for {ref.kind}: {new_target}')
            struct.pack_into('<H', out, new_where, new_target)
        elif ref.size == 4:
            struct.pack_into('<I', out, new_where, new_target)
        else:
            raise ScriptWalkError(f'bad ref size {ref.size}')
    return bytes(out)


# --- Container helpers ---

def load_script_from_mc1(mc1_path: Path, bin_name: str) -> tuple[bytes, bytes]:
    """Return (container_blob, decompressed_script)."""
    blob = mc1_path.read_bytes()
    for e, payload in iter_container_payloads(blob):
        if e.name == bin_name:
            if not e.compressed:
                return blob, payload
            return blob, decompress_entry(payload)
    raise FileNotFoundError(f"{bin_name} not found in {mc1_path}")



# --- Offset collection (for length-changing reinsertion) ---

@dataclass
class OffsetRef:
    where: int      # file offset of the u16/u32 field
    size: int       # 2 or 4
    target: int     # current target value
    kind: str       # description


def collect_offsets(data: bytes, hdr: ScnHeader) -> list[OffsetRef]:
    refs: list[OffsetRef] = []
    # Header structural offsets
    for i in range(SCN_INFO_MAXIMUM):
        off_pos = 0x42 + i * 4
        refs.append(OffsetRef(off_pos, 2, struct.unpack_from('<H', data, off_pos)[0], f'scn[{i}].off'))
    refs.append(OffsetRef(0x5A, 2, hdr.string_table_offset, 'StringTableOffset'))
    refs.append(OffsetRef(0x5C, 4, hdr.header_end_offset, 'HeaderEndOffset'))
    refs.append(OffsetRef(0x60, 2, hdr.func_table_offset, 'FuncTableOffset'))
    # Function table entries
    for i, f in enumerate(function_offsets(data, hdr)):
        pos = hdr.func_table_offset + i * 2
        refs.append(OffsetRef(pos, 2, f, f'func[{i}]'))
    # Code offsets: walk instructions
    code_end = hdr.func_table_offset
    starts = sorted(set(f for f in function_offsets(data, hdr) if hdr.header_end_offset <= f < code_end))
    if not starts or starts[0] != hdr.header_end_offset:
        starts = [hdr.header_end_offset] + [s for s in starts if s != hdr.header_end_offset]
    boundaries = starts + [code_end]
    for i in range(len(boundaries) - 1):
        pos, end = boundaries[i], boundaries[i+1]
        if pos < end:
            _collect_region(data, pos, end, refs)
    return refs


def _collect_region(data: bytes, pos: int, end: int, refs: list[OffsetRef]) -> None:
    while pos < end:
        op_pos = pos
        opcode = data[pos]; pos += 1
        fmt = OP_TABLE.get(opcode)
        try:
            if fmt is None:
                pos = _collect_special(data, pos, opcode, refs)
            else:
                # fixed format: just scan for 'O' operand type
                for ch in fmt:
                    if ch == 'S':
                        pos = skip_scp_string(data, pos)
                    elif ch == 'O':
                        refs.append(OffsetRef(pos, 2, _read_u16(data, pos), f'OP_{opcode:02X}@{op_pos:#x}'))
                        pos += 2
                    elif ch in OP_SIZES:
                        pos += OP_SIZES[ch]
                    else:
                        return
        except ScriptWalkError:
            return
        if pos <= op_pos:
            return


def _collect_special(data: bytes, pos: int, opcode: int, refs: list[OffsetRef]) -> int:
    op_pos = pos - 1
    if opcode == 0x02:  # Jc: E, O
        pos = skip_expression_collect(data, pos, refs)
        refs.append(OffsetRef(pos, 2, _read_u16(data, pos), f'Jc@{op_pos:#x}'))
        pos += 2
    elif opcode == 0x04:  # Switch
        pos = skip_expression_collect(data, pos, refs)
        count = _read_u16(data, pos); pos += 2
        for _ in range(count):
            pos += 2  # option id
            refs.append(OffsetRef(pos, 2, _read_u16(data, pos), f'Switch@{op_pos:#x}'))
            pos += 2
        refs.append(OffsetRef(pos, 2, _read_u16(data, pos), f'SwitchDef@{op_pos:#x}'))
        pos += 2
    elif opcode in (0x45, 0x46):
        pos += 4
        length = data[pos]; pos += 1
        if length != 0:
            extra = 1 if opcode == 0x45 else 4
            # walk lambda body to collect offsets inside it
            _collect_region(data, pos, pos + length + extra, refs)
            pos += length + extra
    elif opcode == 0x4D:
        pos += 2; pos = skip_expression_collect(data, pos, refs)
    elif opcode == 0x4F:
        pos += 1; pos = skip_expression_collect(data, pos, refs)
    elif opcode == 0x51:
        pos += 3; pos = skip_expression_collect(data, pos, refs)
    elif opcode == 0xCE:
        pos += 1; pos = skip_expression_collect(data, pos, refs)
    else:
        pos = _skip_special(data, pos, opcode)
    return pos


def skip_expression_collect(data: bytes, pos: int, refs: list[OffsetRef]) -> int:
    while pos < len(data):
        op = data[pos]; pos += 1
        if op == EXPR_END:
            return pos
        if op == EXPR_PUSH_LONG:
            pos += 4
        elif op in (EXPR_TEST_SCENA_FLAGS, EXPR_GET_RESULT):
            pos += 2
        elif op in (EXPR_PUSH_VALUE_INDEX, EXPR_23):
            pos += 1
        elif op == EXPR_GET_CHR_WORK:
            pos += 3
        elif op == EXPR_RAND:
            pass
        elif op == EXPR_EXEC_OP:
            # embedded instruction - collect offsets inside it
            inner_op = data[pos]
            fmt = OP_TABLE.get(inner_op)
            iop_pos = pos; pos += 1
            if fmt is None:
                pos = _collect_special(data, pos, inner_op, refs)
            else:
                for ch in fmt:
                    if ch == 'S': pos = skip_scp_string(data, pos)
                    elif ch == 'O':
                        refs.append(OffsetRef(pos, 2, _read_u16(data, pos), f'EXPR_OP_{inner_op:02X}@{iop_pos:#x}'))
                        pos += 2
                    elif ch in OP_SIZES: pos += OP_SIZES[ch]
                    else: raise ScriptWalkError(f'bad fmt in expr exec at {iop_pos:#x}')
        else:
            if op > 0x23:
                raise ScriptWalkError(f"unknown expr op 0x{op:02x} at {pos-1:#x}")
    raise ScriptWalkError('unterminated expression')


# --- CLI ---


def cmd_extract(args: argparse.Namespace) -> int:
    blob, script = load_script_from_mc1(Path(args.mc1), args.bin)
    hdr = parse_header(script)
    entries = extract_text(script, hdr)
    out = {
        'source_mc1': str(args.mc1),
        'source_bin': args.bin,
        'script_size': len(script),
        'header': asdict(hdr),
        'text_entries': entries,
    }
    Path(args.out).parent.mkdir(parents=True, exist_ok=True)
    Path(args.out).write_text(json.dumps(out, ensure_ascii=False, indent=2), encoding='utf-8')
    errors = [e for e in entries if '_error' in e]
    print(f"extracted {len(entries)-len(errors)} text entries, {len(errors)} errors -> {args.out}")
    for e in errors[:5]:
        print(f"  ERROR {e.get('offset')}: {e.get('_error')}")
    return 1 if errors else 0


def cmd_reinsert(args: argparse.Namespace) -> int:
    obj = json.loads(Path(args.json).read_text(encoding='utf-8'))
    blob, script = load_script_from_mc1(Path(args.mc1), args.bin)
    rebuilt = reinsert_text(script, obj['text_entries'], allow_length_change=args.allow_length_change)
    if args.out_script:
        Path(args.out_script).parent.mkdir(parents=True, exist_ok=True)
        Path(args.out_script).write_bytes(rebuilt)
        print(f"wrote {args.out_script} ({len(rebuilt)} bytes, identical={rebuilt==script})")
    else:
        print(f"identical={rebuilt==script} size={len(rebuilt)}")
    return 0


def cmd_check(args: argparse.Namespace) -> int:
    # default fixtures
    fixtures = [
        ('work/extracted/disc1/PSP_GAME/USRDIR/data_sc/map4/e0110.mc1', 'e0110.bin'),
        ('work/extracted/disc1/PSP_GAME/USRDIR/data_sc/map4/c0500.mc1', 'c0500.bin'),
        ('work/extracted/disc1/PSP_GAME/USRDIR/data_sc/map4/c1104.mc1', 'c1104.bin'),
        ('work/extracted/disc2/PSP_GAME/USRDIR/data_sc/map4/c0303.mc1', 'c0303.bin'),
    ]
    ok = True
    for mc1, bin_name in fixtures:
        p = Path(mc1)
        if not p.exists():
            print(f"[SKIP] {mc1} missing")
            continue
        try:
            blob, script = load_script_from_mc1(p, bin_name)
            hdr = parse_header(script)
            entries = extract_text(script, hdr)
            errors = [e for e in entries if '_error' in e]
            rebuilt = reinsert_text(script, entries)
            same = rebuilt == script
            status = 'PASS' if same and not errors else 'FAIL'
            if status != 'PASS':
                ok = False
            print(f"[{status}] {bin_name}: {len(entries)-len(errors)} entries, {len(errors)} errors, identical={same}")
            for e in errors[:3]:
                print(f"  {e.get('_error')}")
        except Exception as e:
            ok = False
            print(f"[FAIL] {bin_name}: {e}")
    print('all checks passed' if ok else 'checks failed')
    return 0 if ok else 1


def main(argv: list[str]) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    sub = parser.add_subparsers(dest='cmd', required=True)
    p = sub.add_parser('extract')
    p.add_argument('mc1'); p.add_argument('bin'); p.add_argument('--out', required=True)
    p = sub.add_parser('reinsert')
    p.add_argument('mc1'); p.add_argument('bin'); p.add_argument('json'); p.add_argument('--out-script')
    p = sub.add_parser('--check', add_help=False)
    # easier: handle --check as top-level
    # rebuild parser
    return 2


def main(argv: list[str]) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument('--check', action='store_true')
    sub = parser.add_subparsers(dest='cmd')
    p = sub.add_parser('extract')
    p.add_argument('mc1'); p.add_argument('bin'); p.add_argument('--out', required=True)
    p = sub.add_parser('reinsert')
    p.add_argument('mc1'); p.add_argument('bin'); p.add_argument('json'); p.add_argument('--out-script')
    p.add_argument('--allow-length-change', action='store_true')
    args = parser.parse_args(argv)
    if args.check:
        return cmd_check(args)
    if args.cmd == 'extract':
        return cmd_extract(args)
    if args.cmd == 'reinsert':
        return cmd_reinsert(args)
    parser.print_help()
    return 2


if __name__ == '__main__':
    raise SystemExit(main(sys.argv[1:]))
