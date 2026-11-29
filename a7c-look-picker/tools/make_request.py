"""Create checked request files for the repository's RAM loader."""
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
    request = struct.pack('<8I', 0x4d544852, 1, operation, len(payload), 0, checksum, 1184, 0)
    destination = output_prefix.with_name(output_prefix.name + '-' + suffix + '.req')
    destination.write_bytes(request + payload)
    print(destination)
