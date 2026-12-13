"""Short-lived capability granted only after backend grades an attempt."""
from hmac import compare_digest, digest
from secrets import token_bytes
from time import time
import re

# ponytail: one local API process; use a shared secret if adding multiple workers.
_KEY = token_bytes(32)
_TTL = 8 * 60 * 60


def _signature(problem_id: str, expiry: str) -> str:
    return digest(_KEY, f"{problem_id}:{expiry}".encode(), "sha256").hex()


def issue_solution_ticket(problem_id: str) -> str:
    expiry = str(int(time()) + _TTL)
    return f"{expiry}.{_signature(problem_id, expiry)}"


def valid_solution_ticket(problem_id: str, ticket: str) -> bool:
    match = re.fullmatch(r"([0-9]{1,12})\.([0-9a-f]{64})", ticket)
    if not match:
        return False
    expiry, signature = match.groups()
    return int(expiry) > time() and compare_digest(signature, _signature(problem_id, expiry))
