"""The record of the delivered tests inside the profile, and two of the modules run again."""
import json, unittest
import a17g4_layers as L
import a17g4_profile as Q
from cg_contract import sha

RECORD = json.loads((L.ROOT / L.RECORD).read_text())


class Layers(unittest.TestCase):
    def test_record_belongs_to_this_profile(self):
        self.assertEqual(RECORD['profile_sha256'], sha((L.ROOT / Q.RECORD).read_bytes())); self.assertEqual(RECORD['tests_sha256'], {m: sha((L.ROOT / f'{m}.py').read_bytes()) for m in L.MODULES}); self.assertEqual([x['module'] for x in RECORD['modules']], list(L.MODULES))

    def test_only_the_expected_tests_differ(self):
        got = {k: v for x in RECORD['modules'] for k, v in x['not_passed'].items()}; self.assertEqual(set(got), set(L.EXPECTED)); self.assertTrue(all(x['profile_unchanged'] and x['skipped'] == 0 for x in RECORD['modules'])); self.assertEqual((sum(x['tests'] for x in RECORD['modules']), len(got)), (449, 16))
        for k, why in L.EXPECTED.items():
            with self.subTest(k): self.assertRegex(got[k], {L.SEARCH: '^AssertionError', L.STORED: 'Invalid: REPORT_SCOPE$', L.HOST: 'RUNTIME_IDENTITY'}[why])
        bound = {x.split('#')[0].strip().removeprefix('engine/') for x in (L.ROOT.parent / 'ci/host_bound_tests.txt').read_text().splitlines()} - {''}; self.assertEqual({k for k, why in L.EXPECTED.items() if why == L.HOST}, bound)

    def test_again(self):
        """The record was made with the optional package jsonschema. Without it test_a16 leaves out its one test of the schemas, here as in the delivered profile."""
        try: import jsonschema
        except ImportError: jsonschema = None
        for m, left_out in (('test_a16', int(jsonschema is None)), ('test_a17d', 0)):
            with self.subTest(m): self.assertEqual(L.run(m), {**next(x for x in RECORD['modules'] if x['module'] == m), 'skipped': left_out})


if __name__ == '__main__': unittest.main()
