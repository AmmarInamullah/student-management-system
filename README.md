# Student Management System

[![CI](https://github.com/AmmarInamullah/student-management-system/actions/workflows/ci.yml/badge.svg)](https://github.com/AmmarInamullah/student-management-system/actions/workflows/ci.yml)
![Python](https://img.shields.io/badge/Python-3.12%2B-blue)
![Django](https://img.shields.io/badge/Django-5.2%20LTS-green)
![License](https://img.shields.io/badge/License-MIT-yellow)

A Django web app where **students**, **teachers** and **school management** each log in to their own dashboard. Teachers create assignments and enter marks, students see their own grades and attendance, and management gets a school-wide overview.

I built this as a personal project to practise Django, relational data modelling and role-based access control.

![Student dashboard](screenshots/student-dashboard.PNG)

## Try it in 2 minutes

```bash
git clone https://github.com/AmmarInamullah/student-management-system.git
cd student-management-system
python -m venv venv
venv\Scripts\activate          # Windows
# source venv/bin/activate     # macOS / Linux
pip install -r requirements.txt
copy .env.example .env         # Windows  (macOS / Linux: cp .env.example .env)
python manage.py migrate
python manage.py seed_demo
python manage.py runserver
```

Open http://127.0.0.1:8000 and log in with any demo account. The password for all three is `demo-pass-2026`.

| Username | Role | What you can try |
| --- | --- | --- |
| `student` | Student | Dashboard, grades, attendance |
| `teacher` | Teacher | Create an assignment, upload grades, view students per subject, salary history |
| `admin` | Management | School overview, search students, list teachers, plus the Django admin at `/admin/` |

## Features by role

**Students**
- Dashboard with enrolled subjects, average score, attendance rate, upcoming assignments and recent grades
- Grades page with letter grades and the highest result
- Attendance page grouped by subject

**Teachers**
- Dashboard with subjects taught, student count, assignments waiting for grades, and this month's salary
- Create assignments, only for subjects they teach
- Upload marks for a whole class at once. Every row is checked (number, not negative, not above the total) and nothing is saved unless all rows are valid.
- See the students and grades for each of their subjects
- Salary history with paid and pending totals

**Management**
- School overview: totals for students, teachers, subjects and departments, recent students, average grade, pending salaries
- Student list with search by name or ID, and a teacher list
- Adding and editing records (students, teachers, subjects, enrolments, salaries, attendance) is done in the Django admin site

## How access control works

Every user has one role: `student`, `teacher` or `management`. Each page is protected by a `@role_required(...)` decorator:

- Logged-out visitors are sent to the login page.
- Users with the wrong role are sent back to their own dashboard with "Access denied".
- On top of the role check, each query is limited to the user's own data: students only see their own grades and attendance, and teachers only see their own assignments, subjects and salary records.
- An account with a role but no matching profile is logged out with a clear message.

## Architecture

```mermaid
flowchart LR
    Browser -->|login| Accounts
    Accounts -->|role = student| Students
    Accounts -->|role = teacher| Teachers
    Accounts -->|role = management| Management
    Students --> DB[(SQLite)]
    Teachers --> DB
    Management --> DB
    Admin[Django admin] --> DB
```

| App | Responsibility | Main models |
| --- | --- | --- |
| `apps/accounts` | Custom user with a role, login and logout, role decorator, departments and semesters | `User`, `Department`, `AcademicYear`, `Semester` |
| `apps/students` | Student pages | `StudentProfile`, `Subject`, `Enrollment` |
| `apps/teachers` | Teacher pages, grading rules | `TeacherProfile`, `Assignment`, `Grade`, `Attendance`, `Salary` |
| `apps/management` | School overview pages | `StaffRecord`, `PaymentRecord` |

Letter grades come from one function, `letter_grade_for()`: A ≥ 90, B+ ≥ 80, B ≥ 70, C+ ≥ 60, C ≥ 50, D ≥ 40, otherwise F.

## Tech stack

| Area | Tools |
| --- | --- |
| Backend | Python, Django 5.2 LTS |
| Frontend | Django templates, Bootstrap 5, Font Awesome |
| Database | SQLite |
| Quality | Django test framework, Ruff, GitHub Actions, Dependabot |

## Configuration

Settings are read from environment variables (or a `.env` file). See [`.env.example`](.env.example).

| Variable | Purpose |
| --- | --- |
| `DJANGO_DEBUG` | `true` for local development only. Off by default. |
| `DJANGO_SECRET_KEY` | Required when debug is off. The app refuses to start without it. |
| `DJANGO_ALLOWED_HOSTS` | Comma-separated host names, e.g. `localhost,127.0.0.1` |
| `DJANGO_CSRF_TRUSTED_ORIGINS` | Needed only when deployed behind HTTPS |

## Running the tests

```bash
python manage.py test
ruff check .
```

The test suite covers login and logout for each role, every protected page against logged-out and wrong-role users, grade validation (negative, above total, total of 0, non-numeric input), letter-grade boundaries, crafted form submissions for another teacher's subject, and that students and teachers only see their own records. GitHub Actions runs the linter, a missing-migrations check and the tests on every push and pull request.

## Screenshots

| Teacher dashboard | Management dashboard |
| --- | --- |
| ![Teacher dashboard](screenshots/teacher-dashboard.PNG) | ![Management dashboard](screenshots/admin-dashboard.PNG) |

| Grades | Create assignment |
| --- | --- |
| ![Grades](screenshots/view_grades.PNG) | ![Create assignment](screenshots/create-assignment.PNG) |

## Known limitations

- Attendance and salary records are entered through the Django admin. There is no teacher page for taking attendance yet.
- The student dashboard shows an **average percentage**, not a GPA. A real GPA would need a grade-point scale and credit weighting.
- No report export (PDF or Excel) and no password-reset emails.
- SQLite only. It is fine for a demo but not for many simultaneous users.

## What I would build next

1. A teacher page for taking attendance for a whole class.
2. CSV export of grades for each subject.
3. PostgreSQL and a hosted demo.

## License

[MIT](LICENSE) © 2026 Ammar Inamullah
