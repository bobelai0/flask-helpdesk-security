# Security Assessment

This is what I found in the original version of the help desk app. It's a local app with made up data. The original code, my browser notes and the screenshots were in a separate folder on my computer, and I'm keeping the vulnerable version private.

I have browser evidence for two of the findings (F3 and F4). The other three (F1, F2 and F5) come from reading the code. The fixes and test results are in the [remediation report](remediation-report.md).

**About the scores:** I used [CVSS v3.1](https://www.first.org/cvss/v3.1/specification-document) and the [OWASP Top 10 2025](https://owasp.org/Top10/2025/). They are my estimates for an app that only listens on localhost, so I used AV:L (the attacker needs access to the local machine). The scores are for the app or the browser it runs in, and I assumed no effect on availability. The actual data is all fake.

## F1: Users can open other people's tickets

- OWASP: A01 Broken Access Control
- CWE-639
- CVSS: 7.1 High (`CVSS:3.1/AV:L/AC:L/PR:L/UI:N/S:U/C:H/I:H/A:N`)

`get_ticket` looked up a ticket by its ID and only checked that it existed. The view page and the edit page both used it, so any logged in user could read or change someone else's ticket. The dashboard only listed your own tickets, but the individual pages didn't have the same rule.

I found this by following the code for both routes. The score is high because it gives read and write access to all the tickets.

**Fix:** check that the user owns the ticket or is currently an admin before showing or changing it.

## F2: SQL injection in the search

- OWASP: A05 Injection
- CWE-89
- CVSS: 5.5 Medium (`CVSS:3.1/AV:L/AC:L/PR:L/UI:N/S:U/C:H/I:N/A:N`)

The search text was put straight into the SQL string, so what you typed could change the query. It was only supposed to look for that text in the titles of your own tickets.

I scored it on the idea that someone could read other rows in the database this way. I didn't see a way to change data with it.

**Fix:** pass the owner ID and the search text as separate parameters.

## F3: Stored XSS in the ticket description

- OWASP: A05 Injection
- CWE-79
- CVSS: 4.6 Medium (`CVSS:3.1/AV:L/AC:L/PR:L/UI:R/S:C/C:L/I:L/A:N`)

The template marked the description as safe HTML, so a script in a ticket would run for whoever opened it. In my browser test an admin opened Bob's ticket, and the script in it reported an HTTP 200 response. I wrote down the roles separately: Bob was a normal user before the admin opened the ticket and an admin after. The screenshot only shows the message on the page and not the role change.

The victim has to open the ticket for this to work. The score only counts what the script can read or change directly in the browser. The role change on top of that went through the admin feature.

**Fix:** show the description as escaped text.

![Ticket page after the script ran](screenshots/xss-admin-view.png)

## F4: No CSRF token on the role change form

- OWASP: A01 Broken Access Control
- CWE-352
- CVSS: 6.0 Medium (`CVSS:3.1/AV:L/AC:H/PR:L/UI:R/S:U/C:H/I:H/A:N`)

The route checked that you were an admin, but it didn't check that the request really came from the app's own page. These are the three cases from my browser notes:

| Request from | Session | What happened |
|---|---|---|
| Another site | Fresh | Normal account became admin |
| Same site | Older | Normal account became admin |
| Another site | Older | Ended up on the login page, role didn't change |

All three started with a redirect, so the response looked the same. I had to check the role afterwards to see which ones worked.

For this attack you need a normal account, an admin who does something, and a browser that sends the cookie, which is why I set the complexity to high. If it works you get admin access and can read and change every ticket.

**Fix:** require a valid token, and keep the admin check.

![Admin page after the role was changed](screenshots/csrf-1.png)

## F5: Logging out didn't really end the session

- OWASP: A07 Authentication Failures
- CWE-613
- CVSS: 4.0 Medium (`CVSS:3.1/AV:L/AC:H/PR:N/UI:N/S:U/C:L/I:L/A:N`)

Logging out only cleared the session in that browser. The app trusted any correctly signed user ID and the server had no record that you logged out. From reading the code, a copy of a cookie that hadn't expired would still have worked.

The attacker would already need a copy of a valid session, so it depends on something else going wrong first. I scored it for one normal user's tickets.

**Fix:** store a version number in the database, check it on every request and increase it on logout. Sessions also have a time limit now.
