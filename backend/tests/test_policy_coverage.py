from fastapi.routing import APIRoute

from app.main import app

BUILTIN_EXEMPT_PATHS = {
    "/openapi.json",
    "/docs",
    "/docs/oauth2-redirect",
    "/redoc",
}


def test_every_route_has_explicit_auth_policy() -> None:
    """Fail if any FastAPI route lacks an explicit public or permission policy."""
    missing: list[str] = []
    for route in app.routes:
        if not isinstance(route, APIRoute):
            continue
        if route.path in BUILTIN_EXEMPT_PATHS:
            continue

        policies = [
            getattr(dep.call, "__auth_policy__", None)
            for dep in route.dependant.dependencies
            if getattr(dep.call, "__auth_policy__", None) is not None
        ]
        if not policies:
            methods = ",".join(sorted(route.methods or []))
            missing.append(f"{methods} {route.path}")

    assert missing == [], f"Routes missing explicit auth policy: {missing}"
