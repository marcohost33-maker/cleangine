"""Read-only historical view with explicit provenance limitations."""
from a17_viewer import render as legacy
from a17b_core import validate_partition

def render(o,r):
    validate_partition(o,r)
    s=legacy(o,r).replace('A17','A17b')
    note='Historischer Ergebnisstand; kein frischer Replay, keine Authentifizierung beim Öffnen.'
    if r['result_is_previous_commit']:note+=' Der Nachweis stammt aus einem früheren Commit.'
    return s.replace('<h2>Evidenz</h2>','<h2>Evidenz</h2><p>'+note+'</p>')
