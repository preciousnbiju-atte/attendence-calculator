# Attendance Calculator Website

A Flask attendance calculator with:
- Combined attendance planning for `PST`, `GRE`, and `Health`
- PostgreSQL-backed feedback storage
- A `/health` endpoint for app and database checks

## Run locally

```bash
pip install -r requirements.txt
set DATABASE_URL=postgresql://postgres:password@localhost:5432/attendance_db
python app.py
```

Open: `http://127.0.0.1:5050`

## API endpoints

- `GET /health` returns the app status and database connectivity
- `POST /api/feedback` saves feedback into PostgreSQL
- `GET /api/feedback/latest` returns the latest saved feedback

## Run tests

```bash
python -m unittest discover -s tests
```
