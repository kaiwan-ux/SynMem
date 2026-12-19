"""Copy to project.py, implement against actual SynMem code, then validate.
Do not set DEMO_ONLY=False until real functions and instrumentation are wired.
"""
DEMO_ONLY=None
PROVENANCE={'git_commit':'REQUIRED','implementation':'REQUIRED','baseline_mapping':'REQUIRED'}
def recover(method,observed,authority):
    # Inputs: integer -> canonical bytes; authority.epoch, .certificate (hex),
    # .available, .keys(), .fetch(keys), .full() and .accept(candidate).
    # Return {'released': dict_or_None, 'path': str, 'fallback_attempted': bool}.
    # Do NOT replace the actual gate with authority.accept() for SynMem arms.
    # Map exceptions that truly mean no state release to released=None; do not
    # conceal unexpected implementation exceptions.
    raise NotImplementedError('Connect the original SynMem recovery implementation and baseline methods.')
