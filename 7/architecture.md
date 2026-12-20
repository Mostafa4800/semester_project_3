# Architecture (Step 4 — built; designed in Step 1)

## 1. Components
```
 Browser (Jinja HTML + minimal CSS, no JS framework/CDN)
    │  HTTP  127.0.0.1:8002   (session cookie: HttpOnly, SameSite=Lax)
    ▼
┌──────────────────────── Flask 2.3.3 app (app.py → create_app) ───────────────────────┐
│ before_request: load session → verify JWT → load user from users.db → CSRF check     │
│ after_request : security headers (CSP, X-Frame-Options, nosniff, no-store)          │
│                                                                                      │
│ routes/ (blueprints, HTTP only)          decorators (security.py)                    │
│   auth.py      /login /register /logout   public                                     │
│   pages.py     / /dashboard /my-journal   login_required                             │
│                /robots.txt                public                                     │
│   journal.py   /journal                   doctor (edit, POST search) · guardian (read)│
│   guardian.py  /guardian                  user                                       │
│   admin.py     /admin                     role_required("admin")                     │
│   pharmacy.py  /pharmacist                role_required("pharmacist")                │
│        │                                                                             │
│        ▼  services/ (business rules + authorization by object)                       │
│   auth_service · person_service · journal_service · guardian_service                 │
│   notice_service · admin_service · audit_service                                     │
│        │                                                                             │
│        ▼  db.py (connections) · models.py (dataclasses + parameterised SQL)          │
└────────┬───────────────────────────────────────────────┬──────────────────────────────┘
         ▼ READ-ONLY                                      ▼ READ-WRITE
 file:cpr_synthetic.db?mode=ro  + PRAGMA query_only    users.db
 persons (existing, never written)                     users, guardian_links,
                                                       journal_entries, prescriptions, doctor_notices,
                                                       audit_log
```

## 2. Data model (users.db)  —  persons.id is the only link to cpr_synthetic.db
```
users           id PK, cpr UNIQUE, person_id UNIQUE NULL, password_hash, role
                (user|doctor|pharmacist|admin), token_version, failed_logins,
                locked_until, created_at
guardian_links  id PK, guardian_user_id → users.id, child_person_id, status
                (active=minor same address | approved | pending), UNIQUE(guardian, child)
journal_entries id PK, person_id, doctor_user_id, title, body, created_at, updated_at
prescriptions   id PK, person_id, doctor_user_id, drug, dosage, instructions,
                active, created_at, updated_at
doctor_notices  id PK, person_id, sender_user_id, subject, message, status(new|read), created_at
audit_log       id PK, actor_user_id, action, target_person_id, at
```
Derived roles (not stored): guardian/parent = has ≥1 active link; kid = person_id appears
as child_person_id in an active link.

## 3. Auth flow
```
Register: cpr+password+confirm → validate format/policy → CPR exists in persons?
          → not already linked to a user? → hash → INSERT users(role=user) → redirect /login
Login:    cpr+password → account locked? → check_password_hash
          ├─ fail → failed_logins++ (lock 15 min after 5) → generic error
          └─ ok   → session.clear() (no fixation) → JWT{sub,role,ver,iat,exp=30m}
                   HS256 signed with JWT_SECRET → stored in session → /dashboard
Request:  decode JWT (algorithms=["HS256"], exp checked) → load user → ver == token_version?
          → role read from DB, not trusted from token → decorators allow/deny (403)
Logout:   token_version++ (all tokens dead) → session.clear() → /login
```
