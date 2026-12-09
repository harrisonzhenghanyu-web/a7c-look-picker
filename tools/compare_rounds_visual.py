#!/usr/bin/env python3
# -*- coding: utf-8 -*-
'''Side-by-side comparison sheets for two shooting rounds.

Each round supplies three things: a preview folder with one JPEG per look, a
chart.json with the patch rectangles of that round, and a patches.csv with the
measured patch means. The chart sits in a different place in every round, so
each patch is cropped with the rectangle of its own round and resampled to the
same cell size before the two rounds are put next to each other.

Usage:
    python tools/compare_rounds_visual.py --round1 A --round2 B --out DIR
    A and B are folders holding preview/, chart.json and patches.csv.
'''

import argparse
import csv
import json
import math
import os

from PIL import Image, ImageDraw, ImageFont

try:
    RESAMPLE = Image.Resampling.LANCZOS
except AttributeError:
    RESAMPLE = Image.LANCZOS

NEUTRAL = [18, 19, 20, 21, 22, 23]
ORDER = ['FL', 'FL2', 'FL3', 'IN', 'PT', 'Provia', 'ClassicChrome',
         'ClassicNeg', 'RealaAce', 'NostalgicNeg', 'Acros', 'GR-Positive',
         'GR-Negative', 'LeicaM9', 'Portra400', 'Gold200', 'Kodak2383',
         'CineStill800T']
APPLIED = {
    'FL': 'gamma 1.45',
    'FL2': 'sat 0.70 + gamma 1.25',
    'FL3': 'sat 0.75 + gamma 1.25',
    'IN': 'coef_mix 0.5 + gamma 1.15',
    'PT': 'sat 0.90 + gamma 1.20',
    'Provia': 'gamma 1.08',
    'ClassicChrome': 'grid_sat 1.15',
    'ClassicNeg': 'grid_sat 1.12 + gamma 1.05',
    'RealaAce': 'grid_sat 1.05 + gamma 1.05',
    'NostalgicNeg': 'grid_sat 1.03 + gamma 1.05',
    'Acros': 'gamma 0.95',
    'GR-Positive': 'grid_sat 1.18 + gamma 1.06',
    'GR-Negative': 'grid_sat 1.22 + gamma 1.08',
    'LeicaM9': 'grid_sat 1.04 + gamma 1.05',
    'Portra400': 'grid_sat 1.12 + gamma 1.05 + gain_r 1.01',
    'Gold200': 'grid_sat 1.03',
    'Kodak2383': '对照组 · 未改动',
    'CineStill800T': 'grid_sat 1.10',
}

INK = (24, 27, 33)
MUTE = (116, 122, 132)
POS = (32, 110, 200)
NEG = (205, 92, 30)
BACK = (247, 248, 250)
LINE = (214, 218, 224)

_FONTS = {}


def ft(size, bold=False):
    key = (size, bold)
    if key not in _FONTS:
        name = 'C:/Windows/Fonts/msyhbd.ttc' if bold else 'C:/Windows/Fonts/msyh.ttc'
        if not os.path.exists(name):
            name = 'C:/Windows/Fonts/arial.ttf'
        _FONTS[key] = ImageFont.truetype(name, size)
    return _FONTS[key]


def find_csv(folder):
    direct = os.path.join(folder, 'patches.csv')
    if os.path.exists(direct):
        return direct
    for sub in sorted(os.listdir(folder)):
        p = os.path.join(folder, sub, 'patches.csv')
        if os.path.exists(p):
            return p
    raise SystemExit('no patches.csv under ' + folder)


def load_csv(path):
    rows = list(csv.DictReader(open(path, encoding='utf-8')))
    by = {}
    for r in rows:
        by.setdefault(r['label'], []).append(r)
    for k in by:
        by[k].sort(key=lambda r: int(r['slot']))
    return by


def metrics(ps, ref):
    gains = []
    for i in NEUTRAL:
        for ch in ('r', 'g', 'b'):
            gains.append(float(ps[i][ch]) / float(ref[i][ch]))
    gR = sum(gains[0::3]) / 6.0
    gG = sum(gains[1::3]) / 6.0
    gB = sum(gains[2::3]) / 6.0
    sats = []
    hues = []
    de00 = []
    clip = 0
    for i in range(24):
        de00.append(float(ps[i]['de2000']))
        if max(float(ps[i]['r']), float(ps[i]['g']), float(ps[i]['b'])) >= 254:
            clip += 1
        if i not in NEUTRAL:
            c1 = math.hypot(float(ps[i]['a']), float(ps[i]['bb']))
            c0 = math.hypot(float(ref[i]['a']), float(ref[i]['bb']))
            if c0 > 3:
                sats.append(c1 / c0)
                h1 = math.degrees(math.atan2(float(ps[i]['bb']), float(ps[i]['a']))) % 360.0
                h0 = math.degrees(math.atan2(float(ref[i]['bb']), float(ref[i]['a']))) % 360.0
                hues.append((h1 - h0 + 180) % 360 - 180)
    return {'sat': (sum(sats) / len(sats)) if sats else 0.0,
            'hue': (sum(hues) / len(hues)) if hues else 0.0,
            'bright': (gR + gG + gB) / 3.0,
            'gR': gR, 'gG': gG, 'gB': gB,
            'de00': sum(de00) / len(de00), 'clip': clip}

