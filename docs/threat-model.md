# Threat Model

## Who can do what

Anyone who can use the browser on this computer can register a normal account. Admins can see all tickets, change the status, and change other people's roles. Anyone who has the demo password can log in as admin, since the accounts share it.

I'm assuming that the person who owns the laptop is trusted, the database file is private, the data is fake, and the browser is on the same computer as the app.

## How a request works

This is what happens when you open a ticket. Register and login don't need an account.

```mermaid
flowchart TD
  A[Browser] -->|http on localhost| B[Flask route]
  B -->|if it's a POST| C[Flask-WTF checks token]
  B -->|cookie| D[Load user, check session version]
  D --> E[Is it the owner or an admin?]
  E -->|query with parameters| F[(SQLite)]
  F --> G[Jinja template]
  G -->|escaped HTML| A
```

When you log in, the password is checked against the Werkzeug hash in the database. The app then puts your user ID and session version in a signed cookie. The browser can read what's in the cookie, but it can't change it without the secret key, which stays on the server.

## Threats (STRIDE)

| Where | What could go wrong | STRIDE | What stops it |
|---|---|---|---|
| Login and logout | Someone uses another person's session | Spoofing | Hashed passwords, signed cookies that expire, session version checked on the server |
| Other websites sending POSTs | Changing someone's role | Tampering | CSRF token tied to the session on every POST |
| Ticket ID in the URL | Reading private tickets | Information disclosure | Load the ticket, then check for owner or admin before showing or editing it |
| Search box | Changing the SQL query | Tampering | Parameters, and a limit on search length |
| Ticket text shown to an admin | A script runs as the admin | Elevation of privilege | Escaping in the HTML and in attributes |
| Role form | Getting or keeping admin | Elevation of privilege | Role is read from the database on each request, and changing it ends that user's old sessions |

## What's still missing

- There is a max request size, but someone could still send a lot of requests and slow it down.
- There is no permanent log, so you couldn't prove who changed something.

So it should stay on localhost. To share it with other people it would need separate passwords, HTTPS, secure cookies, rate limiting and audit logs.
