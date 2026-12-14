"""Exact witness lower bound for the continuous-time 2-norm Kreiss constant.
Assumes z in the open right half-plane and nonsingular (zI-A).
A stable-matrix transient interpretation requires an independently proved stability
condition, not supplied by this module. No global maximization claim.
"""
from cg_contract import *
import cg_verify as V

def lower_squared(o,z,v):
    q=parse(o);z=cpair(z);need(z[0]>0,'RIGHT_HALF_PLANE');need(type(v) is list and len(v)==q.n,'WITNESS_SHAPE');w=[cpair(a) for a in v];r=[a[0] for a in w]+[a[1] for a in w];norm=sum(a*a for a in r);need(norm>0,'ZERO_VECTOR');m=V.real_matrix(q,z);den=sum(sum(a*b for a,b in zip(row,r))**2 for row in m);need(den>0,'ZERO_RESIDUAL');# Check nonsingularity using exact real Gram (no epsilon).
    h=[[sum(row[i]*row[j] for row in m) for j in range(2*q.n)] for i in range(2*q.n)];need(V.positive(h),'SINGULAR_RESOLVENT')
    return z[0]**2*norm/den

def certificate(o,z,v):
    return {'schema':'cg-kreiss-witness-v1','claim_sha256':sha(canonical(o)),'z':z,'vector':v,'lower_squared':str(lower_squared(o,z,v)),'scope':'SINGLE_RESOLVENT_POINT','release':'HOLD'}

def verify(o,c):
    keys(c,'schema claim_sha256 z vector lower_squared scope release');need(c['schema']=='cg-kreiss-witness-v1' and c['scope']=='SINGLE_RESOLVENT_POINT' and c['release']=='HOLD' and c['claim_sha256']==sha(canonical(o)),'CLAIM_BINDING');need(rat(c['lower_squared'],4096)==lower_squared(o,c['z'],c['vector']),'BOUND_MISMATCH');return c['lower_squared']
