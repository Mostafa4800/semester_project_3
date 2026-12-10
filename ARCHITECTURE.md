# Architecture – Medical Journal Web App (Step 1 design)

## 1. Component diagram

```
                   Browser (Jinja HTML + minimal CSS, no JS framework/CDN)
                                     │ HTTP  127.0.0.1:8002
┌────────────────────────────────────▼─────────────────────────────────────────┐
│ app.py  create_app()  – loads config.py (.env), registers blueprints,        │
│                         init users.db tables, prints sqlite3.sqlite_version  │
│                                                                              │
│ routes/ (Blueprints: parse request → call service → render template)         │
│  auth.py        /  /login  /register  /logout                                │
│  dashboard.py   /dashboard                                                   │
│  journal.py     /my-journal (+doctor notice form)   /journal (doctor)        │
│  guardian.py    /guardian                                                    │
│  admin.py       /admin                                                       │
│  pharmacist.py  /pharmacist  (Drug store)                                    │
│  misc.py        /robots.txt                                                  │
│        │   decorators: login_required, role_required  (services/auth_service)│
│        ▼                                                                     │
│ services/ (business rules, no Flask request objects)                         │
│  auth_service  person_service  journal_service  guardian_service             │
│  admin_service                                                               │
│        ▼                                                                     │
│ db.py + models/  (stdlib sqlite3, plain SQL)                                 │
│  person.py (read-only) │ user.py guardian_link.py journal_entry.py           │
│                        │ doctor_notice.py                                    │
└─────────┬──────────────┴──────────────────────────┬──────────────────────────┘
          ▼ file:data/cpr_synthetic.db?mode=ro       ▼ read-write
 ┌──────────────────────────────┐        ┌────────────────────────────────────┐
 │ cpr_synthetic.db (EXISTING)  │        │ users.db (app-owned)               │
 │ persons(id, cpr, birth_date, │◄─ id ──│ user(id, cpr, password_hash, role, │
 │  gender, first_name,         │        │      person_id)                    │
 │  last_name, street,          │        │ guardian_link(guardian_user_id,    │
 │  postal_code, city)          │        │      ward_person_id)               │
 │ metadata                     │        │ journal_entry(person_id, doctor_id,│
 │ never written, no CREATE     │        │      date, text, prescription)     │
 └──────────────────────────────┘        │ doctor_notice(person_id, message,  │
                                         │      created_at, status)           │
                                         └────────────────────────────────────┘
```

## 2. Auth flow

```
Register: CPR + pw + confirm ─► pw == confirm? ─► CPR unused in user?
          ─► argon2.hash(pw) ─► INSERT user(role='user',
             person_id = random persons.id not yet linked) ─► redirect /login

Login:    CPR + pw ─► SELECT user by CPR ─► argon2.verify
          ─► session.clear(); session['token'] = JWT{sub:user_id, iat, exp}
             (HS256, JWT_SECRET from .env) ─► redirect /dashboard
          on failure: one generic error message

Request:  login_required: decode JWT from session (sig + exp) ─► load user
          from users.db ─► g.user        (fail → redirect /login)
          role_required(*roles): g.user.role (from DB, never from client) in roles
          else 403

Logout:   session.clear() ─► redirect /login
```

## 3. Role matrix

| Route          | user | guardian* | doctor | pharmacist | admin |
|----------------|:----:|:---------:|:------:|:----------:|:-----:|
| /dashboard     | own  | own       | own    | own        | own   |
| /my-journal    | own  | own       | own    | own        | own   |
| /guardian      |  ✓   | ✓ + wards' journals | ✓ | ✓        | ✓     |
| /journal       |      |           | search CPR, edit entries/prescriptions | | |
| /pharmacist    |      |           |        | read prescriptions |  |
| /admin         |      |           |        |            | all, edit, add doctors |

*guardian/kid are derived from guardian_link rows, not stored roles.
