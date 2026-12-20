# Security Assessment: Medical Journal Web App

| | |
|---|---|
| **Date** | 2026-12-11 |
| **Target** | Medical Journal (Flask 2.3.3, Jinja2 3.1.2, Werkzeug 2.3.7, PyJWT 2.8.0, python-dotenv 1.0.0, Python 3.12, SQLite 3.45.1) on `127.0.0.1:8002` |
| **Framework** | CISA *Secure by Design* (SbD) principles and pledge goals. Each finding is also mapped to OWASP ASVS 4.0.3 (Level 2), CWE and CVSS 3.1 |
| **Type** | Grey-box: source code available plus live dynamic testing |
| **Data** | Synthetic test database only (same schema as `cpr_synthetic.db`, 6 made-up people). The test CPR database's SHA-256 was identical before and after testing, so nothing wrote to it |

---

## 1. Executive summary

The app holds up against the common technical attack classes. SQL injection, XSS, template injection, CSRF, path traversal, forged cookies and privilege escalation between roles were all tried and **all failed**. Those protections come from secure defaults built into the code, which is what SbD asks for.

The serious problems are in **identity and consent logic, not code bugs**:

1. **A stranger can become guardian of any child and read the child's medical journal** (F-01, High). The only proof asked for is the CPR plus the birth date, but a Danish CPR *contains* the birth date. The two "factors" are really one.
2. **Anyone who knows a person's CPR can register as that person** (F-02, High). A CPR is an identifier, not a secret. This comes from the brief's registration design.
3. **One unauthenticated request can tie up a CPU core for many seconds** (F-04, High). This is the pinned Werkzeug 2.3.7 multipart bug, which is reachable here because no body-size limit is set.

The remaining findings are Medium or Low: sessions survive logout, attackers can lock accounts on purpose, there is no audit log of who read health data, and a guardian request leaks names.

| Severity | Count | IDs |
|---|---|---|
| High | 3 | F-01, F-02, F-04 |
| Medium | 4 | F-03, F-05, F-06, F-07 |
| Low | 4 | F-08, F-09, F-10, F-11 |
| Info | 2 | F-12, F-13 |

**Constraint respected.** The brief says the stack must never be upgraded. Every fix below therefore uses only the existing libraries and code changes. No upgrades and no new packages.

---

## 2. Method

| Activity | Tool | Output |
|---|---|---|
| Dependency audit | `pip-audit` (PyPI advisory DB) | 30+ advisories; reachability analysed in §5 |
| Static analysis | `bandit` | 5 hits, all false positives (F-13) |
| Dynamic testing | Python `requests` scripts against the running server (10 test groups, ~60 checks) | Evidence quoted under each finding |
| Manual review | All routes, services, models, templates | Logic findings F-01, F-02, F-03, F-07, F-08, F-09 |

The tools ran in a separate scratchpad environment. None of them were added to the project.

---

## 3. Findings

### F-01: Guardian takeover of minors (High)
| | |
|---|---|
| CVSS 3.1 | 6.5 `AV:N/AC:L/PR:L/UI:N/S:U/C:H/I:N/A:N`. Rated **High** in context: special-category health data of children (GDPR Art. 9) |
| CWE | CWE-284 Improper Access Control, CWE-1390 Weak Authentication |
| ASVS | V4.1.3, V4.2.1 |
| SbD | Principle 1: own the customer's security outcome. The "two facts" control gives a false sense of security |

**What:** `/guardian` → *Add* links any logged-in user to a child under 18 at once. The user only has to supply the child's CPR and birth date. In a Danish CPR, `DDMMYY` *is* the birth date, so knowing the CPR is enough. The child, the other parent and any authority are never asked.

**Evidence (T6):**
```
birth date derived from CPR 2015-05-05 -> link: True
attacker reads minor's journal: True
```

**Fix (no new libraries):**
- Links to minors should start as `pending` and be approved by an independent party, for example a doctor or admin in a new review list. Alternatively, require a one-time code issued out of band: generate it with `secrets.token_urlsafe` and store only its hash with `hashlib.sha256`.
- Drop the birth-date field. It adds no security.
- Let an existing active guardian see and veto new guardian requests.

