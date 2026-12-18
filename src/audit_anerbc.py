"""Audit AneRBC v1 without extracting records, changing splits or removing images.

Usage: python src/audit_anerbc.py ~/dataset/anerbc/raw/AneRBC.zip runs/_dedup/anerbc
Keep the generated files private. Report digests are linkage clues, not patient IDs.
"""
import argparse
from collections import Counter, defaultdict
from concurrent.futures import ProcessPoolExecutor
import csv
from hashlib import sha256
import json
from pathlib import Path
from zipfile import ZipFile

import cv2
import numpy as np


def digest(x):
    return sha256(x).hexdigest()


def init(archive):
    global z, paths
    cv2.setNumThreads(1)
    z = ZipFile(archive)
    paths = {}
    for name in z.namelist():
        if name.endswith(('.png', '.txt')) and '/AneRBC-I' in name:
            edition, folder, kind, file = name.split('/')[-4:]
            key = (edition, kind, Path(file).stem)
            if key in paths or folder[0].lower() != key[2][-1]:
                raise ValueError(key)
            paths[key] = name
    if len(paths) != 43000:
        raise ValueError("Unexpected inventory. Check edition.")


def read(ver, kind, key):
    return z.read(paths['AneRBC-' + ver, kind, key])


def read_image(ver, key):
    data = {}
    arrays = []
    for kind in ['Original_images', 'Binary_segmented', 'RGB_segmented']:
        raw = read(ver, kind, key)
        img = cv2.imdecode(np.frombuffer(raw, np.uint8), cv2.IMREAD_UNCHANGED)
        data[kind] = digest(raw)
        data[kind + '_shape'] = 'x'.join(map(str, img.shape))
        arrays.append(img)
    im, mask, rgb = arrays
    h, w = im.shape[:2]
    if any(arr.shape[:2] != (h, w) for arr in arrays):
        raise ValueError('Geometry conflict ' + key)
    gray = cv2.cvtColor(im, cv2.COLOR_BGR2GRAY)
    small = cv2.resize(gray, (9, 8), interpolation=cv2.INTER_AREA)
    data.update(w=w, h=h, sha=digest(im), dhash=np.packbits(small[:, 1:] > small[:, :-1]).tobytes().hex(),
                mask=digest(mask), rgb=digest(rgb))
    chan = mask if mask.ndim == 2 else mask[:, :, 0]
    multi = mask.ndim == 3 and any(not np.array_equal(chan, c) for c in cv2.split(mask)[1:3])
    fg = chan < 128
    # These are diagnostics, not an exported training mask.
    support = np.min(rgb[:, :, :3], axis=2) < 245
    data.update(non_gray=int(multi), midtones=int(((chan > 0) & (chan < 255)).sum()),
                values=int(np.count_nonzero(np.bincount(chan.ravel()))), fg=int(fg.sum()),
                rgb_disagree=int((fg != support).sum()), edge=int(fg[0].any() or fg[-1].any()
                                                                 or fg[:, 0].any() or fg[:, -1].any()))
    return data, arrays


def audit(arg):
    i, suffix = arg
    parent = f'{i:03}_{suffix}'
    row, arrays = read_image('I', parent)
    row.update(key=parent, parent=parent, edition='I', folder=suffix)
    for kind in ['CBC_reports', 'Morphology_reports']:
        raw = read('I', kind, parent)
        row[kind] = digest(raw)
        row[kind + '_same'] = int(raw == read('II', kind, parent))
        row[kind + '_bytes'] = len(raw)
    index = [dict() for _ in arrays]
    for r in range(3):
        for c in range(4):
            for a, lookup in zip(arrays, index):
                tile = a[r*320:(r+1)*320, c*306:(c+1)*306]
                lookup[digest(tile.tobytes())] = 1 + 4*r + c
    result = [row]
    for j in range(1, 13):
        key = f'{i:04}_{j:02}_{suffix}'
        tile, _ = read_image('II', key)
        tile.update(key=key, parent=parent, edition='II', folder=suffix)
        for field, lookup in zip(['sha', 'mask', 'rgb'], index):
            tile[field + '_pos'] = lookup.get(tile[field], 0)
        result.append(tile)
    return result


