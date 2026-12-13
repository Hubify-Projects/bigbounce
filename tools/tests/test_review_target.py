import copy
import sys
import unittest
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from check_review_target import CONTROLS, DEPLOYMENT, inspect

class TargetTest(unittest.TestCase):
    def test_deployment_and_controls(self):
        baseline = dict(url=f'https://{DEPLOYMENT}.convex.cloud', functions=[dict(identifier='existing')])
        proposed = copy.deepcopy(baseline)
        for name, (kind, fields) in CONTROLS.items():
            proposed['functions'].append(dict(identifier='reviewWriteAuthority.js:'+name,
                functionType=kind, visibility=dict(kind='internal'), args=dict(value=dict.fromkeys(fields))))
        self.assertEqual(inspect(baseline, proposed), 'controls absent')
        self.assertEqual(inspect(proposed, proposed), 'contracts match')
        setup = dict(proposed, functions=proposed['functions'][:3])
        self.assertEqual(inspect(setup, proposed), 'bootstrap only')
        for wrong in [dict(proposed, functions=proposed['functions'][:2]),dict(proposed,url='https://other.convex.cloud'),
                      dict(proposed,functions=proposed['functions'][:-1]),
                      dict(proposed,functions=proposed['functions']*2),
                      dict(baseline,functions=[dict(identifier='existing', changed=True)])]:
            with self.assertRaises(ValueError):
                inspect(wrong, proposed)
        proposed['functions'][-1]['visibility']['kind']='public'
        with self.assertRaises(ValueError):
            inspect(baseline, proposed)

if __name__ == '__main__':
    unittest.main()