### F-02: Registration with knowledge of a CPR only (High)
| | |
|---|---|
| CVSS 3.1 | 7.5 `AV:N/AC:L/PR:N/UI:N/S:U/C:H/I:N/A:N` |
| CWE | CWE-287 Improper Authentication |
| ASVS | V2.5 (credential recovery and enrolment), V2.1 |
| SbD | Principle 1 (secure by default enrolment); pledge goal "MFA" not met |

**What:** `/register` accepts any CPR that has no account yet. A CPR is printed on health cards and shared with employers and banks. Anyone who knows a person's CPR can claim that identity before they do. They can then read the person's journal, see their prescriptions, and send notices to doctors in their name. The real person is then locked out, because the system allows one account per CPR.

**Evidence:** Every test account in this assessment was created this way (T1–T7 setup). Registration only checks that the CPR exists and has no account yet.

**Root cause:** The brief's Register page (CPR, password, confirm) has no proof-of-identity step. The pages and routes the brief requires were kept; this finding records the risk that design carries.

**Fix (no new libraries):** Require an **activation code** at registration. A doctor or admin issues it to the patient in person or by post. It is random, single-use, expires after 7 days, and only its SHA-256 hash is stored. This adds one field to the Register page. In production, use national eID (MitID).

### F-03: CPR and name oracle, with no rate limit on guardian requests (Medium)
| | |
|---|---|
| CVSS 3.1 | 5.3 `AV:N/AC:L/PR:L/UI:N/S:U/C:L/I:N/A:N` |
| CWE | CWE-200 Information Exposure, CWE-799 Improper Control of Interaction Frequency |
| ASVS | V8.3.4, V11.1.4 |
| SbD | Principle 1 |

**What:** A guardian request's response differs depending on whether the CPR exists. A pending request to an adult also shows the requester the adult's **full name and CPR** before the adult has agreed to anything. There is no throttling.

**Evidence (T6):**
```
pending request to adult discloses their name before consent: True
200 guardian-add guesses, no throttling: 200 ok in 1.4s
```
Each birth date has 10,000 possible CPR suffixes. At about 140 requests per second, all of them can be tried in about 70 seconds.

**Fix:**
- Show no name until the link is active.
- Give the same answer whether or not the CPR exists ("If this person exists, a request was sent").
- Limit guardian requests per user per day with a counter table in `users.db`.

### F-04: Unauthenticated CPU denial of service through multipart parsing (High)
| | |
|---|---|
| CVSS 3.1 | 7.5 `AV:N/AC:L/PR:N/UI:N/S:U/C:N/I:N/A:H` |
| CVE | CVE-2023-46136 and CVE-2024-49767 (Werkzeug 2.3.7, pinned by the brief) |
| CWE | CWE-400, CWE-770 |
| ASVS | V12.1.1, V13.1.3 |
| SbD | Pledge goal "security patches". The fix exists upstream, but the brief forbids upgrading |

**What:** Every POST reads `request.form` in `before_request` to check the CSRF token. That happens before login, so anyone can send a multipart body. No `MAX_CONTENT_LENGTH` is set, so body size is unlimited.

**Evidence (T10):**
```
1 MB -> 0.01 s    5 MB -> 0.14 s    20 MB -> 3.19 s    40 MB -> 15.5 s
```
The cost grows roughly with the square of the body size. Each request ties up one CPU core, so a few parallel requests take the service down. The server is threaded, so one request alone does not block others (a concurrent `/robots.txt` took 0.04 s).

**Fix (no upgrade):**
- Set `MAX_CONTENT_LENGTH = 64 * 1024`. No form in this app needs more. Werkzeug then returns 413 before parsing.
- In `before_request`, reject any POST whose `Content-Type` is not `application/x-www-form-urlencoded`. Do this before `request.form` is touched. The app has no file uploads.
- Also set `MAX_FORM_MEMORY_SIZE` and `MAX_FORM_PARTS`. Werkzeug 2.3 supports both as request attributes.

