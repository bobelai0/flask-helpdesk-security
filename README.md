# Flask Help Desk Security Project

This is a small help desk web app made with Flask. The original version had some security problems. I reviewed it, wrote up what was wrong, and fixed it. The code in this repo is the fixed version.

The main idea is that Alice should be able to edit her own ticket but not see Bob's, and that has to be true for every route and not just the dashboard. I also looked at what happens when an admin opens a ticket with HTML in it, and what happens after someone logs out.

## What the app does

- register, log in, log out
- create and edit tickets, search your tickets by title
- admins can see every ticket, change the status, and change other users' roles

Flask handles the requests, SQLite stores the users and tickets, and the pages are Jinja templates with one small CSS file.

## What I fixed

| Problem | Fix |
|---|---|
| Any user could open any ticket | Check that you own the ticket or are an admin, for viewing and editing |
| SQL injection in search | Use `?` parameters for the owner and the search text |
| Stored XSS in ticket descriptions | Show the description as text and not HTML |
| No CSRF protection | Check a token on every POST |
| Old sessions still worked after logout | Sessions expire, and old ones are rejected after you log out |

To find these I read the original source code. For XSS and CSRF I also had notes and screenshots from testing in the browser earlier. I checked the fixed version with pytest, and sent four requests through Burp Community.

More details:

- [Security assessment](docs/security-assessment.md) (the 5 findings and screenshots)
- [Remediation report](docs/remediation-report.md) (before and after)
- [Threat model](docs/threat-model.md)

## How to run it

You need Python 3.13. These commands are for PowerShell on Windows:

```powershell
if (Get-Command py -ErrorAction SilentlyContinue) {
    py -3.13 -m venv .venv
} else {
    & "$env:LOCALAPPDATA\Programs\Python\Python313\python.exe" -m venv .venv
}
.venv\Scripts\python.exe -m pip install -r requirements.txt
.venv\Scripts\python.exe -c "import secrets,pathlib; pathlib.Path('.env').open('x').write('SECRET_KEY='+secrets.token_hex(32))"
.venv\Scripts\python.exe -m flask init-db
.venv\Scripts\python.exe app.py
```

(The `if` is there because `py` isn't always on the PATH if Python was installed for one user only.)

Then go to http://127.0.0.1:5000.

`init-db` prints a random password that works for `alice`, `bob` and `admin`, so save it somewhere private. After the first time you only need the last command. If the database already exists, `init-db` stops and won't overwrite it.

To try it out, log in as alice and change the priority on one of her tickets. Then log out, log in as admin, find the same ticket on the admin page and change its status. The normal dashboard only shows your own tickets.

## Tests

```powershell
.venv\Scripts\python.exe -m pytest -q
```

Each test makes its own temporary database.

There is also a [GitHub Actions workflow](.github/workflows/security.yml) that runs on pushes and pull requests. It runs:

- pytest
- [Semgrep](https://semgrep.dev/docs/cli-reference) with the Python and Flask rules
- [Gitleaks](https://github.com/gitleaks/gitleaks) on the whole git history
- [Trivy](https://trivy.dev/latest/docs/target/filesystem/) on the dependencies

If a scan finds something, that step fails. The runs from the first version of this repo are [here](https://github.com/bobelai0/flask-security-assessment/actions).

## Limitations

This is only meant to run on your own computer. The demo accounts are fake and share a password, it uses plain HTTP, and it runs on Flask's development server. A real one would need separate passwords, HTTPS, secure cookies, and someone actually maintaining it. The vulnerable version isn't included here.