def crop_mosaic(img, chart, cell):
    out = Image.new('RGB', (cell * 6, cell * 4), (16, 16, 16))
    for i, p in enumerate(chart['patches']):
        cx = p['x'] + p['w'] // 2
        cy = p['y'] + p['h'] // 2
        hw = max(2, int(p['w'] * 0.3))
        hh = max(2, int(p['h'] * 0.3))
        patch = img.crop((cx - hw, cy - hh, cx + hw, cy + hh)).resize((cell, cell), RESAMPLE)
        out.paste(patch, ((i % 6) * cell, (i // 6) * cell))
    return out


def delta_mosaic(m1, m2, cell, amp):
    out = Image.new('RGB', (cell * 6, cell * 4), (128, 128, 128))
    for i in range(24):
        col = []
        for ch in ('r', 'g', 'b'):
            v = float(m2[i][ch]) - float(m1[i][ch])
            v = int(round(max(-127.0, min(127.0, v * amp))))
            col.append(v + 128)
        out.paste(Image.new('RGB', (cell, cell), tuple(col)), ((i % 6) * cell, (i // 6) * cell))
    return out


def build_data(r1, r2, cell, amp):
    slot_of = {}
    for lbl, rs in r1['rows'].items():
        slot_of[lbl] = int(rs[0]['slot'])
    ref1 = r1['rows']['look-off']
    ref2 = r2['rows']['look-off']
    data = {}
    for name in ORDER:
        slot = slot_of[name]
        fn = '%02d-%s.jpg' % (slot, name)
        img1 = Image.open(os.path.join(r1['folder'], 'preview', fn)).convert('RGB')
        img2 = Image.open(os.path.join(r2['folder'], 'preview', fn)).convert('RGB')
        m1 = metrics(r1['rows'][name], ref1)
        m2 = metrics(r2['rows'][name], ref2)
        data[name] = {
            'slot': slot,
            'mos1': crop_mosaic(img1, r1['chart'], cell),
            'mos2': crop_mosaic(img2, r2['chart'], cell),
            'mosd': delta_mosaic(r1['rows'][name], r2['rows'][name], cell, amp),
            'm1': m1, 'm2': m2,
            'dsat': (m2['sat'] / m1['sat'] - 1.0) if m1['sat'] > 0.001 else None,
            'dhue': m2['hue'] - m1['hue'],
            'dbright': m2['bright'] / m1['bright'] - 1.0,
        }
    return data


def page_sheet(looks, data, cell, title, subtitle, heads, amp, out_path):
    lbl_w = 262
    mos_w = cell * 6
    gap = 16
    row_h = cell * 4 + 30
    top = 152
    W = lbl_w + mos_w * 3 + gap * 4
    H = top + row_h * len(looks) + 40
    sheet = Image.new('RGB', (W, H), BACK)
    d = ImageDraw.Draw(sheet)
    d.text((gap, 16), title, font=ft(29, True), fill=INK)
    d.text((gap, 58), subtitle, font=ft(15), fill=MUTE)
    hx = [gap + lbl_w, gap + lbl_w + mos_w + gap, gap + lbl_w + (mos_w + gap) * 2]
    for i, h in enumerate(heads):
        d.text((hx[i], 104), h, font=ft(16, True), fill=INK)
    d.line((gap, 130, W - gap, 130), fill=LINE, width=2)
    for i, name in enumerate(looks):
        e = data[name]
        y = top + i * row_h
        if i % 2 == 0:
            d.rectangle((gap, y - 8, W - gap, y + cell * 4 + 14), fill=(240, 242, 245))
        m1 = e['m1']
        m2 = e['m2']
        ds = e['dsat']
        ds_txt = ('%+.1f%%' % (ds * 100.0)) if ds is not None else '--'
        ds_col = INK if ds is None else (POS if ds >= 0 else NEG)
        d.text((gap, y), '%02d  %s' % (e['slot'], name), font=ft(23, True), fill=INK)
        d.text((gap, y + 32), APPLIED.get(name, ''), font=ft(13), fill=MUTE)
        d.text((gap, y + 56), '饱和  %.3f → %.3f' % (m1['sat'], m2['sat']), font=ft(15), fill=INK)
        d.text((gap + 152, y + 56), ds_txt, font=ft(15, True), fill=ds_col)
        d.text((gap, y + 78), '色相  %+.1f° → %+.1f°' % (m1['hue'], m2['hue']), font=ft(15), fill=INK)
        d.text((gap + 152, y + 78), '%+.1f°' % e['dhue'], font=ft(15, True),
                fill=POS if e['dhue'] >= 0 else NEG)
        d.text((gap, y + 100), '亮度  %.3f → %.3f' % (m1['bright'], m2['bright']), font=ft(15), fill=INK)
        d.text((gap + 152, y + 100), '%+.1f%%' % (e['dbright'] * 100.0), font=ft(15, True),
                fill=POS if e['dbright'] >= 0 else NEG)
        d.text((gap, y + 122), '中性灰 R/G/B  %+.1f / %+.1f / %+.1f %%' % (
                (m2['gR'] / m1['gR'] - 1) * 100.0, (m2['gG'] / m1['gG'] - 1) * 100.0,
                (m2['gB'] / m1['gB'] - 1) * 100.0), font=ft(13), fill=MUTE)
        d.text((gap, y + 144), '裁切格  %d → %d       ΔE00 均值 %.2f → %.2f' % (
                m1['clip'], m2['clip'], m1['de00'], m2['de00']), font=ft(13), fill=MUTE)
        sheet.paste(e['mos1'], (hx[0], y))
        sheet.paste(e['mos2'], (hx[1], y))
        sheet.paste(e['mosd'], (hx[2], y))
        for x in hx:
            d.rectangle((x - 1, y - 1, x + mos_w, y + cell * 4), outline=(158, 164, 172))
    d.text((gap, H - 32), '差异图读法：偏红 = 红通道增加，偏绿 = 绿通道增加，偏蓝 = 蓝通道增加，灰 = 基本没动。', font=ft(14), fill=MUTE)
    sheet.save(out_path)
    return out_path

def panel(d, box, title, rows, vmin, vmax, unit, colors):
    x0, y0, x1, y1 = box
    d.rectangle(box, fill=(255, 255, 255), outline=LINE)
    d.text((x0 + 14, y0 + 10), title, font=ft(17, True), fill=INK)
    lab_w = 120
    bx0 = x0 + lab_w
    bx1 = x1 - 78
    top = y0 + 46
    rowh = (y1 - top - 14) / float(len(rows))
    span = float(vmax - vmin)
    zx = bx0 + (0.0 - vmin) / span * (bx1 - bx0)
    d.line((zx, top, zx, y1 - 14), fill=(170, 175, 182), width=1)
    for i, item in enumerate(rows):
        name = item[0]
        val = item[1]
        yy = top + i * rowh + rowh * 0.22
        bh = rowh * 0.56
        d.text((x0 + 10, yy - 2), name, font=ft(13), fill=INK)
        if val is None:
            d.text((bx1 + 8, yy - 2), '--', font=ft(13), fill=MUTE)
            continue
        px = bx0 + (val - vmin) / span * (bx1 - bx0)
        if val >= 0:
            d.rectangle((zx, yy, max(px, zx + 1), yy + bh), fill=colors[0])
        else:
            d.rectangle((min(px, zx - 1), yy, zx, yy + bh), fill=colors[1])
        d.text((bx1 + 8, yy - 2), '%+.1f%s' % (val, unit), font=ft(13), fill=INK)


def delta_chart(data, out_path):
    W, H = 1780, 1240
    img = Image.new('RGB', (W, H), BACK)
    d = ImageDraw.Draw(img)
    d.text((20, 16), '逐档差值总览：第一轮 → 第二轮', font=ft(28, True), fill=INK)
    d.text((20, 54), 'Kodak 2383 是对照组（两轮未改动），它的读数就是本轮噪声地板，约 ±0.3%',
            font=ft(15), fill=MUTE)
    sat_rows = [(n, (data[n]['dsat'] * 100.0) if data[n]['dsat'] is not None else None) for n in ORDER]
    hue_rows = [(n, data[n]['dhue']) for n in ORDER]
    br_rows = [(n, data[n]['dbright'] * 100.0) for n in ORDER]
    gray_rows = []
    for n in ORDER:
        m1 = data[n]['m1']
        m2 = data[n]['m2']
        gray_rows.append((n, sum([(m2['gR'] / m1['gR'] - 1) * 100.0,
                                   (m2['gG'] / m1['gG'] - 1) * 100.0,
                                   (m2['gB'] / m1['gB'] - 1) * 100.0]) / 3.0))
    pw = 860
    ph = 498
    x2 = 900
    panel(d, (20, 92, 20 + pw, 92 + ph), '① 饱和度变化（第二轮 ÷ 第一轮 − 1）',
          sat_rows, -10, 35, '%', (POS, NEG))
    panel(d, (x2, 92, x2 + pw, 92 + ph), '② 色相偏移变化（°，第二轮 − 第一轮）',
          hue_rows, -12, 12, '°', (POS, NEG))
    panel(d, (20, 92 + ph + 34, 20 + pw, 92 + 2 * ph + 34), '③ 亮度变化（第二轮 ÷ 第一轮 − 1）',
          br_rows, -14, 6, '%', (POS, NEG))
    panel(d, (x2, 92 + ph + 34, x2 + pw, 92 + 2 * ph + 34), '④ 中性灰通道差 R/G/B（%，三通道均值）',
          gray_rows, -14, 6, '%', (POS, NEG))
    y = 92 + 2 * ph + 58
    d.text((20, y), '蓝 = 上升，橙 = 下降。④ 的条长是 R/G/B 三通道的平均值，逐通道数值见 comparison.md。',
            font=ft(14), fill=MUTE)
    d.text((20, y + 26), '裁切格数 第一轮 → 第二轮：FL 1→2，PT 11→9，Provia 5→4，ClassicNeg 3→3，RealaAce 6→5，', font=ft(14), fill=MUTE)
    d.text((20, y + 50), 'NostalgicNeg 3→3，GR-Positive 4→4，GR-Negative 5→5，LeicaM9 2→2，Portra400 1→0，其余 0→0。', font=ft(14), fill=MUTE)
    img.save(out_path)
    return out_path


def write_md(data, out_path, title1, title2):
    lines = ['# 两轮对照表', '',
             '| 档 | 槽 | 饱和 %s | 饱和 %s | 饱和Δ | 色相Δ | 亮度Δ | 中性灰 R/G/B Δ | 裁切 |' % (title1, title2),
             '| --- | --- | --- | --- | --- | --- | --- | --- | --- |']
    for n in ORDER:
        e = data[n]
        m1 = e['m1']
        m2 = e['m2']
        ds = ('%+.1f%%' % (e['dsat'] * 100.0)) if e['dsat'] is not None else '--'
        lines.append('| %s | %d | %.3f | %.3f | %s | %+.1f° | %+.1f%% | %+.1f / %+.1f / %+.1f %% | %d → %d |' % (
                      n, e['slot'], m1['sat'], m2['sat'], ds, e['dhue'], e['dbright'] * 100.0,
                      (m2['gR'] / m1['gR'] - 1) * 100.0, (m2['gG'] / m1['gG'] - 1) * 100.0,
                      (m2['gB'] / m1['gB'] - 1) * 100.0, m1['clip'], m2['clip']))
    open(out_path, 'w', encoding='utf-8', newline='\n').write('\n'.join(lines) + '\n')
    return out_path


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--round1', required=True)
    ap.add_argument('--round2', required=True)
    ap.add_argument('--out', required=True)
    ap.add_argument('--cell', type=int, default=62)
    ap.add_argument('--amp', type=float, default=4.0)
    ap.add_argument('--title1', default='第一轮')
    ap.add_argument('--title2', default='第二轮')
    ap.add_argument('--head1', default=None)
    ap.add_argument('--head2', default=None)
    args = ap.parse_args()
    os.makedirs(args.out, exist_ok=True)
    r1 = {'folder': args.round1,
          'chart': json.load(open(os.path.join(args.round1, 'chart.json'), encoding='utf-8')),
          'rows': load_csv(find_csv(args.round1))}
    r2 = {'folder': args.round2,
          'chart': json.load(open(os.path.join(args.round2, 'chart.json'), encoding='utf-8')),
          'rows': load_csv(find_csv(args.round2))}
    data = build_data(r1, r2, args.cell, args.amp)
    h1 = args.head1 or (args.title1 + '（出厂默认包）')
    h2 = args.head2 or (args.title2 + '（第一轮调整包 film-r1）')
    made = []
    for i in range(3):
        chunk = ORDER[i * 6:(i + 1) * 6]
        title = '%s → %s    第 %d / 3 页' % (args.title1, args.title2, i + 1)
        sub = '本页：%s    ·    色卡两轮位置不同，每格按各自轮次的坐标裁切后统一缩放；前两列是照片实测，第三列是测量均值差' % ' · '.join(chunk)
        made.append(page_sheet(chunk, data, args.cell, title, sub,
                               [h1, h2, '差异（实测均值 ×%g）' % args.amp], args.amp,
                               os.path.join(args.out, 'page%d.png' % (i + 1))))
    made.append(delta_chart(data, os.path.join(args.out, 'deltas.png')))
    made.append(write_md(data, os.path.join(args.out, 'comparison.md'), args.title1, args.title2))
    for m in made:
        print(m)


if __name__ == '__main__':
    main()
