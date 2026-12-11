# Student Project Team Bot

A Persian-language Telegram bot that runs student project teams: students form teams of up to five with a join code, administrators award and deduct points, everyone sees a live leaderboard, and a protected HTTP endpoint exports all teams and scores. I built it in November 2025 with aiogram 3, async SQLAlchemy and FastAPI.

![Workflow of the bot: from /start, students can create or join a team, see their team, the leaderboard and the news, or send a photo; admins can select a student and change points, create members, upload news and list all teams; everything is stored in one SQLite database that the FastAPI export reads](docs/images/workflow.png)

*What students and admins can do after `/start`. Every action reads or writes one SQLite database; the export endpoint reads the same data.*

## What it does

**Students** (the Persian button labels are in parentheses):

- **Create a team** (ایجاد گروه جدید). The creator registers a student ID, gets a 5-digit team code, and can invite further members by student ID.
- **Join a team** (عضویت در گروه). A student who has registered a student ID enters a code. The request goes to every active member of that team, and any one of them can accept or decline it.
- **My team** (نمایش اطلاعات گروه من). Members, their student IDs and scores; editing a member, inviting one, or leaving.
- **Leaderboard** (جدول امتیازات). The top five teams by total points, plus the student's own team rank and its gap to the leader.
- **Latest news** (آخرین اخبار). The most recent announcement, with an optional photo.
- **Send a photo**. Accepted photos are logged and forwarded to the admins, at most three per student in any 24 hours.

**Admins**, whose Telegram IDs are listed in `ADMIN_IDS`:

- **Select a student** by student ID and add or subtract points. Every change is stored with the admin's ID and a timestamp.
- **Create a member** for a student who has not opened the bot yet. The placeholder record is merged with the real account when that student registers.
- **Upload news** as text or a photo with a caption, after a confirmation step.
- **List all teams** with their members and totals.

## How it works

`main.py` starts an aiogram `Dispatcher` with three routers (common, admin and student handlers) and two middlewares: one opens a database session for every update, the other throttles message floods. Conversations that take several steps, such as choosing a student and then a point value, are `StatesGroup` states in `app/states/states.py`, held in memory.

**Data.** Six SQLAlchemy models live in one database, SQLite by default through `aiosqlite`:

| Model | Holds |
|---|---|
| `User` | Telegram ID and student ID |
| `Group` | the 5-digit team code |
| `GroupMember` | a user's membership in a team, `pending` or `active` |
| `ScoreLog` | every point change: student, admin, signed amount, time |
| `LatestNews` | the current announcement and its photo |
| `PhotoLog` | the time of every accepted photo |

**Scores.** A student's score is the sum of their `ScoreLog` entries. A team's total is the sum over its **active** members only, so a pending member's points never count. The leaderboard sorts teams by total.

**Limits.** Joining is refused once a team has five active members; the check runs when the request is made and again when it is accepted. A student's photos are counted over a rolling 24-hour window, and the fourth is refused.

**Team codes.** `app/utils/group_code_gen.py` computes the Schwarzschild radius of a random mass of up to 1,000 solar masses, takes five random digits from it, and retries until the code is not already in use.

## Export API

`api.py` is a separate FastAPI service over the same database. It has two routes:

| Route | Access | Returns |
|---|---|---|
| `GET /` | open | `{"status": "ok", ...}` |
| `GET /api/v1/all-data` | `Authorization: Bearer <API_SECRET_KEY>` | every team with its code, total, and each member's Telegram ID, student ID, status, score and points per admin |

![Interactive API documentation page of the export service, listing GET /api/v1/all-data, locked, and GET / for the status](docs/images/export-api-docs.png)

*The service's interactive documentation at `/docs`, running on fictional demo data.*

I ran the service on a database filled by [`examples/demo_data.py`](examples/demo_data.py) with three fictional teams (11 December 2026). Without a token it answered 403, with a wrong token 401, and with the right one 200. The team totals were 20, 19, 13, matching the sums of the demo points. The first team of the response:

```json
{
  "status": "success",
  "data": [
    {
      "group_code": "13149",
      "group_total_score": 20,
      "members": [
        {
          "telegram_id": 2001,
          "student_id": "S-2001",
          "status": "active",
          "user_total_score": 15,
          "score_details": {
            "9000001": "15"
          }
        },
        {
          "telegram_id": 2002,
          "student_id": "S-2002",
          "status": "active",
          "user_total_score": 5,
          "score_details": {
            "9000001": "5"
          }
        }
      ]
    }
  ]
}
```

Team codes are random, so they change every time the demo database is built.

## Checks

The project report describes offline checks of the database functions with an in-memory SQLite database and fictional records. Two teams received different 5-digit codes. One team was filled to five active members, and the next pending member could not be activated. Points of +12 and −3 gave one student 9; a second active student added 4 for a team total of 13, while a pending student's 100 points were left out; the other team's 20 put the first team second, seven points behind. A photo count over three recent entries and one from 25 hours earlier returned 3. None of these checks talks to Telegram.

## Running it

1. Create a bot with [@BotFather](https://t.me/BotFather) and copy its token.
2. Install the dependencies (Python 3.11):

   ```bash
   python -m pip install -r requirements.txt
   ```

3. Copy `.env.example` to `.env` and fill it in:

   | Variable | Meaning |
   |---|---|
   | `BOT_TOKEN` | the token from @BotFather |
   | `ADMIN_IDS` | comma-separated Telegram IDs of the admins |
   | `DATABASE_URL` | for example `sqlite+aiosqlite:///bot.db` |
   | `API_SECRET_KEY` | a long random string for the export API |

4. Start the bot and, if you need the export, the API:

   ```bash
   python main.py
   python api.py        # serves on http://127.0.0.1:8000
   ```

To try the export without Telegram, build the demo database and point the API at it:

```bash
python examples/demo_data.py
DATABASE_URL=sqlite+aiosqlite:///demo.db API_SECRET_KEY=demo-key BOT_TOKEN=0:x ADMIN_IDS=1 python api.py
curl -H "Authorization: Bearer demo-key" http://127.0.0.1:8000/api/v1/all-data
```

## Project layout

```
main.py                 bot entry point
api.py                  export API
app/config.py           settings from environment variables or .env
app/handlers/           student, admin and common conversation handlers
app/states/             multi-step conversation states
app/db/                 models, engine and database functions
app/keyboards/          reply and inline keyboards
app/middleware/         database session and throttling middlewares
app/utils/              team code generator
examples/demo_data.py   fictional demo database for the export API
docs/                   project report (PDF and Word) and README images
```

## Limitations

- The checks above exercise the database functions; live Telegram conversations, photo forwarding, news delivery and placeholder merges were not tested here.
- The five-member cap is checked before activation, not enforced by the database, so two approvals at the same moment could both pass.
- Conversation states are kept in memory and are lost when the bot restarts.
- The export returns Telegram IDs and student IDs of every member, so `API_SECRET_KEY` must be kept private. On an internal error the API returns the exception text in its response.

## Report

[Project report (PDF)](docs/Student%20Project%20Team%20Bot%20-%20Project%20Report.pdf) · [Word version](docs/Student%20Project%20Team%20Bot%20-%20Project%20Report.docx)

## License

This project is released under the MIT License. See [LICENSE](LICENSE).

---

Reza Barzegar, B.Sc. student in Mechanical Engineering, Sharif University of Technology
