import pyotp
import pytest

from app.seed import DEMO_PASSWORD
from tests.conftest import FROZEN_NOW, totp_now
from tests.helpers import PW


def test_register_login_logout(client, db):
    r = client.post_form(
        "/register", {"email": "new@example.test", "password": "a-long-passphrase", "display": "N"}
    )
    assert r.status_code == 303
    r = client.post_form("/login", {"email": "new@example.test", "password": "a-long-passphrase"})
    assert r.status_code == 303 and "fm_auth" in client.cookies
    assert client.get("/account").status_code == 200
    client.post_form("/logout")
    assert client.get("/account", follow_redirects=False).status_code == 303


def test_register_validation(client):
    r = client.post_form("/register", {"email": "bad", "password": "short"})
    assert r.status_code == 422
    r = client.post_form("/register", {"email": "x@example.test", "password": "aaaaaaaaaaaa"})
    assert r.status_code == 422  # low-entropy password
    r = client.post_form(
        "/register", {"email": "consumer@fairmarket.example.test", "password": "a-long-passphrase"}
    )
    assert r.status_code == 422 and "Could not create" in r.text


def test_wrong_password_and_lockout(client, db):
    for _ in range(5):
        r = client.post_form(
            "/login", {"email": "consumer@fairmarket.example.test", "password": "wrong-password-1"}
        )
        assert r.status_code == 401
    r = client.post_form("/login", {"email": "consumer@fairmarket.example.test", "password": PW})
    assert r.status_code == 423  # locked even with the right password


def test_login_rate_limit(client):
    codes = [
        client.post_form("/login", {"email": "nobody@example.test", "password": "x" * 12}).status_code
        for _ in range(12)
    ]
    assert 429 in codes


def test_no_user_enumeration(client):
    a = client.post_form("/login", {"email": "nobody@example.test", "password": "x" * 12})
    b = client.post_form("/login", {"email": "consumer@fairmarket.example.test", "password": "x" * 12})
    assert a.status_code == b.status_code == 401 and "not correct" in a.text and "not correct" in b.text


def test_editor_requires_mfa(client):
    r = client.post_form("/login", {"email": "editor@fairmarket.example.test", "password": DEMO_PASSWORD})
    assert r.headers["location"] == "/mfa"
    assert (
        client.get("/staff/queue", follow_redirects=False).headers["location"] == "/mfa"
    )  # password alone is not enough
    r = client.post_form("/mfa", {"code": "000000"})
    assert r.status_code == 401
    r = client.post_form("/mfa", {"code": totp_now()})
    assert r.status_code == 303
    assert client.get("/staff/queue").status_code == 200


def test_totp_replay_rejected(make_client):
    c1, c2 = make_client(), make_client()
    code = totp_now()
    c1.post_form("/login", {"email": "editor@fairmarket.example.test", "password": DEMO_PASSWORD})
    assert c1.post_form("/mfa", {"code": code}).status_code == 303
    c2.post_form("/login", {"email": "editor@fairmarket.example.test", "password": DEMO_PASSWORD})
    assert c2.post_form("/mfa", {"code": code}).status_code == 401  # same time step already used


def test_unenrolled_editor_is_forced_to_enrol(client, db):
    from sqlalchemy import select

    from app.models import User

    u = db.scalar(select(User).where(User.email == "editor@fairmarket.example.test"))
    u.totp_enabled, u.totp_secret = False, None
    db.commit()
    r = client.post_form("/login", {"email": u.email, "password": DEMO_PASSWORD})
    assert r.headers["location"] == "/mfa/setup"
    page = client.get("/mfa/setup")
    assert "Key:" in page.text and "<svg" in page.text
    db.refresh(u)
    code = pyotp.TOTP(u.totp_secret).at(FROZEN_NOW)
    assert client.post_form("/mfa/setup", {"code": code}).status_code == 303
    assert client.get("/staff/queue").status_code == 200


