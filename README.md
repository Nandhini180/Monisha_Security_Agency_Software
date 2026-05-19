# Payroll Suite

Django and PostgreSQL payroll software for security agency operations, focused now on:

- `EMPLOYEE MASTER DATA`
- `ATTENDANCE`
- `SALARY CALCULATION`

The sidebar also keeps placeholders and basic pages for:

- `INVOICE`
- `OUTSTANDING`
- `EXPENSES`
- `ADVANCE`
- `UNIFORM`
- `CLIENT DATABASE`

## What Is Implemented

### Employee Master Data

- Auto-generated employee code in company format like `MSA-EMP-0001`
- Default seeded companies:
  - `Monisha Security Agency`
  - `Thirumalai Security Agency`
  - `A9 Security and Allied Services`
- Full employee form with personal, compliance, bank, site, branch, and field officer details
- Automated age display from date of birth
- PT applicability and PT amount per employee

### Attendance

- Monthly attendance sheet by `site + month`
- Optional employee filter
- Manual table entry for duty, week off, OT, leave, and late coming
- Automatic record creation for employees mapped to the selected site

### Salary Calculation

- Monthly salary sheet by `site + month`
- Optional employee, branch, and field officer filters
- Manual fixed structure entry for:
  - Basic
  - DA
  - HRA
  - Special Allowance
  - Conveyance
  - OT
  - PF Gross
  - ESI Gross
- Automatic earned salary calculation based on month days and attendance
- Automatic deduction pull for:
  - PF
  - ESI
  - PT
  - Uniform balance
  - Advance balance
- Bank transfer CSV export

## Local Run

```bash
python manage.py migrate
python manage.py createsuperuser
python manage.py runserver
```

Open `http://127.0.0.1:8000`

## Docker Run

```bash
docker compose up --build
```

Open:

- Website: `http://localhost:8000`
- Adminer: `http://localhost:8080`

PostgreSQL container defaults:

- Database: `payrollsuite`
- Username: `payrolluser`
- Password: `payrollpass`
- Host inside Docker network: `db`

## Notes

- The project now migrates cleanly with PostgreSQL-ready Docker compose.
- Default companies are created automatically during migration.
- Salary earned values are auto-calculated from attendance against calendar month days.
- Uniform and advance deductions are pulled from their existing modules as current outstanding balances.
