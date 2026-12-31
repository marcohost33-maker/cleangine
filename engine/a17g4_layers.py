"""A17g4: the delivered tests of the layers above the search, run inside the profile.

    python a17g4_layers.py OUT [MODULE ...]

For each module a new directory: the files of the profile, and beside them the tests with their helpers and stored examples. The
tests are the delivered ones, unchanged. A test may differ from its delivered result for two reasons only: it expects a number that the
delivered search finds, or it reads a stored report or job of the delivered profile, which this profile refuses.
OUT lists every test that did not pass; EXPECTED names the reason of each. Everything else is a finding.
"""
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
import json, re, shutil, subprocess, sys, tempfile
import a17g4_profile as Q
from cg_contract import sha

ROOT = Path(__file__).resolve().parent; RECORD = 'A17g4_LAYERS.json'
MODULES = ('test_a15', 'test_a15b', 'test_a15c', 'test_a16', 'test_a16b', 'test_a16c', 'test_a16d', 'test_a17', 'test_a17b', 'test_a17c', 'test_a17d', 'test_a17e', 'test_a17f', 'test_a17g', 'test_a17g3b', 'test_a17g3b_anchor')
SEARCH = 'expects the certificate, or its interval, of the delivered search'; STORED = 'reads a stored report of the delivered profile, which is refused by its name'
HOST = 'reads an archived job; refused on every host but its own, in the delivered profile too (ci/host_bound_tests.txt)'
EXPECTED = {**dict.fromkeys(('test_a15.TestA15.test_same_certificate_as_a13', 'test_a15c.Store.test_two_epochs_and_view', 'test_a16.Consumer.test_area', 'test_a16.Consumer.test_previous_commit_after_abandon', 'test_a17.Core.test_actual_interval', 'test_a17.Core.test_html'), SEARCH),
            **dict.fromkeys(('test_a17c.Tests.test_demo', 'test_a17c.Tests.test_html', 'test_a17c.Tests.test_real_transfer'), STORED),
            **{f'test_a15b.TestA15b.test_{x}': HOST for x in ('archived_dual_replay', 'claim_mismatch', 'empty_observations_red_green', 'false_probe_scope', 'invalid_cache_red_green', 'invalid_meter_red_green', 'resume_compare_and_swap')}}


def place(d):
    """The profile in d, and what the tests need beside it. A file of the profile is never replaced."""
    Q.build(d)
    for p in ROOT.rglob('*'):
        n = p.relative_to(ROOT)
        if p.is_file() and '__pycache__' not in n.parts and not n.name.startswith(('A17g2', 'A17g4', 'test_a17g4')) and not (d / n).exists(): (d / n).parent.mkdir(parents=True, exist_ok=True); shutil.copy2(p, d / n)
    return d


def run(module):
    with tempfile.TemporaryDirectory(prefix='cg-a17g4-layers-') as t:
        d = place(Path(t).resolve() / 'profile'); new = Q.contents()
        p = subprocess.run([sys.executable, '-B', '-m', 'unittest', '-v', module], cwd=d, capture_output=True, text=True); same = all((d / n).read_bytes() == raw for n, raw in new.items())
    count = re.findall(r'^Ran (\d+) tests? in', p.stderr, re.M); notes = {}
    for block in re.split(r'^={70}$', p.stderr, flags=re.M)[1:]:
        head = re.match(r'\s*(FAIL|ERROR): (\S+) \((\S+?)\)', block); last = [x for x in block.split('-' * 70)[1].strip().splitlines() if re.match(r'[\w.]+(Error|Invalid|Exception)\b', x)]
        if head: notes.setdefault(head[3] if head[3].endswith(head[2]) else f'{head[3]}.{head[2]}', (last[-1] if last else head[1])[:160])
    return dict(module=module, tests=int(count[0]) if count else None, skipped=len(re.findall(r'\.\.\. skipped ', p.stderr)), not_passed=notes, profile_unchanged=same)


def record(modules=MODULES):
    with ThreadPoolExecutor(4) as pool: out = list(pool.map(run, modules))
    return dict(schema='cg-a17g4-layers-v1', release='HOLD', profile_sha256=sha((ROOT / Q.RECORD).read_bytes()), tests_sha256={m: sha((ROOT / f'{m}.py').read_bytes()) for m in modules}, modules=out)


if __name__ == '__main__':
    text = json.dumps(record(sys.argv[2:] or MODULES), indent=1, sort_keys=True) + '\n'
    with open(sys.argv[1], 'x') as f: f.write(text)
