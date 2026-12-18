"""The text snapshot must be internally consistent without access to local images."""
import json
import unittest
from collections import Counter
from pathlib import Path


class DatasetAtlasTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        root = Path(__file__).resolve().parents[1]
        cls.snapshot = json.loads((root / 'lab/dashboard/static/atlas.json').read_text())
        cls.sets = cls.snapshot['sets']

    def test_inventory(self):
        self.assertEqual(len({v['slug'] for v in self.sets.values()}), 23)
        self.assertEqual(sum(v['pool'] for v in self.sets.values()), 100023)
        self.assertEqual(sum(v['pool'] > 0 for v in self.sets.values()), 13)
        for v in self.sets.values():
            self.assertTrue(v['roles'] and v['process'] and v['note'])
            self.assertLessEqual(v['donors'], v['pool'])
            for g in v['splits'].values():
                self.assertTrue(g['examples'])
                if v['kind'] == '分割':
                    self.assertEqual(g['area'], sorted(g['area']))
                    for key in ('multi', 'blank', 'edge'):
                        self.assertTrue(0 <= g[key] <= g['n'])
                if v['kind'] == '分类':
                    self.assertEqual(sum(g['labels'].values()), g['n'])
                for example in g['examples']:
                    self.assertNotIn('file', example)
                    self.assertNotIn('patient', example)

    def test_actual_pairs(self):
        edges = self.snapshot['edges']
        self.assertEqual(Counter(e['table'] for e in edges), {'dense':28, 'classification':13, 'transfer':48})
        tri = {'D1', 'D2', 'WB', 'RG'}
        binary = {'Nu', 'KRD'}
        actual = {(e['src'], e['dst'], e['task']) for e in edges if e['table'] == 'dense'}
        expected = {(a, b, 'tri') for a in tri for b in tri if a != b}
        expected |= {(a, b, 'bin') for a in tri for b in binary}
        expected |= {(b, a, 'bin') for a in tri for b in binary}
        self.assertEqual(actual, expected)
        for e in edges:
            g = self.sets[e['dst']]['splits'][e['split']]
            self.assertEqual(len(e['scores']), 9)
            if e['task'] == 'five':
                self.assertEqual(e['n'], sum(g['five'].values()))
            elif e['task'] == 'two':
                self.assertEqual(e['n'], g['five']['neutrophil'] + g['five']['lymphocyte'])
            else:
                self.assertEqual(e['n'], g['n'])
            for scores in e['scores'].values():
                self.assertEqual(len(scores), {'tri':4, 'bin':3}.get(e['task'], 1))
                self.assertTrue(all(0 <= score <= 100 for score in scores))
