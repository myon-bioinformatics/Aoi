"""Aoi's bounded, domain-separated prompt/capability spell envelope via QueRyu's CCCC."""
import hashlib
import io

LEVELS = (0, 5, 20, 50, 100)
ALPHABET = 'ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789-_'


def codec():
    """Resolve the existing verified CCCC copy only when a spell is used."""
    from queryu import load_vendored
    return load_vendored("queryu_cacherecycle", "vendor/cacherecycle.py")


def issue(raw):
    """Encode canonical caller-owned bytes; do not put observations or code in a spell."""
    with codec().temporary_compressed() as buf:
        buf.write(raw)
        return buf.spell(ALPHABET)


def verify(token, expected, *, max_chars=4096):
    """Accept only the expected scope and exact manifest, including bounded inflation."""
    if not isinstance(token, str) or not 0 < len(token) <= max_chars:
        raise ValueError("missing or oversized spell")
    provider = codec()
    out = io.BytesIO()
    provider.inflate_verified(io.BytesIO(provider.unspell(token, ALPHABET)), out,
                              size=len(expected), sha256=hashlib.sha256(expected).hexdigest())
    return out.getvalue()
