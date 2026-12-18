#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Minimal tree parser/serializer for TIM .gmd (GF property records).

A gmd file is a tree of records.  Each record is either full form
    "TD\\x01\\x01" <kind:u8> <zero:u8> <strtype:u8> <namelen:u16> <name XOR>
    or short form (subsequent records in a nested list)
    <tag:u8> <namelen:u16> <name XOR>
followed by <vlen:u32> and <vlen> bytes of value.  When the value itself
starts with "TD\\x01\\x01" and parses cleanly as a record list, it is kept as
a nested list (so its length is recomputed when re-serialised).
"""
import struct


def _xor(data, key):
    return bytes(b ^ key for b in data)


class Rec:
    def __init__(self, full, tag, kind, zero, strtype, name_raw, name, value):
        self.full = full
        self.tag = tag
        self.kind = kind
        self.zero = zero
        self.strtype = strtype
        self.name_raw = name_raw
        self.name = name
        self.value = value          # bytes or list[Rec]

    def ser(self):
        if isinstance(self.value, list):
            val = b"".join(r.ser() for r in self.value)
        else:
            val = self.value
        ln = len(self.name_raw)
        if self.full:
            head = (b"TD\x01\x01" + bytes([self.kind, self.zero, self.strtype])
                    + struct.pack("<H", ln) + self.name_raw)
        else:
            head = bytes([self.tag]) + struct.pack("<H", ln) + self.name_raw
        return head + struct.pack("<I", len(val)) + val


def _parse_list(data):
    pos = 0
    end = len(data)
    out = []
    while pos < end:
        if data[pos:pos + 4] == b"TD\x01\x01":
            if pos + 9 > end:
                raise ValueError("hdr")
            full = True
            kind, zero, strtype = data[pos + 4], data[pos + 5], data[pos + 6]
            ln = struct.unpack_from("<H", data, pos + 7)[0]
            if pos + 9 + ln > end:
                raise ValueError("name")
            name_raw = data[pos + 9:pos + 9 + ln]
            pos += 9 + ln
            tag = strtype
        else:
            if pos + 3 > end:
                raise ValueError("shdr")
            full = False
            tag = data[pos]
            kind = zero = None
            strtype = tag
            ln = struct.unpack_from("<H", data, pos + 1)[0]
            if pos + 3 + ln > end:
                raise ValueError("sname")
            name_raw = data[pos + 3:pos + 3 + ln]
            pos += 3 + ln
        if pos + 4 > end:
            raise ValueError("novlen")
        vlen = struct.unpack_from("<I", data, pos)[0]
        pos += 4
        if pos + vlen > end:
            raise ValueError("overrun")
        raw = data[pos:pos + vlen]
        pos += vlen
        name = _xor(name_raw, 0xFF ^ (ln & 0xFF)).decode("latin1", "replace")
        val = raw
        if raw[:4] == b"TD\x01\x01":
            try:
                inner = _parse_list(raw)
                if b"".join(r.ser() for r in inner) == raw:
                    val = inner
            except Exception:
                val = raw
        out.append(Rec(full, tag, kind, zero, strtype, name_raw, name, val))
    return out


def parse(data):
    recs = _parse_list(data)
    if b"".join(r.ser() for r in recs) != data:
        raise ValueError("gmd round-trip mismatch")
    return recs


def serialize(recs):
    return b"".join(r.ser() for r in recs)


def _encode_name(name):
    raw = name.encode("ascii")
    key = 0xFF ^ (len(raw) & 0xFF)
    return raw, _xor(raw, key)


def make_file_record(name, path_text):
    """Full-form UTF-16 string record pointing at platformres:<path>."""
    name_raw, enc_name = _encode_name(name)
    payload = path_text.encode("utf-16-le")
    vlen = len(payload)
    key = 0xFF ^ (vlen & 0xFF)
    value = _xor(payload, key)
    return Rec(True, 8, 5, 0, 8, enc_name, name, value)


def make_short_color_record(template_rec):
    """Turn an existing full-form colour record into short form."""
    return Rec(False, 0x06, None, None, 0x06, template_rec.name_raw,
               template_rec.name, template_rec.value)


def _find_path(recs, path, value_hex=None):
    """Recursively find records matching a chain of names; returns list of
    (parent_list, record) for the final name."""
    hits = []

    def walk(lst, i):
        for r in lst:
            if r.name == path[i]:
                if i == len(path) - 1:
                    if value_hex is None or (isinstance(r.value, bytes)
                                             and r.value.hex() == value_hex):
                        hits.append((lst, r))
                elif isinstance(r.value, list):
                    walk(r.value, i + 1)
    walk(recs, 0)
    return hits


def inject_bg_file(gmd_bytes, path_chain, old_color_hex, file_path_text):
    """Insert a `file` property next to the target clrFrom inside its
    property list (path_chain ends with 'clrFrom')."""
    recs = parse(gmd_bytes)
    full_chain = list(path_chain) + ["clrFrom"]
    hits = _find_path(recs, full_chain, old_color_hex)
    if len(hits) != 1:
        raise ValueError("expected 1 clrFrom match, got %d" % len(hits))
    parent, clr = hits[0]
    if not isinstance(clr, Rec):
        raise ValueError("bad hit")
    idx = parent.index(clr)
    file_rec = make_file_record("file", file_path_text)
    # properties list must start with a full-form record; make the rest short
    new_clr = make_short_color_record(clr)
    if idx == 0:
        parent[idx] = file_rec
        parent.insert(1, new_clr)
    else:
        parent[idx] = new_clr
        parent.insert(idx, file_rec)
    # any remaining full-form records after index keep their own form; only
    # the moved clr needed shortening.
    return serialize(recs)
