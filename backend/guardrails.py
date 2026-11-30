from . import config
def grounded(hits, expected=None):
    threshold=config.THRESHOLD if config.LIVE else .14
    return bool(hits and hits[0]['score']>=threshold and (expected is None or hits[0]['id']==expected))
