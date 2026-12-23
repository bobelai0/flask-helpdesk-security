# Remediation Report

This goes with the [security assessment](security-assessment.md). The "before" column is from my review of the original code (which isn't in this repo). The tests are in [test_helpdesk.py](../tests/test_helpdesk.py), and "passed" means they pass on the fixed version. The assessment explains what evidence I had for the original version.

| ID | OWASP 2025 | CVSS 3.1 | Before | Fix | Test |
|---|---|---|---|---|---|
| F1 | A01 | 7.1 High | You only needed the ticket ID | `get_ticket` checks for the owner or an admin | `test_cant_access_other_users_tickets` passed. Viewing or editing someone else's ticket gives a 403 |
| F2 | A05 | 5.5 Medium | Search text was part of the SQL | Both values are parameters, and `instr` matches the text literally | `test_search` passed. `'` and `%` work and other people's tickets don't show up |
| F3 | A05 | 4.6 Medium | Browser ran HTML from the description | Turned Jinja's autoescaping back on | `test_xss_is_escaped` passed. The admin sees plain text |
| F4 | A01 | 6.0 Medium | No token on the role form | Flask-WTF checks every POST | `test_csrf_token_required` passed. No token gives a 400 and the role doesn't change |
| F5 | A07 | 4.0 Medium | Logout only cleared one cookie | Logout increases the session version in the database | `test_logout_kills_old_session` passed. The old session gets sent to the login page |

The other three tests cover registering and checking passwords, creating and editing tickets, and the admin changing a status and a role. Every test has its own SQLite database and a random password.

## Requests through Burp

I sent these through Burp Suite Community Edition 2026.3.3 (proxy on localhost port 8080) to the fixed app on port 5000. I wasn't logged in and I had redirects turned off. I left out the headers, tokens and cookies.

| Request | Response |
|---|---|
| GET /login | 200 |
| GET /admin | 302 to /login |
| GET /tickets/1 | 302 to /login |
| POST /logout (empty body) | 400 |

I only used Burp as a proxy here. The tests that need a login use Flask's test client. The browser screenshots are from before this, and I haven't gone back and redone all five attacks by hand in Burp on the fixed version.

## Automated scans

These are from the [first GitHub Actions run](https://github.com/bobelai0/flask-security-assessment/actions/runs/51254537073) with Python 3.13, on the first version of this repo:

- pytest: 8 passed
- Semgrep: ran 151 rules on 2 files, 0 findings
- Gitleaks: no leaks
- Trivy: 0 known vulnerabilities in `requirements.txt`

One of the tests was wrong at first. The search test checked that the search text wasn't anywhere on the page, but the search box shows what you typed, so it failed even though the app was right. Now it looks for the "No tickets found" message and checks that the other user's ticket title isn't there.

## What this doesn't cover

The scanners aren't very good at finding mistakes in the app's own rules, like who is allowed to see what. The search test only tries normal input, so I also read the query to make sure the values are parameters. The session test checks the database and an old session version in the test client. So this shows that these specific things work, but it doesn't mean the app is completely secure.