# role -> path -> expected status for a signed-in user. 303 = redirect to login/MFA, 403 = no access.
MATRIX = {
    "/staff/queue": {
        "visitor": 303,
        "consumer": 403,
        "contributor": 403,
        "editor": 200,
        "researcher": 403,
        "developer": 403,
        "admin": 200,
    },
    "/staff/sources": {
        "visitor": 303,
        "consumer": 403,
        "contributor": 403,
        "editor": 200,
        "researcher": 403,
        "developer": 403,
        "admin": 200,
    },
    "/staff/import": {
        "visitor": 303,
        "consumer": 403,
        "contributor": 403,
        "editor": 200,
        "researcher": 403,
        "developer": 403,
        "admin": 200,
    },
    "/staff/providers/new": {
        "visitor": 303,
        "consumer": 403,
        "contributor": 403,
        "editor": 200,
        "researcher": 403,
        "developer": 403,
        "admin": 200,
    },
    "/research": {
        "visitor": 303,
        "consumer": 403,
        "contributor": 403,
        "editor": 403,
        "researcher": 200,
        "developer": 403,
        "admin": 200,
    },
    "/research/export/comparison.csv": {
        "visitor": 303,
        "consumer": 403,
        "contributor": 403,
        "editor": 403,
        "researcher": 200,
        "developer": 403,
        "admin": 200,
    },
    "/admin": {
        "visitor": 303,
        "consumer": 403,
        "contributor": 403,
        "editor": 403,
        "researcher": 403,
        "developer": 403,
        "admin": 200,
    },
    "/developer": {
        "visitor": 303,
        "consumer": 200,
        "contributor": 200,
        "editor": 200,
        "researcher": 200,
        "developer": 200,
        "admin": 200,
    },
    "/report": {
        "visitor": 303,
        "consumer": 200,
        "contributor": 200,
        "editor": 200,
        "researcher": 200,
        "developer": 200,
        "admin": 200,
    },
    "/staff": {
        "visitor": 303,
        "consumer": 403,
        "contributor": 403,
        "editor": 200,
        "researcher": 200,
        "developer": 200,
        "admin": 200,
    },
}


@pytest.mark.parametrize("path", list(MATRIX))
@pytest.mark.parametrize(
    "role", ["visitor", "consumer", "contributor", "editor", "researcher", "developer", "admin"]
)
def test_authz_matrix(app, path, role):
    from tests.conftest import Client

    with Client(app, base_url="https://testserver") as c:
        if role != "visitor":
            c.login(role)
        r = c.get(path, follow_redirects=False)
        assert r.status_code == MATRIX[path][role], (path, role, r.status_code)


def test_mutating_admin_endpoints_forbidden_to_non_admin(client):
    client.login("editor")
    assert client.post_form("/admin/users/1/role", {"role": "admin"}).status_code == 403
    assert client.post_form("/admin/settings", {"stale_days": 10}).status_code == 403


def test_open_redirect_blocked(client):
    r = client.post_form(
        "/login", {"email": "consumer@fairmarket.example.test", "password": PW, "next": "//evil.example"}
    )
    assert r.headers["location"] == "/"


def test_deactivated_user_session_dies(client, db):
    from sqlalchemy import select

    from app.models import User

    client.login("consumer")
    assert client.get("/account").status_code == 200
    u = db.scalar(select(User).where(User.email == "consumer@fairmarket.example.test"))
    u.is_active = False
    db.commit()
    assert client.get("/account", follow_redirects=False).status_code == 303


def test_role_change_to_editor_requires_mfa_even_with_old_session(client, db):
    from sqlalchemy import select

    from app.models import User

    client.login("consumer")
    u = db.scalar(select(User).where(User.email == "consumer@fairmarket.example.test"))
    u.role = "editor"
    db.commit()
    assert client.get("/staff/queue", follow_redirects=False).headers["location"] == "/mfa"


def test_admin_cannot_change_own_role(client, db):
    from sqlalchemy import select

    from app.models import User

    client.login("admin")
    me = db.scalar(select(User).where(User.email == "admin@fairmarket.example.test"))
    assert client.post_form(f"/admin/users/{me.id}/role", {"role": "consumer"}).status_code == 400


def test_admin_role_change_and_audit(client, db):
    from sqlalchemy import select

    from app.models import User
    from app.security import audit_chain_ok

    client.login("admin")
    u = db.scalar(select(User).where(User.email == "consumer@fairmarket.example.test"))
    assert client.post_form(f"/admin/users/{u.id}/role", {"role": "researcher"}).status_code == 303
    db.refresh(u)
    assert u.role == "researcher"
    assert "user.role" in client.get("/admin").text
    assert audit_chain_ok(db)


def test_admin_settings_change_stale_threshold(client, db):
    client.login("admin")
    assert client.post_form("/admin/settings", {"stale_days": 100}).status_code == 303
    assert client.post_form("/admin/settings", {"stale_days": 3}).status_code == 400
    # pwani was checked 89 days before the as-of date: stale at 60, fresh at 100
    page = client.get("/compare/data/results?gb=12").text
    assert "not re-checked within 100 days" not in page


def test_security_headers_and_cookies(client):
    r = client.get("/")
    assert "default-src 'self'" in r.headers["content-security-policy"]
    assert r.headers["x-frame-options"] == "DENY" and r.headers["x-content-type-options"] == "nosniff"
    assert "httponly" in r.headers["set-cookie"].lower()
    client.login("consumer")
    assert client.get("/account").headers["cache-control"] == "no-store"


def test_audit_chain_detects_tampering(client, db):
    from sqlalchemy import text

    from app.security import audit_chain_ok

    client.login("consumer")
    assert audit_chain_ok(db)
    with pytest.raises(Exception, match="append-only"):
        db.execute(text("update audit_log set action='x' where id=1"))
