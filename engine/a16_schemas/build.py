import json
from pathlib import Path
D=Path(__file__).parent
meta={'$schema':'https://json-schema.org/draft/2020-12/schema'}
rat={'type':'string','pattern':r'^-?(0|[1-9][0-9]*)(/[1-9][0-9]*)?$','maxLength':2048}
hash={'type':'string','pattern':'^[0-9a-f]{64}$'}
num={'type':'integer','minimum':0}
def obj(p):return {'type':'object','properties':p,'required':list(p),'additionalProperties':False}
def const(x):return {'const':x}
def arr(n):return {'type':'array','items':rat,'minItems':n,'maxItems':n}
ops=[('research-engine','area_interval',{},'CLOSED_EPSILON_PSEUDOSPECTRUM_IN_DOMAIN'),('q-forge','window_interval',{'window':arr(4)},'BOUNDED_WINDOW_ONLY_NOT_GLOBAL_STABILITY'),('liouscope','point_resolvent',{'point':arr(2)},'MATRIX_2_NORM_POINT_ONLY_NOT_TRANSIENT_BOUND'),('validator-engine','evidence',{},'STORED_EVIDENCE_NOT_FRESH_REPLAY'),('3d-factory','partition',{},'COMPLEX_PLANE_RECTANGLES_NOT_3D_GEOMETRY')]
req={'oneOf':[obj({'schema':const('cg-a16-request-v1'),'consumer':const(c),'operation':const(o),'claim_sha256':hash,'params':obj({k:{**v,'items':{**rat,'maxLength':48}} for k,v in p.items()})}) for c,o,p,s in ops]}
# JSON Schema checks structure. Canonical rational reduction, relational constraints and lexical JSON use the runtime contract.
area={'window':arr(4),'window_area':rat,'interval':arr(2),'inside_area':rat,'outside_area':rat,'unknown_area':rat,'unknown_fraction':rat}
tag={'enum':['INSIDE','OUTSIDE','UNKNOWN']};budget=obj({k:num for k in ('probes','cpu_s','wall_s','arithmetic_calls')})
data=[obj(area),obj({**area,'closed_window_excluded':{'type':'boolean'}}),obj({'point':arr(2),'classification':tag,'sigma_min_relation':{'enum':['LE','GT','NOT_ESTABLISHED']},'epsilon':rat,'resolvent_2norm':obj({'relation':{'enum':['GE','LT','SINGULAR','NONSINGULAR','NOT_ESTABLISHED']},'threshold':{'anyOf':[rat,{'type':'null'}]},'singular_convention':const('INFINITE_RESOLVENT_NORM')}),'boundary_rule':const('ANY_CERTIFIED_CLOSED_CELL_CONTRADICTION_REJECTED')}),obj({'committed_replayed':num,'history':const('DUAL_MATH_REPLAYED'),'historical_observations':const('SCHEMA_AND_CONSISTENCY_ONLY'),**{k:hash for k in ('receipt_sha256','snapshot_sha256','certificate_sha256','inner_job_sha256','source_runtime_sha256')}}),obj({'domain':arr(4),'cells':{'type':'array','minItems':1,'maxItems':128,'items':obj({'path':{'type':'string','pattern':'^[0123]{0,6}$'},'box':arr(4),'tag':tag})},'area':obj(area)})]
common={'schema':const('cg-a16-response-v1'),**{k:hash for k in ('request_sha256','claim_sha256','certificate_digest','receipt_sha256','snapshot_sha256','source_head','response_sha256')},'sequence':num,'latest_operation':{'enum':['RESERVED','RUNNING','COMMITTED','FAILED','ABANDONED']},'source_commit_index':num,'result_is_previous_commit':{'type':'boolean'},'dimension':{'type':'integer','minimum':1,'maximum':8},'epsilon':rat,'domain':arr(4),'reserved':budget,'remaining':budget,'assurance':const('AUTHENTICATED_STORED_DUAL_REPLAY'),'fresh_replay':const(False),'formal':const('NOT_RUN'),'optimization':const('NOT_PROVEN_OPTIMAL'),'release':const('HOLD')}
resp={'oneOf':[obj({**common,'consumer':const(c),'operation':const(o),'scope':const(s),'data':d}) for (c,o,p,s),d in zip(ops,data)]}
for name,x in [('request',req),('response',resp),('error',obj({'schema':const('cg-a16-error-v1'),'code':{'type':'string','pattern':'^[A-Z0-9_]+$'},'release':const('HOLD')}))]: (D/(name+'.json')).write_text(json.dumps({**meta,**x},indent=2)+'\n')
