"""What the tests and the stand-ins share. It imports little, because a stand-in starts many hundred times."""
import base64
import json
import os

REPOSITORY, SITE = "somebody/copy", "https://copy.example"


def sha256(data):
    import hashlib
    return hashlib.sha256(data).hexdigest()


def write(path, data=b"", mode=None):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "wb") as file:
        file.write(data.encode("utf-8") if isinstance(data, str) else data)
    if mode is not None:
        os.chmod(path, mode)


def read(path):
    with open(path, encoding="utf-8") as file:
        return file.read()


def read_bytes(path):
    with open(path, "rb") as file:
        return file.read()


def index_text(packs, generated="2026-01-02T03:04:05Z"):
    """An index as the signing script writes it."""
    index = {"schema": 1, "generated": generated, "packs": packs}
    return (json.dumps(index, indent=2, sort_keys=True, ensure_ascii=False, separators=(",", " : ")) + "\n").encode("utf-8")


# Ed25519 (RFC 8032), to sign with a test key where there is no Swift. It is written apart from Scripts/check-index.py,
# whose check of the signature stays as it is.
P = 2**255 - 19
ORDER = 2**252 + 27742317777372353535851937790883648493
D = -121665 * pow(121666, P - 2, P) % P
BASE = (15112221349535400772501151409588531511454012693041857206046113283949847762202,
        46316835694926478169428394003475163141307993866256225615783033603165251855960)


def multiplied(scalar):
    """scalar times the base point, as 32 bytes."""
    def add(p, q):
        a, b = (p[1] - p[0]) * (q[1] - q[0]) % P, (p[1] + p[0]) * (q[1] + q[0]) % P
        c, d = 2 * p[3] * q[3] * D % P, 2 * p[2] * q[2] % P
        return (b - a) * (d - c) % P, (d + c) * (b + a) % P, (d - c) * (d + c) % P, (b - a) * (b + a) % P

    result, step = (0, 1, 1, 0), (BASE[0], BASE[1], 1, BASE[0] * BASE[1] % P)
    while scalar:
        if scalar & 1:
            result = add(result, step)
        step, scalar = add(step, step), scalar >> 1
    inverse = pow(result[2], P - 2, P)
    return (result[1] * inverse % P | (result[0] * inverse % P & 1) << 255).to_bytes(32, "little")


def sign(seed, data):
    """(public key, signature) of data with a 32-byte seed, both as base64 text."""
    import hashlib
    digest = hashlib.sha512(seed).digest()
    secret = int.from_bytes(digest[:32], "little") & ((1 << 254) - 8) | (1 << 254)
    public = multiplied(secret)
    r = int.from_bytes(hashlib.sha512(digest[32:] + data).digest(), "little") % ORDER
    start = multiplied(r)
    h = int.from_bytes(hashlib.sha512(start + public + data).digest(), "little") % ORDER
    signature = start + ((r + h * secret) % ORDER).to_bytes(32, "little")
    return base64.b64encode(public).decode(), base64.b64encode(signature).decode()
