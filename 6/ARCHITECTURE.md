# MedJournal – Architecture

## 1. Component diagram

```
                     Browser (Jinja HTML + style.css, no JS)
                                   │  HTTP 127.0.0.1:8002
                                   │  cookie: mj_session (signed, HttpOnly, SameSite=Strict)
                                   ▼                           └─ contains a JWT (HS256, 30 min)
┌──────────────────────────────────────────────────────────────────────────────────────────┐
│ Flask 2.3.3 app  (app/__init__.py  create_app)                                             │
│                                                                                            │
│  before_request:  verify_csrf()  →  current_user_from_session() (JWT + token_version)      │
│  after_request:   security headers (CSP, X-Frame-Options, no-store, …)                     │
│                                                                                            │
│  ┌──────────────── routes/ (blueprints, thin) ─────────────────┐                           │
│  │ auth.py        /login  /register  /logout                   │                           │
│  │ main.py        /  /dashboard  /robots.txt                   │  @login_required          │
│  │ journal.py     /my-journal  /journal                        │  @role_required(...)      │
│  │ guardian.py    /guardian                                    │                           │
│  │ admin.py       /admin               (admin)                 │                           │
│  │ pharmacist.py  /pharmacist          (pharmacist)            │                           │
│  └──────────────────────────────┬──────────────────────────────┘                           │
│                                 ▼                                                          │
│  ┌──────────────── services/ (all SQL + rules) ────────────────┐   security.py            │
│  │ auth_service      register / authenticate / JWT session     │   • scrypt hashing        │
│  │ person_service    SELECT-only on persons                    │   • PyJWT issue/verify    │
│  │ journal_service   entries, prescriptions, doctor notices    │──▶• Fernet encrypt/decrypt│
│  │ guardian_service  parent/kid links + derived roles          │   • CSRF, throttle        │
│  │ user_service      admin: add doctor, roles, enable/disable  │   • decorators, headers   │
│  │ audit_service     append-only audit log                     │                           │
│  └───────────────┬─────────────────────────────┬───────────────┘                           │
│                  │ db.py                       │                                           │
└──────────────────┼─────────────────────────────┼───────────────────────────────────────────┘
                   ▼                             ▼
   ┌───────────────────────────────┐   ┌───────────────────────────────────────────────┐
   │ cpr_synthetic.db  (READ-ONLY) │   │ users.db  (read-write, created by the app)     │
   │ file:…?mode=ro + query_only   │   │ users · stored_secrets · guardian_links        │
   │ persons                       │   │ journal_entries* · doctor_notices* · audit_log │
   └───────────────────────────────┘   └───────────────────────────────────────────────┘
          person_id links the two (no cross-db FK)       * text columns Fernet-encrypted
```

## 2. Auth flow

```
Register: cpr+password+confirm ─▶ normalize CPR ─▶ password policy ─▶ persons has CPR?
          and no account linked? ─▶ INSERT users(role='user', person_id) ─▶ redirect /login
          (one generic error for "unknown" and "already registered" → no enumeration)

Login:    CSRF ok? ─▶ throttle (per CPR + per IP) ─▶ scrypt check (dummy hash if unknown)
          ─▶ session.clear() ─▶ session["jwt"] = JWT{sub, role, tv, exp} ─▶ /dashboard

Request:  cookie signature ok ─▶ JWT signature/exp ok ─▶ load user ─▶ is_active,
          role == jwt.role, token_version == jwt.tv ─▶ g.user   (else session cleared)

Logout:   POST + CSRF ─▶ token_version += 1 (kills every issued JWT) ─▶ session.clear() ─▶ /login
Role change / disable by admin ─▶ token_version += 1 ─▶ that user is logged out at once.
```

## 3. Who can see what

| Page | user | parent (derived) | kid (derived) | doctor | pharmacist | admin |
|---|---|---|---|---|---|---|
| /dashboard (own record only) | ✓ | ✓ | ✓ | ✓ | ✓ | ✓ |
| /my-journal + notice form | ✓ | ✓ | ✓ | ✓ | ✓ | ✓ |
| /journal | – | read active wards | – | search by exact CPR, add/edit entries & prescriptions, handle notices | – | – |
| /guardian | ✓ add/remove wards; allow/revoke own guardians | ✓ | ✓ | ✓ | ✓ | ✓ |
| /pharmacist (Drug store) | – | – | – | – | read records + prescriptions | – |
| /admin | – | – | – | – | – | read records, edit accounts, add doctors |
