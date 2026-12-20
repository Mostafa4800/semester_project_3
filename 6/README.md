# MedJournal

Small Flask app: personal medical journal, doctor notices, guardians, doctor/pharmacist/admin roles.
See `ARCHITECTURE.md` (diagram) and `reasoning.txt` (step-by-step log).

## Run (Python 3.12)

1. Put the provided database at `data/cpr_synthetic.db` (or set `CPR_DB_PATH`).
2. Create the virtual environment and install the pinned stack:

       python3.12 -m venv .venv
       .venv/bin/pip install -r requirements.txt

3. `.env` already holds generated secrets. Set `ADMIN_CPR` to a CPR that exists in
   `cpr_synthetic.db` and, optionally, `ADMIN_PASSWORD`.
4. Start the server:

       .venv/bin/python run.py

5. Open http://127.0.0.1:8002

`users.db` is created automatically in `data/`. `cpr_synthetic.db` is opened read-only and never changed.