### F-05: Session still works after logout (Medium)
| | |
|---|---|
| CVSS 3.1 | 4.8 `AV:N/AC:H/PR:N/UI:N/S:U/C:L/I:L/A:N` |
| CWE | CWE-613 Insufficient Session Expiration |
| ASVS | V3.3.1 |
| SbD | Principle 1 |

**What:** Flask stores the session in a signed cookie on the client. Logout clears the browser's copy, but a stolen or copied cookie stays valid until the JWT expires, up to 30 minutes. This matters most on shared computers, which are common in health care.

**Evidence (T4):**
```
replay of cookie AFTER logout -> status 200
```

**Fix:** Add a `session_version` integer column to `users`. Put it in the JWT, check it on every request, and increase it on logout and on role change. Alternatively, store a random session id (a `jti`) in a `sessions` table and delete it on logout. Both use only the standard library and existing code.

### F-06: Attackers can lock accounts on purpose, and nothing limits password spraying (Medium)
| | |
|---|---|
| CVSS 3.1 | 5.3 `AV:N/AC:L/PR:N/UI:N/S:U/C:N/I:N/A:L` |
| CWE | CWE-645 Overly Restrictive Account Lockout, CWE-307 |
| ASVS | V2.2.1 |
| SbD | Principle 1 |

**What:**
- Five wrong passwords lock an account for 15 minutes, no matter who sends them. Anyone who knows a doctor's or admin's CPR can keep that person locked out indefinitely.
- Lockout counts failures per account, not per attacker. An attacker can try a few passwords against each of many accounts (password spraying) without being stopped.

**Evidence (T3):**
```
victim locked out with correct pw: True
no per-IP limit: 5 accounts x 4 guesses each accepted without throttle: True
```

**Fix:**
- Replace the hard lock with an increasing delay per account and per source IP, tracked in a `login_attempts` table in `users.db`.
- Allow a small number of attempts per IP per minute across all accounts.
- Show the account owner their recent failed attempts on the dashboard.

