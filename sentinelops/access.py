"""Local role tokens. Keep credentials out of URLs, storage and logs."""
import os
import secrets
from fastapi import HTTPException, Request


def roles():
    keys = {role: os.getenv("SENTINELOPS_" + role.upper() + "_TOKEN", "")
            for role in ("viewer", "analyst", "admin")}
    configured = {k: v for k, v in keys.items() if v}
    if configured and ("admin" not in configured or len(set(configured.values())) != len(configured)
                       or any(not (32 <= len(v) <= 256 and v.isascii() and v.isprintable()
                                   and " " not in v) for v in configured.values())):
        raise ValueError("Set unique URL-safe role tokens of 32-256 characters including an admin token")
    if os.getenv("SENTINELOPS_REQUIRE_AUTH", "0") != "0" and not configured:
        raise ValueError("Authentication required but no admin token configured")
    return configured


def authorize(request: Request):
    keys = request.app.state.roles
    if request.scope["route"].path == "/api/health":
        return
    actor = "local"
    if keys:
        supplied = request.headers.get("authorization", "").encode()
        actor = next((k for k, v in keys.items()
                      if secrets.compare_digest(supplied, ("Bearer " + v).encode())), None)
        if not actor:
            raise HTTPException(401, "Role token required")
    request.state.actor = actor
    if actor in ("local", "admin") or request.method == "GET":
        return
    route = request.scope["route"].path
    if route == "/api/knowledge" or (actor == "analyst" and route in
            {"/api/import", "/api/demo", "/api/incidents/{aid}"}):
        return
    raise HTTPException(403, "Your role cannot perform this operation")
