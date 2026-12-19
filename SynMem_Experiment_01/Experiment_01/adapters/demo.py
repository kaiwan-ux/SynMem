"""DEMO ONLY: exact identifier-set difference with an artificial capacity limit.
Not an IBLT, not the original SynMem, never use results in the paper.
"""
from experiment import canonical_valid
DEMO_ONLY=True
PROVENANCE={'implementation':'synthetic exact-difference demo, no SQLite or IBLT','capacity':32}
def recover(method,observed,authority):
    valid={k:b for k,b in observed.items() if canonical_valid(k,b)}
    verified=method.startswith('verified') or method=='synmem'
    attempted=False
    def ret(candidate,path):
        return dict(released=candidate if not verified or (candidate is not None and authority.accept(candidate)) else None,path=path,fallback_attempted=attempted)
    if verified and authority.accept(valid): return ret(valid,'direct')
    try:
        if method in ('verified_full','verified_index'):
            attempted=True; return ret(authority.full(),'full_or_index_demo')
        keys=authority.keys(); miss=keys-valid.keys(); extra=valid.keys()-keys
        if len(miss)+len(extra)<=32:
            repaired={k:b for k,b in valid.items() if k not in extra}; repaired.update(authority.fetch(miss))
            if not verified or authority.accept(repaired): return ret(repaired,'sparse_demo')
        if method in ('raw_resync','synmem'):
            attempted=True; return ret(authority.full(),'fallback_demo')
        return ret(valid if method=='raw_sparse' else None,'decode_refusal')
    except OSError:
        return ret(valid if method=='raw_sparse' else None,'authority_unavailable')
