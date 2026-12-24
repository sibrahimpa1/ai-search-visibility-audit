"""Who is calling, and what they may do. A caller proves who they are with a bearer token; the
server keeps only the token's SHA-256. A user has one role and each action names the roles allowed."""
import hashlib
import hmac
import secrets


class Forbidden(Exception):
    pass


class Roles:
    def __init__(self, users, permissions):
        self.users, self.permissions = users, permissions  # users: {id: {name, role}}, permissions: {action: [roles]}

    def user(self, user_id):
        if user_id not in self.users:
            raise Forbidden("unknown user")
        return dict(self.users[user_id], id=user_id)

    def can(self, user_id, action):
        return user_id in self.users and self.users[user_id]["role"] in self.permissions.get(action, [])

    def require(self, user_id, action):
        u = self.user(user_id)
        if u["role"] not in self.permissions.get(action, []):
            allowed = ", ".join(self.permissions.get(action, [])) or "nobody"
            raise Forbidden(f"{u['name']} ({u['role']}) can't {action}; allowed: {allowed}")
        return u

    def matrix(self):
        roles = sorted({u["role"] for u in self.users.values()})
        return {"roles": roles, "actions": {a: [r in rs for r in roles] for a, rs in self.permissions.items()}}


def new_token():
    """(token for the person, hash for the server)."""
    t = "sl_" + secrets.token_urlsafe(32)
    return t, hashlib.sha256(t.encode()).hexdigest()


class Tokens:
    """Bearer tokens from "maya:<sha256>,owen:<sha256>"."""

    def __init__(self, spec, users):
        self.hashes = []
        for part in filter(None, (p.strip() for p in (spec or "").split(","))):
            user, _, digest = part.partition(":")
            if user not in users or len(digest) != 64 or set(digest.lower()) - set("0123456789abcdef"):
                raise ValueError("SIGHTLINE_TOKENS needs user:sha256 pairs for known users")
            self.hashes.append((user, digest.lower()))
        if not self.hashes:
            raise ValueError("SIGHTLINE_TOKENS is empty")

    def user(self, header):
        scheme, _, token = (header or "").partition(" ")
        got = hashlib.sha256(token.strip().encode("utf-8", "replace")).hexdigest() if scheme.lower() == "bearer" else ""
        found = None
        for user, digest in self.hashes:  # compare with every hash, so timing says nothing about which one matched
            if hmac.compare_digest(got, digest):
                found = user
        return found
