import secrets

from app import app
from database import get_db

# demo data: tickets 1 and 2 are alice's, 3 and 4 are bob's
# user ids: alice = 1, bob = 2, admin = 3


def get_user(username):
    with app.app_context():
        return get_db().execute("SELECT * FROM users WHERE username = ?", (username,)).fetchone()


def test_register_and_login(client, post):
    password = secrets.token_urlsafe(18)
    # try to sneak in an admin role
    r = post("/register", {"username": "sam", "password": password, "role": "admin"})
    assert r.location == "/login"

    user = get_user("sam")
    assert user["role"] == "user"
    assert password not in user["password_hash"]

    # wrong password
    r = post("/login", {"username": "sam", "password": "incorrect"})
    assert b"Invalid" in r.data
    assert client.get("/dashboard").location == "/login"

    # right password
    r = post("/login", {"username": "sam", "password": password})
    assert r.location == "/dashboard"


def test_create_and_edit_ticket(client, login, post):
    login("alice")
    r = post("/tickets/new", {"title": "Keyboard", "description": "Sticky"})
    ticket_url = r.location
    assert b"Sticky" in client.get(ticket_url).data

    # alice isn't an admin so the status should stay Open
    r = post(ticket_url + "/edit", {"title": "Keyboard", "description": "Fixed", "status": "Closed"})
    assert r.location == ticket_url
    page = client.get(ticket_url).data
    assert b"Fixed" in page
    assert b"Open" in page

    assert b"Keyboard" in client.get("/dashboard").data


def test_cant_access_other_users_tickets(client, login, post):
    login("alice")
    # ticket 3 is bob's
    assert client.get("/tickets/3").status_code == 403
    assert client.get("/tickets/3/edit").status_code == 403
    r = post("/tickets/3/edit", {"title": "Update", "description": "Test"}, token_page="/dashboard")
    assert r.status_code == 403

    # admin pages
    assert client.get("/admin").status_code == 403
    r = post("/admin/users/2/role", {"role": "admin"}, token_page="/dashboard")
    assert r.status_code == 403

    # ticket that doesn't exist
    assert client.get("/tickets/888").status_code == 404


def test_admin(client, login, post):
    login("admin")
    assert b"Payroll" in client.get("/admin").data

    r = post("/tickets/3/edit", {"title": "Address", "description": "Updated", "status": "Closed"})
    assert r.status_code == 302
    assert b"Closed" in client.get("/tickets/3").data

    r = post("/admin/users/2/role", {"role": "admin"}, token_page="/admin")
    assert r.status_code == 302
    assert get_user("bob")["role"] == "admin"


def test_search(client, login, post):
    login("alice")
    post("/tickets/new", {"title": "Sam's 50% issue", "description": "Display"})

    # quotes and percent signs should be treated as normal text
    for q in ["Sam's", "50%", "50% ISSUE"]:
        r = client.get("/search", query_string={"q": q})
        assert r.status_code == 200
        assert b"50% issue" in r.data
        assert b"Laptop" not in r.data

    # Payroll is bob's ticket so alice shouldn't find it.
    # can't just check for "Payroll" because the search box shows what you typed
    page = client.get("/search?q=Payroll").data
    assert b"No tickets found" in page
    assert b"Payroll portal" not in page


def test_xss_is_escaped(client, login, post):
    login("alice")
    r = post("/tickets/new", {"title": "Markup", "description": "<b>example</b>"})
    ticket_url = r.location

    login("admin")
    page = client.get(ticket_url).data
    assert b"&lt;b&gt;example&lt;/b&gt;" in page
    assert b"<b>example</b>" not in page


def test_csrf_token_required(client, login):
    login("admin")
    urls = ["/register", "/login", "/logout", "/tickets/new", "/tickets/1/edit", "/admin/users/2/role"]
    for url in urls:
        r = client.post(url, data={"role": "admin"})
        assert r.status_code == 400

    # wrong token
    assert client.post("/logout", data={"csrf_token": "invalid"}).status_code == 400

    assert get_user("bob")["role"] == "user"


def test_logout_kills_old_session(client, login, post):
    login("alice")
    cookie = client.get_cookie("session")
    assert cookie.http_only
    assert cookie.same_site == "Lax"
    assert cookie.expires

    r = post("/logout", {}, token_page="/dashboard")
    assert r.location == "/login"
    assert client.get("/dashboard").location == "/login"
    assert get_user("alice")["session_version"] == 1

    # put the old session back like someone had copied the cookie
    with client.session_transaction() as s:
        s["user_id"] = 1
        s["version"] = 0
    assert client.get("/dashboard").location == "/login"
