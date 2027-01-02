import hashlib


def hash_key(raw_key):
    return hashlib.sha256(raw_key.encode()).hexdigest()
