"""A2 bounded, versioned, exact input contract. No float or implicit conversion."""
from fractions import Fraction as F
from dataclasses import dataclass
import json,hashlib,re
from pathlib import Path
MAX_INPUT=65536
MAX_CERT=8*1024*1024
class Invalid(ValueError): pass
def need(ok,reason):
    if not ok: raise Invalid(reason)
def keys(o,names): need(type(o) is dict and set(o)==set(names.split()),'FIELDS')
def integer(x,a,b):
    need(type(x) is int and a<=x<=b,'INTEGER_RANGE');return x
def rat(s,limit=48):
    need(type(s) is str and len(s)<=limit and re.fullmatch(r'-?(0|[1-9][0-9]*)(/[1-9][0-9]*)?',s) is not None,'RATIONAL_SYNTAX')
    try: x=F(s)
    except ValueError as e: raise Invalid('RATIONAL_PARSE') from e
    need(str(x)==s,'RATIONAL_NONCANONICAL');return x
def cpair(v,limit=48):
    need(type(v) is list and len(v)==2,'COMPLEX_SHAPE');return tuple(rat(x,limit) for x in v)
def load(b,limit=MAX_INPUT):
    need(type(b) is bytes and len(b)<=limit,'INPUT_SIZE')
    def pairs(seq):
        d={}
        for k,v in seq:
            need(k not in d,'DUPLICATE_KEY');d[k]=v
        return d
    def bad(s): raise Invalid('NONINTEGER_JSON_NUMBER')
    def boundedint(s):
        need(len(s)<=9,'INTEGER_LENGTH');need(s!='-0','INTEGER_NONCANONICAL');return int(s)
    try: return json.loads(b.decode('utf-8'),object_pairs_hook=pairs,parse_constant=bad,parse_float=bad,parse_int=boundedint)
    except (ValueError,UnicodeError,RecursionError) as e:
        if isinstance(e,Invalid):raise
        raise Invalid('JSON_PARSE') from e
def read(p,limit):
    with open(p,'rb') as f:b=f.read(limit+1)
    need(len(b)<=limit,'INPUT_SIZE');return b
def canonical(o):return json.dumps(o,sort_keys=True,separators=(',',':'),ensure_ascii=True,allow_nan=False).encode('ascii')
def sha(b):return hashlib.sha256(b).hexdigest()
def area(b):return (b[1]-b[0])*(b[3]-b[2])
def split(b,axis):
    i=2*axis;m=(b[i]+b[i+1])/2;l=list(b);r=list(b);l[i+1]=m;r[i]=m;return tuple(l),tuple(r)
def corners(b):return [(x,y) for x in b[:2] for y in b[2:]]
@dataclass(frozen=True)
class Claim:
    a:tuple;domain:tuple;eps:F;depth:int;budget:int;target:F
    @property
    def n(self):return len(self.a)
def parse(o):
    keys(o,'schema matrix domain epsilon depth budget target_unknown');need(o['schema']=='cg-a3-claim-v1','SCHEMA');m=o['matrix'];need(type(m) is list and 1<=len(m)<=8 and all(type(r) is list and len(r)==len(m) for r in m),'MATRIX_SHAPE');a=tuple(tuple(cpair(x) for x in r) for r in m)
    b=o['domain'];need(type(b) is list and len(b)==4,'DOMAIN_SHAPE');b=tuple(rat(x) for x in b);need(b[0]<b[1] and b[2]<b[3],'DOMAIN_ORDER');e=rat(o['epsilon']);t=rat(o['target_unknown']);need(e>=0 and 0<=t<=1,'PARAMETER_RANGE');return Claim(a,b,e,integer(o['depth'],0,6),integer(o['budget'],1,128),t)
