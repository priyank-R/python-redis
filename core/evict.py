import logging

from core.store import Delete, store


logger = logging.getLogger()

def evictFirst():
    for k,v in store.items():
        Delete(k)
        break

def evict():
    evictFirst()