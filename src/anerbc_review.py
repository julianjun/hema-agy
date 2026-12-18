"""Second pass on the private output of audit_anerbc.py. No images are written.

Use the same two arguments. The index flags candidates for review, never a new split.
"""
from collections import Counter, defaultdict
from concurrent.futures import ProcessPoolExecutor
from itertools import combinations
from pathlib import Path
import argparse
import csv
import json

import cv2
import numpy as np

if __package__:
    from . import audit_anerbc as audit
else:
    import audit_anerbc as audit


def check(group):
    stats = Counter()
    packed = []
    for key in group:
        blob = audit.read('I', 'Binary_segmented', key)
        m = cv2.imdecode(np.frombuffer(blob, np.uint8), cv2.IMREAD_UNCHANGED)
        gray = cv2.cvtColor(m, cv2.COLOR_BGR2GRAY)
        fg = gray < 128
        stats['all_gray_fg'] += int(fg.all())
        stats['empty_gray_fg'] += int(not fg.any())
        stats['all_blue_fg'] += int((m[:, :, 0] < 128).all())
        stats['gray_blue_different'] += int(np.count_nonzero(fg != (m[:, :, 0] < 128)))
        if m.shape[2] == 4:
            stats['alpha'] += 1
            stats['transparent'] += int(np.count_nonzero(m[:,:,3] != 255))
            for kind in ['RGB_segmented', 'Binary_segmented']:
                def decode(ver, k):
                    buf = audit.read(ver, kind, k)
                    return cv2.imdecode(np.frombuffer(buf, np.uint8), cv2.IMREAD_COLOR)
                big = decode('I', key)
                for j in range(12):
                    r,c = divmod(j,4)
                    small = decode('II', f'0{key[:3]}_{j+1:02}_{key[-1]}')
                    stats[kind+'_equal_without_alpha'] += int(np.array_equal(
                        big[r*320:r*320+320, c*306:c*306+306], small))
        packed.append(fg)
    scores = [float((a & b).sum() / max(1,(a | b).sum())) for a,b in combinations(packed,2)]
    return dict(stats), scores


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('archive',type=Path)
    p.add_argument('output',type=Path)
    args = p.parse_args()
    out = args.output
    with (out/'families.tsv').open() as f:
        rows = list(csv.DictReader(f,delimiter='\t'))
    groups = defaultdict(list)
    folders = defaultdict(set)
    flags = defaultdict(set)
    for row in rows:
        key = row['parent']
        if row['edition']=='I':
            groups[row['sha']].append(key)
            folders[row['sha']].add(row['folder'])
        if int(row['fg']) in (0,int(row['w'])*int(row['h'])):
            flags[key].add('constant_blue_threshold')
        if int(row['rgb_disagree'])>.05*int(row['w'])*int(row['h']):
            flags[key].add('rgb_disagree_gt5pct')
        if row['edition']=='II' and len({row[k] for k in ('sha_pos','mask_pos','rgb_pos')})!=1:
            flags[key].add('verify_tile_channels')
    outrows = []
    stats = Counter()
    allscores = []
    with ProcessPoolExecutor(6,initializer=audit.init,initargs=(args.archive,)) as pool:
        checks = pool.map(check, groups.values(),chunksize=10)
        for (sha,keys),(c,scores) in zip(groups.items(),checks):
            stats.update(c)
            allscores.extend(scores)
            issues=set().union(*(flags[k] for k in keys))
            if len(folders[sha])>1:
                issues.add('conflicting_folder_label')
            if scores:
                issues.add('multiple_masks')
            outrows.append(dict(pixel_group=sha,parents=','.join(keys),n=len(keys),
                                folders=','.join(sorted(folders[sha])),
                                min_gray_mask_iou=min(scores,default=''),
                                review=','.join(sorted(issues))))
    audit.export(outrows,out/'group_review.tsv')
    stats['duplicate_pairs'] = len(allscores)
    stats['same_gray_mask_pairs'] = allscores.count(1.)
    stats['pairs_below_0.9'] = sum(v<.9 for v in allscores)
    stats['groups_with_flags'] = sum(bool(r['review']) for r in outrows)
    stats['cross_folder_records'] = sum(r['n'] for r in outrows if ',' in r['folders'])
    data = dict(stats=stats, quantiles_iou=np.percentile(allscores,[0,10,50,90,100]).tolist())
    (out/'group_qc.json').write_text(json.dumps(data,indent=2)+'\n')


if __name__=='__main__':
    main()
