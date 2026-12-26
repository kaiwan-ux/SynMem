"""Mixed corruption is deterministic and evaluator-only."""
import random
from e06_runner_reference import damage as original_damage
from core import DurableStore
def damage(target,d,fault,seed):
    if fault!='mixed':return original_damage(target,d,fault,seed)
    # 2 identifiers per stale substitution. Roughly half the symmetric
    # difference from stale substitutions and half from deletions.
    stale_count=d//4
    observed,*_=original_damage(target,2*stale_count,'stale',seed)
    remaining=sorted(set(observed)&set(target))
    for k in random.Random(seed^0x7C2026).sample(remaining,d-2*stale_count):observed.pop(k)
    valid={k for k,b in observed.items() if DurableStore.valid(k,b)}
    missing=len(set(target)-valid);extra=len(valid-set(target))
    if missing+extra!=d:raise RuntimeError('mixed fault difference mismatch')
    return observed,d,missing,extra
