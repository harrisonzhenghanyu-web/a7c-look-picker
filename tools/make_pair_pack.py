#!/usr/bin/env python3
# -*- coding: utf-8 -*-
'''Build a paired package: two versions of the same look in one catalogue.

The kernel seals the catalogue at boot, so swapping the whole package needs
a cold boot.  Switching the applied slot (FD_APPLY) is a runtime call, so
two versions of one look that sit in two slots of the same package can be
shot back to back in one session - which is what a paired comparison needs.

    python tools/make_pair_pack.py --pkg-a build/tune/film-r1.bin \
        --pkg-b build/tune/film-r2.bin --pairs FL2,FL3,IN --out build/tune/pair.bin

The control look is written twice with identical data: the difference between
the two slots is then the pure repeatability of the measurement.
'''
import argparse
import importlib.util
import json
import struct
import sys
import zlib
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import v3_package as vpkg  # noqa: E402

_spec = importlib.util.spec_from_file_location(
    'tune_pack', Path(__file__).resolve().parent / 'tune_pack.py')
tune = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(tune)

ALIAS = {
    'FL': 'zv1m2-fl', 'FL2': 'sony-fl2', 'FL3': 'sony-fl3', 'IN': 'zv1m2-in',
    'PT': 'zv1m2-pt', 'Provia': 'fuji-provia', 'ClassicChrome': 'fuji-cc',
    'ClassicNeg': 'fuji-nc', 'RealaAce': 'fuji-reala', 'NostalgicNeg': 'fuji-nn',
    'Acros': 'fuji-acros', 'GR-Positive': 'ricoh-gr-pos',
    'GR-Negative': 'ricoh-gr-neg', 'LeicaM9': 'leica-m9-standard',
    'Portra400': 'kodak-portra-400', 'Gold200': 'kodak-gold-200',
    'Kodak2383': 'kodak-2383', 'CineStill800T': 'cinestill-800t',
}

SHORT = {
    'zv1m2-fl': 'FL', 'sony-fl2': 'FL2', 'sony-fl3': 'FL3', 'zv1m2-in': 'IN',
    'zv1m2-pt': 'PT', 'fuji-provia': 'Pro', 'fuji-cc': 'CC', 'fuji-nc': 'CN',
    'fuji-reala': 'RA', 'fuji-nn': 'NN', 'fuji-acros': 'AC',
    'ricoh-gr-pos': 'GR+', 'ricoh-gr-neg': 'GR-', 'leica-m9-standard': 'M9',
    'kodak-portra-400': 'P400', 'kodak-gold-200': 'G200',
    'kodak-2383': 'K2383', 'cinestill-800t': 'C800',
}


def rename(rec, ident, name):
    out = bytearray(rec)
    ib = ident.encode('utf-8')
    nb = name.encode('utf-8')
    if not 1 <= len(ib) <= 31:
        raise SystemExit('id %r is longer than 31 bytes' % ident)
    if not 1 <= len(nb) <= 63:
        raise SystemExit('name %r is longer than 63 bytes' % name)
    out[0:32] = ib.ljust(32, b'\0')
    out[32:96] = nb.ljust(64, b'\0')
    struct.pack_into('<I', out, vpkg.REC_SIZE - 4,
                     zlib.crc32(bytes(out[:vpkg.REC_SIZE - 4])) & 0xFFFFFFFF)
    return bytes(out)


def load(path):
    data = Path(path).read_bytes()
    info = vpkg.parse_pkg(data)
    recs = {}
    for r in info['records']:
        off = vpkg.HDR_SIZE + (r['slot'] - 1) * vpkg.REC_SIZE
        recs[r['id']] = data[off:off + vpkg.REC_SIZE]
    return info, recs


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--pkg-a', required=True, help='package holding version A')
    ap.add_argument('--pkg-b', required=True, help='package holding version B')
    ap.add_argument('--pairs', required=True, help='comma separated look labels')
    ap.add_argument('--control', default=None, help='look written twice as a null control')
    ap.add_argument('--probe', default=None,
                    help='json file: per look adjustments applied to the second copy, '
                         'e.g. {"CC": {"sat": 0.75, "luma_fix": true}}')
    ap.add_argument('--tag-a', default='r2', help='id suffix of the first copy')
    ap.add_argument('--tag-b', default='r3', help='id suffix of the second copy')
    ap.add_argument('--out', required=True)
    args = ap.parse_args()
    ia, ra = load(args.pkg_a)
    ib, rb = load(args.pkg_b)
    if ia['count'] != ib['count']:
        raise SystemExit('the two packages hold different slot counts')
    ids = []
    for label in [x.strip() for x in args.pairs.split(',') if x.strip()]:
        key = ALIAS.get(label, label)
        if key not in ra or key not in rb:
            raise SystemExit('unknown look ' + label)
        ids.append(key)
    probes = {}
    if args.probe:
        raw = json.loads(Path(args.probe).read_text(encoding='utf-8'))
        for label, adj in raw.items():
            probes[ALIAS.get(label, label)] = adj
    records = []
    plan = []
    for key in ids:
        short = SHORT.get(key, key)
        records.append(rename(ra[key], key + '-' + args.tag_a, short + ' ' + args.tag_a))
        plan.append((short, args.tag_a, key + '-' + args.tag_a))
        if key in probes:
            spec = dict(probes[key])
            label = spec.pop('label', 'p1')
            rec, notes = tune.rewrite(rb[key], spec)
            print('%-6s probe: %s  (%s)' % (short, spec, '; '.join(notes)))
            records.append(rename(rec, key + '-' + args.tag_b, short + ' ' + label))
            plan.append((short, label, key + '-' + args.tag_b))
        else:
            records.append(rename(rb[key], key + '-' + args.tag_b, short + ' ' + args.tag_b))
            plan.append((short, args.tag_b, key + '-' + args.tag_b))
    if args.control:
        key = ALIAS.get(args.control, args.control)
        if key not in ra:
            raise SystemExit('unknown control look ' + args.control)
        short = SHORT.get(key, key)
        for tag in ('A', 'B'):
            ident = key + '-ctrl-' + tag.lower()
            records.append(rename(ra[key], ident, short + ' ctrl ' + tag))
            plan.append((short, 'ctrl ' + tag, ident))
    data = vpkg.build_pkg(records)
    Path(args.out).write_bytes(data)
    info = vpkg.parse_pkg(data)
    print('wrote %s  %d B  looks=%d  fp=0x%08x  filecrc=0x%08x'
          % (args.out, len(data), info['count'], info['fingerprint'], info['digest']))
    print()
    print('slot  label  version  id')
    for i, (short, ver, ident) in enumerate(plan):
        print('%4d  %-6s  %-7s  %s' % (i + 1, short, ver, ident))
    print()
    print('manifest head: ZV3 1 %d %08x' % (info['count'], info['fingerprint']))


if __name__ == '__main__':
    raise SystemExit(main())
