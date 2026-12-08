# Student Project Team Bot

A Persian Telegram bot for student project teams and administrators. The bot uses aiogram conversation states, async SQLAlchemy with SQLite, and a separate FastAPI reporting interface.

## Workflows

- Students create a group, request to join by group code, review memberships, and see group standings. Standard groups use five-digit codes. The approval flow checks a cap of five active members.
- Administrators add signed score adjustments to a student's history. Group totals include the score histories of current active members. The bot also supports notices and photo submissions.
- The photo handler checks a three-submission limit over a rolling 24-hour window. The count records submissions before forwarding is attempted.
- FastAPI exposes one protected export route and a separate status route.

The report's in-memory fixture verified standard code shape, sequential admission through five active members, active-member score aggregation, leaderboard rank, and the rolling photo-log count. It used fictional records and did not connect to Telegram or generate an export.

## Source layout

- `app/handlers/` contains the student and administrator conversation handlers.
- `app/db/` contains the models and asynchronous data functions.
- `main.py` is the bot entry point. `api.py` implements the reporting interface.
- `requirements.txt` lists the Python dependencies.

## Project report

[PDF](docs/Student%20Project%20Team%20Bot%20-%20Project%20Report.pdf) · [Word](docs/Student%20Project%20Team%20Bot%20-%20Project%20Report.docx)
