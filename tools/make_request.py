#!/usr/bin/env python3
"""Create checked request files for the RAM loader (same wire format as V2).

Request layout (448 B for a 416 B payload):
    struct.pack('<8I', 0x4d544852, 1, op, len, 0, fnv1a, 1184, 0) + payload

op: 0 = check (read only), 1 = install, 2 = remove.
The 1184 field is a fixed value the upstream loader side verifies; copy it
verbatim. The checksum is FNV-1a 32 over the payload.
"""
import struct
import sys
from pathlib import Path

payload_path = Path(sys.argv[1])
output_prefix = Path(sys.argv[2])
payload = payload_path.read_bytes()
if not payload or len(payload) > 2296 or len(payload) % 4:
    raise SystemExit('Invalid RAM loader payload length')
checksum = 2166136261
for value in payload:
    checksum = ((checksum ^ value) * 16777619) & 0xffffffff
for operation, suffix in [(0, 'check'), (1, 'install'), (2, 'remove')]:
    request = struct.pack('<8I', 0x4d544852, 1, operation, len(payload), 0,
                           checksum, 1184, 0)
    destination = output_prefix.with_name(output_prefix.name + '-' + suffix + '.req')
    destination.write_bytes(request + payload)
    print(destination)