def export(rows, path):
    keys = list(dict.fromkeys(k for row in rows for k in row))
    with path.open('w', newline='') as f:
        wr = csv.DictWriter(f, keys, delimiter='\t')
        wr.writeheader()
        wr.writerows(rows)


def review(rows, dest):
    flags = defaultdict(set)
    totals = {}
    for edition in ['I', 'II']:
        group = [row for row in rows if row['edition'] == edition]
        stats = totals[edition] = {}
        for k in ['Original_images_shape','Binary_segmented_shape','RGB_segmented_shape',
                  'non_gray','edge','CBC_reports_same','Morphology_reports_same']:
            stats[k] = Counter(row[k] for row in group if k in row)
        for k in ['midtones','values','fg','rgb_disagree']:
            v = [row[k] for row in group]
            stats[k] = {'nonzero':sum(bool(x) for x in v),
                        'q':np.percentile(v,[0,10,50,90,100]).tolist()}
        fields = ['sha','Original_images','mask','Binary_segmented','rgb','RGB_segmented']
        if edition == 'I':
            fields += ['CBC_reports','Morphology_reports']
        for field in fields:
            values = defaultdict(list)
            for row in group:
                values[row[field]].append(row)
            repeated = [l for l in values.values() if len(l)>1]
            stats[field] = dict(unique=len(values), repeated_groups=len(repeated),
                                affected=sum(map(len,repeated)),
                                across_folders=sum(len({r['folder'] for r in l})>1 for l in repeated),
                                differing_masks=sum(len({r['mask'] for r in l})>1 for l in repeated))
            if field in ('sha','mask','CBC_reports'):
                for l in repeated:
                    for row in l:
                        flags[row['parent']].add('repeat_' + edition + '_' + field)
        if edition == 'II':
            for field in ['sha_pos','mask_pos','rgb_pos']:
                stats[field] = Counter(row[field] for row in group)
            stats['position_mismatch'] = sum(not r['sha_pos'] or len({r[k] for k in
                ('sha_pos','mask_pos','rgb_pos')})>1 for r in group)
            for g in range(0, len(group), 12):
                for field in ('sha_pos','mask_pos','rgb_pos'):
                    if set(r[field] for r in group[g:g+12]) != set(range(1,13)):
                        flags[group[g]['parent']].add('incomplete_grid_'+field)
        for row in group:
            if row['non_gray']:
                flags[row['parent']].add('color_channels')
            if row['fg'] in (0, row['w']*row['h']):
                flags[row['parent']].add('constant_support_' + edition)
            if row['rgb_disagree'] > .05*row['w']*row['h']:
                flags[row['parent']].add('rgb_support_diff_gt5pct_' + edition)
            if edition=='II' and (not row['sha_pos'] or row['sha_pos'] != row['mask_pos']
                                  or row['sha_pos'] != row['rgb_pos']):
                flags[row['parent']].add('tile_alignment')
    totals['review_flags'] = Counter(t for l in flags.values() for t in l)
    totals['flagged_parents'] = len(flags)
    export([{'parent':k,'reasons':','.join(sorted(v))} for k,v in sorted(flags.items())],
           dest/'review.tsv')
    (dest/'diagnostics.json').write_text(json.dumps(totals,indent=2)+'\n')


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('archive', type=Path)
    parser.add_argument('output', type=Path)
    parser.add_argument('--workers', type=int, default=6)
    args = parser.parse_args()
    args.output.mkdir(parents=True, exist_ok=True)
    jobs = [(i,s) for s in 'ah' for i in range(1,501)]
    with ProcessPoolExecutor(args.workers,initializer=init,initargs=(args.archive,)) as pool:
        rows = [r for family in pool.map(audit,jobs,chunksize=5) for r in family]
    export(rows, args.output/'families.tsv')
    review(rows,args.output)


if __name__ == '__main__':
    main()
