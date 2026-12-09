#!/usr/bin/env python3
# -*- coding: utf-8 -*-
'''Build a package where every look carries one adjusted copy.

The tuning loop needs packages that are not pairs: the round 4 candidate
holds one slot per look (the candidate value) and uses the spare slots for
calibration points, so the ids and the names have to be settable per slot.

The spec:

    {
      "base": "build/tune/film-r2.bin",
      "looks": [
        {"look": "FL", "id": "zv1m2-fl-r4", "name": "FL exp",
         "adjust": {"gamma_exponent": 1.091}},
        {"look": "GR+", "id": "ricoh-gr-pos-r4", "name": "GR+ coef",
         "adjust": {"coef_mix": 0.197,
                    "coef_from": {"package": "build/tune/film-r2.bin",
                                "id": "zv1m2-pt"}}}
      ]
    }

    python tools/make_adjusted_pack.py build/tune/adjust-r4.json build/tune/r4.bin
'''
import argparse
import importlib.util
import json
import struct
import sys
import zlib
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / 'tools'))
import v3_package as vpkg  # noqa: E402

_spec = importlib.util.spec_from_file_location('tune_pack', ROOT / 'tools' / 'tune_pack.py')
tune = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(tune)

ALIAS = {'FL': 'zv1m2-fl', 'FL2': 'sony-fl2', 'FL3': 'sony-fl3', 'IN': 'zv1m2-in',
         'PT': 'zv1m2-pt', 'Provia': 'fuji-provia', 'ClassicChrome': 'fuji-cc',
         'ClassicNeg': 'fuji-nc', 'RealaAce': 'fuji-reala',
         'NostalgicNeg': 'fuji-nn', 'Acros': 'fuji-acros', 'GR+': 'ricoh-gr-pos',
         'GR-': 'ricoh-gr-neg', 'LeicaM9': 'leica-m9-standard',
         'GR-Positive': 'ricoh-gr-pos', 'GR-Negative': 'ricoh-gr-neg',
         'Portra400': 'kodak-portra-400', 'Gold200': 'kodak-gold-200',
         'K2383': 'kodak-2383', 'CineStill800T': 'cinestill-800t',
         'Kodak2383': 'kodak-2383'}
SHORT = {'zv1m2-fl': 'FL', 'sony-fl2': 'FL2', 'sony-fl3': 'FL3',
         'zv1m2-in': 'IN', 'zv1m2-pt': 'PT', 'fuji-provia': 'Pro',
         'fuji-cc': 'CC', 'fuji-nc': 'CN', 'fuji-reala': 'RA',
         'fuji-nn': 'NN', 'fuji-acros': 'AC', 'ricoh-gr-pos': 'GR+',
         'ricoh-gr-neg': 'GR-', 'leica-m9-standard': 'M9',
         'kodak-portra-400': 'P400', 'kodak-gold-200': 'G200',
         'kodak-2383': 'K2383', 'cinestill-800t': 'C800'}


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


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('spec')
    ap.add_argument('out')
    args = ap.parse_args()
    spec = json.loads(Path(args.spec).read_text(encoding='utf-8'))
    data = (ROOT / spec['base']).read_bytes()
    info = vpkg.parse_pkg(data)
    recs = {}
    for r in info['records']:
        off = vpkg.HDR_SIZE + (r['slot'] - 1) * vpkg.REC_SIZE
        recs[r['id']] = data[off:off + vpkg.REC_SIZE]
    records = []
    manifest = []
    for entry in spec['looks']:
        label = entry['look']
        key = ALIAS.get(label, label)
        if key not in recs:
            raise SystemExit('unknown look ' + label)
        short = SHORT.get(key, key)
        adj = dict(entry.get('adjust') or {})
        rec, notes = tune.rewrite(recs[key], adj)
        ident = entry.get('id', '%s-x' % key)
        name = entry.get('name', short)
        records.append(rename(rec, ident, name))
        manifest.append({'slot': len(records), 'look': label, 'short': short,
                         'id': ident, 'name': name, 'adjust': adj,
                         'notes': notes})
        print('%-4d %-7s %-24s %-26s %s' % (len(records), short, ident,
                                        json.dumps(adj, ensure_ascii=False),
                                        '; '.join(notes)))
    if len(records) > vpkg.MAX_SLOTS:
        raise SystemExit('%d slots > %d' % (len(records), vpkg.MAX_SLOTS))
    pkg = vpkg.build_pkg(records)
    Path(args.out).write_bytes(pkg)
    new_info = vpkg.parse_pkg(pkg)
    print()
    print('wrote %s  %d B  looks=%d  fp=0x%08x  filecrc=0x%08x'
          % (args.out, len(pkg), new_info['count'], new_info['fingerprint'],
             new_info['digest']))
    man_path = Path(args.out).with_suffix('.manifest.json')
    man_path.write_text(json.dumps({'pack': args.out, 'slots': manifest},
                                 indent=1, ensure_ascii=False), encoding='utf-8')
    print('wrote', man_path)
    print('manifest head: ZV3 1 %d %08x' % (new_info['count'], new_info['fingerprint']))


if __name__ == '__main__':
    main()
