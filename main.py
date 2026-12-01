#!/usr/bin/env python3
"""Inspect Standard MIDI Files without third-party packages."""
import argparse, json, struct, sys
from pathlib import Path

class MidiError(ValueError):
    pass

def vlq(data, pos):
    value = 0
    for _ in range(4):
        if pos >= len(data): raise MidiError("truncated variable-length quantity")
        byte = data[pos]; pos += 1
        value = (value << 7) | (byte & 0x7f)
        if not byte & 0x80: return value, pos
    raise MidiError("variable-length quantity exceeds four bytes")

def parse_track(data, index):
    pos = tick = 0; running = None
    stats = {"index": index + 1, "name": "", "events": 0, "note_on": 0, "note_off": 0,
             "program_changes": 0, "controllers": 0, "max_tick": 0}
    tempos = []
    while pos < len(data):
        delta, pos = vlq(data, pos); tick += delta
        if pos >= len(data): raise MidiError(f"track {index + 1}: missing event status")
        first = data[pos]
        if first & 0x80:
            status = first; pos += 1
            if 0x80 <= status <= 0xef: running = status
        else:
            if running is None: raise MidiError(f"track {index + 1}: running status without prior channel event")
            status = running
        if status == 0xff:
            if pos >= len(data): raise MidiError("truncated meta event")
            kind = data[pos]; pos += 1
            size, pos = vlq(data, pos); payload = data[pos:pos + size]
            if len(payload) != size: raise MidiError("truncated meta payload")
            pos += size
            if kind == 0x03: stats["name"] = payload.decode("utf-8", "replace")
            elif kind == 0x51 and size == 3: tempos.append((tick, int.from_bytes(payload, "big")))
            if kind == 0x2f: break
        elif status in (0xf0, 0xf7):
            size, pos = vlq(data, pos)
            if pos + size > len(data): raise MidiError("truncated system-exclusive event")
            pos += size
        elif 0x80 <= status <= 0xef:
            kind = status & 0xf0; count = 1 if kind in (0xc0, 0xd0) else 2
            if pos + count > len(data): raise MidiError("truncated channel event")
            a = data[pos]; b = data[pos + 1] if count == 2 else 0; pos += count
            if kind == 0x90 and b: stats["note_on"] += 1
            elif kind == 0x80 or (kind == 0x90 and not b): stats["note_off"] += 1
            elif kind == 0xc0: stats["program_changes"] += 1
            elif kind == 0xb0: stats["controllers"] += 1
        else: raise MidiError(f"unsupported status byte 0x{status:02x}")
        stats["events"] += 1; stats["max_tick"] = tick
    return stats, tempos

def inspect(path):
    data = Path(path).read_bytes()
    if len(data) < 14 or data[:4] != b"MThd": raise MidiError("not a Standard MIDI File (missing MThd header)")
    header_len = int.from_bytes(data[4:8], "big")
    if header_len < 6 or 8 + header_len > len(data): raise MidiError("invalid MIDI header length")
    fmt, tracks, division = struct.unpack(">HHH", data[8:14])
    if fmt not in (0, 1, 2) or tracks == 0: raise MidiError("invalid MIDI format or track count")
    if division & 0x8000: raise MidiError("SMPTE time division is not supported; PPQ timing is required")
    if division == 0: raise MidiError("ticks per quarter note cannot be zero")
    pos = 8 + header_len; summaries = []; tempos = [(0, 500000)]
    for i in range(tracks):
        if pos + 8 > len(data) or data[pos:pos+4] != b"MTrk": raise MidiError(f"missing MTrk chunk {i + 1}")
        size = int.from_bytes(data[pos+4:pos+8], "big"); pos += 8; chunk = data[pos:pos+size]
        if len(chunk) != size: raise MidiError(f"truncated track {i + 1}")
        stats, track_tempos = parse_track(chunk, i); summaries.append(stats); tempos.extend(track_tempos); pos += size
    tempos.sort(); last_tick = max((x["max_tick"] for x in summaries), default=0)
    elapsed = 0.0; cursor = 0; tempo = 500000
    for at, new_tempo in tempos:
        if at > last_tick: break
        if at > cursor: elapsed += (at - cursor) * tempo / division / 1_000_000
        cursor = max(cursor, at); tempo = new_tempo
    elapsed += max(0, last_tick - cursor) * tempo / division / 1_000_000
    return {"format": fmt, "tracks_declared": tracks, "ticks_per_quarter": division,
            "duration_seconds": round(elapsed, 3), "tracks": summaries}

def self_test():
    def q(n):
        out = [n & 127]; n >>= 7
        while n: out.insert(0, (n & 127) | 128); n >>= 7
        return bytes(out)
    track = b"\x00\xff\x03\x04Test" + b"\x00\xff\x51\x03\x07\xa1\x20"
    track += b"\x00\x90\x3c\x64" + q(96) + b"\x80\x3c\x00" + b"\x00\xff\x2f\x00"
    blob = b"MThd" + struct.pack(">IHHH", 6, 0, 1, 96) + b"MTrk" + struct.pack(">I", len(track)) + track
    import tempfile
    with tempfile.NamedTemporaryFile() as f:
        f.write(blob); f.flush(); result = inspect(f.name)
    assert result["tracks"][0]["note_on"] == 1 and result["tracks"][0]["note_off"] == 1
    assert result["tracks"][0]["name"] == "Test"
    print("self-test: PASS")

def main():
    ap = argparse.ArgumentParser(description=__doc__); ap.add_argument("file", nargs="?")
    ap.add_argument("--json", action="store_true"); ap.add_argument("--self-test", action="store_true")
    args = ap.parse_args()
    if args.self_test: self_test(); return
    if not args.file: ap.error("provide a .mid file or use --self-test")
    try: result = inspect(args.file)
    except (OSError, MidiError) as exc: print(f"midi-scope: error: {exc}", file=sys.stderr); raise SystemExit(2)
    if args.json: print(json.dumps(result, indent=2))
    else:
        print(f"MIDI format {result['format']} · {result['tracks_declared']} tracks · {result['duration_seconds']} s")
        for t in result["tracks"]: print(f"  {t['index']:>2}  {t['name'] or '(unnamed)':24} events={t['events']} notes={t['note_on']}")
if __name__ == "__main__": main()
