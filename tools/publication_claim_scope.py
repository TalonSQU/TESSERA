"""Check explicit claim permissions for one exact publication scope."""
import re

def check(scope, claims, permissions):
    def valid_id(value):
        return type(value) is str and re.fullmatch(r"[a-zA-Z0-9_-]{1,128}", value) is not None
    if type(scope) is not tuple or len(scope) != 4 or not all(map(valid_id, scope)):
        raise ValueError("invalid scope")
    if type(claims) is not list or not all(map(valid_id, claims)) or len(set(claims)) != len(claims):
        raise ValueError("invalid claims")
    if type(permissions) is not list:
        raise ValueError("invalid permissions")
    decisions = {}
    for row in permissions:
        if type(row) is not dict or set(row) != {"scope", "claim", "allow"}:
            raise ValueError("invalid permission")
        s, claim, allow = row["scope"], row["claim"], row["allow"]
        if type(s) is not tuple or len(s) != 4 or not all(map(valid_id, s)) or not valid_id(claim) or type(allow) is not bool:
            raise ValueError("invalid permission")
        decisions[s, claim] = allow
    denied = [i for i, claim in enumerate(claims) if decisions.get((scope, claim)) is not True]
    return {"declared_claim_permissions": "FAIL" if denied else "PASS",
            "denied_ordinals": denied, "semantic_review": "NOT_VERIFIED",
            "publication": "NOT_RUN"}