### F-07: No audit log of access to health data (Medium)
| | |
|---|---|
| CWE | CWE-778 Insufficient Logging |
| ASVS | V7.1.3, V7.2.1 |
| SbD | Pledge goal "evidence of intrusions"; Principle 2 (transparency) |
| Regulatory | GDPR Art. 30 and 32; Danish Health Act §42a (the patient's right to see who accessed their records) |

**What:** Writes to journal entries record who made them (`created_by` and `updated_by`). Reads are not logged anywhere: doctor CPR searches, guardian views of a child's journal, and pharmacist and admin list views. Role changes are not logged either. Abuse would leave no trace.

**Fix:**
- Add an append-only `access_log` table in `users.db` with: actor, action, subject person_id, and timestamp.
- Write to it from the services: journal search and open, guardian child view, admin role change, add doctor, and list views.
- Show patients "who viewed my journal" on My Journal.

### F-08: Over-broad data exposure in the admin and pharmacist pages (Low)
| | |
|---|---|
| CWE | CWE-359 Exposure of Private Personal Information |
| ASVS | V8.3.1 |
| SbD | Principle 1 (data minimisation) |

**What:** The brief asks for "all records" on these pages, so they list every person's CPR, name and home address, 50 per page. A pharmacist does not need home addresses.

**Fix:**
- Show the pharmacist only the name, CPR and prescriptions, and replace the full list with a lookup by CPR.
- Mask CPRs in lists (`DDMMYY-XXXX` shown as `DDMMYY-****`) until a single record is opened.

### F-09: Secrets stored in plain text in `users.db`, which other users can read (Low)
| | |
|---|---|
| CWE | CWE-312, CWE-276 Incorrect Default Permissions |
| ASVS | V6.4.1, V14.1.3 |

**What:** If `SECRET_KEY` and `JWT_SECRET` are not set in `.env`, the app generates them and stores them in `stored_secrets` in `users.db`. That file is created with mode `644`, so any local user can read it. Anyone who reads it can forge a session for any account.

**Fix:**
- Create `users.db` with mode `600`: call `os.umask(0o077)` before creating it, or `os.chmod` afterwards.
- Refuse to start in production if the secrets are not supplied through `.env` (also mode `600`).

### F-10: Weak password policy and no MFA (Low)
| | |
|---|---|
| CWE | CWE-521 |
| ASVS | V2.1.1, V2.1.7, V2.8 |
| SbD | Pledge goal "increase MFA use" |

**What:** The minimum is 8 characters, there is no check against common passwords, and there is no second factor. This matters especially for doctor and admin accounts.

**Fix:**
- Require at least 12 characters, and check against a small built-in list of common passwords (a text file; no library).
- Add TOTP for doctor and admin roles. RFC 6238 can be written with `hmac` and `hashlib` from the standard library.

### F-11: Transport and deployment hardening (Low)
| | |
|---|---|
| CWE | CWE-319, CWE-200 |
| ASVS | V9.1.1, V3.4.1, V14.3.3 |

**What:** This is acceptable for the brief's `127.0.0.1`-only setup, but would not be acceptable if the app were exposed to a network:
- The session cookie is sent without the `Secure` flag.
- There is no HSTS header.
- The app runs on the Werkzeug development server.
- The `Server: Werkzeug/2.3.7 Python/3.12.3` header reveals versions that have known vulnerabilities.

**Fix:**
- Put TLS in front of the app.
- Set `SESSION_COOKIE_SECURE=True` and send HSTS when served over HTTPS.
- Run it with a production WSGI server.
- Hide the `Server` header in the reverse proxy.

### F-12: Vulnerable pinned dependencies (Info, deliberate per the brief)
See §5. Only the Werkzeug multipart bugs can be reached in this app (F-04). The rest need features this app does not use.

### F-13: Static-analysis false positives (Info)
Bandit reports four `B608` "SQL injection" hits in `models.py`. The f-strings there insert only the constant column list or generated `?` placeholders; every value is bound as a parameter. Live SQL injection payloads confirmed this (T1, §4). Bandit's `B105` hit is the `"change-me"` placeholder check, not a stored password.

---

## 4. Controls that held

| Test | Result |
|---|---|
| SQL injection in login, register, journal search and guardian add (4 payloads) | Blocked: 401 / no match |
| Stored XSS and template injection (`<script>`, `onerror`, `{{7*7}}`) in journal entries and notices | Escaped and not evaluated |
| Reflected XSS through query parameters | Not reflected |
| CSRF: POST without a token, and a cross-site POST carrying the victim's cookie | 400 |
| Forged or unsigned session cookie | Redirected to login |
| Role escalation: user to `/admin`, `/journal`, `/pharmacist`; pharmacist POST to `/journal` | 403 |
| IDOR: viewing an unlinked child's journal, removing someone else's link, accepting your own request, editing another patient's entry | All blocked |
| Role downgrade takes effect immediately (role is read from the DB, not the token) | 403 straight away |
| Admin removing their own admin role, or setting an invalid role | Rejected |
| User enumeration through the login message or timing (40 samples each) | Same message; medians 105.7 / 113.8 / 106.9 ms with SD 7–14 ms, so no meaningful difference |
| User enumeration through the registration message | Same message for unknown and taken CPRs |
| Security headers | CSP `default-src 'self'`, XFO DENY, nosniff, no-referrer, `Cache-Control: no-store`, `Vary: Cookie` |
| Debug console, path traversal in `/static`, TRACE | 404 / 404 / 405 |
| CPRs in server logs | 0 occurrences (doctor searches are POST and the open patient is kept in the session) |
| `cpr_synthetic.db` integrity | Read-only URI; SHA-256 unchanged |
| Passwords | Salted scrypt |

---

## 5. Dependency reachability (pip-audit)

| Package | Advisory | Reachable here? | Why |
|---|---|---|---|
| Werkzeug 2.3.7 | CVE-2023-46136, CVE-2024-49767 (multipart DoS) | **Yes**: see F-04 | `request.form` is parsed before login on every POST |
| Werkzeug 2.3.7 | CVE-2024-34069 (debugger RCE) | No | `debug=False`; `/console` returns 404 |
| Werkzeug 2.3.7 | CVE-2024-49766, CVE-2025-66221, CVE-2026-21860, CVE-2026-27199, CVE-2026-102598 (`safe_join` on Windows) | Only on a Windows host | Affects static file serving on Windows. The host here is Linux |
| Flask 2.3.3 | CVE-2026-27205 (missing `Vary: Cookie`) | No (mitigated) | The app sends `Cache-Control: no-store` and `Vary: Cookie` on every response |
| Jinja2 3.1.2 | CVE-2024-22195, CVE-2024-34064 (`xmlattr`) | No | `xmlattr` is not used |
| Jinja2 3.1.2 | CVE-2024-56201, CVE-2024-56326, CVE-2025-27516 (sandbox escape) | No | Templates are fixed files written by the developer, not supplied by users, and the sandbox is not used |
| PyJWT 2.8.0 | CVE-2026-32597, -48522/-24/-25/-26, -101917/-18, -102267–102271, -102275, GHSA-pxh4-856f-4h89 | No | Only `HS256` with a fixed algorithm list. No JWK, JWKS client, PEM keys, detached payloads, `crit` handling or raw-token revocation. Tokens sit inside a signed session cookie |
| PyJWT 2.8.0 | CVE-2025-45768 (disputed) | No | The key is a 64-byte random secret |
| python-dotenv 1.0.0 | CVE-2026-28684 (symlink in `set_key`) | No | The app only calls `load_dotenv` |

---

## 6. Secure by Design scorecard

| SbD principle or pledge goal | Status | Notes |
|---|---|---|
| **P1: Own the customer's security outcomes.** Secure defaults, secure-by-default coding | Partial | Strong: parameterised SQL, autoescaping, CSRF by default, deny-by-default roles, read-only source data. Weak: identity proofing (F-01, F-02) leaves the security burden on users |
| **P2: Radical transparency** | Good | Design decisions in `reasoning.txt`, this report, a full CVE reachability list, documented limits |
| **P3: Lead from the top** | N/A | Organisational. Recommendation: make the identity-proofing decision (F-02) at product-owner level, because the brief causes it |
| Pledge: increase MFA | Not met | F-10 |
| Pledge: no default passwords | Met | The admin password must come from `.env`, and `change-me` is rejected at startup |
| Pledge: reduce whole vulnerability classes | Met for SQLi, XSS and CSRF | Removed through design, not one-off fixes |
| Pledge: security patches | Not met (deliberate) | The stack is pinned by the brief. F-04 is the reachable result, and it can be mitigated without upgrading |
| Pledge: vulnerability disclosure policy | Not met | Add `/.well-known/security.txt` (would be a new route, so it needs approval under the brief) |
| Pledge: CVE transparency | Met | §5 |
| Pledge: evidence of intrusions | Not met | F-07: no access or audit log |

---

## 7. Remediation plan (no upgrades, no new libraries)

| Priority | Finding | Change | Effort |
|---|---|---|---|
| 1 | F-04 | Add `MAX_CONTENT_LENGTH` and reject any POST that isn't `x-www-form-urlencoded` | ~10 lines |
| 2 | F-01 | Guardian links to minors become `pending` until a doctor or admin approves; drop the birth-date field | ~1 table column plus a review list |
| 3 | F-02 | Single-use activation code (stored hashed) required at registration | ~1 table plus one form field |
| 4 | F-05 | `session_version` checked on every request and bumped on logout and role change | ~15 lines |
| 5 | F-07 | `access_log` table, written by the services, plus "who viewed my journal" | ~1 table plus calls |
| 6 | F-03, F-06 | Same response for found and not-found CPRs; per-IP and per-user throttle table; replace the hard lockout with a delay | ~1 table |
| 7 | F-08 to F-11 | Mask CPRs in lists, `umask 077`, 12-character passwords with a denylist, TOTP for staff, TLS and Secure cookie in deployment | Small, independent changes |

## 8. Limitations
- Tested on synthetic data with 6 people. Paging and throughput with the real `cpr_synthetic.db` were not measured.
- One tester, one host (Linux). The Windows-only Werkzeug issues were not exercised.
- Denial of service was tested in a limited way, with no sustained flood.
- No source-code taint analysis beyond bandit and manual review.
