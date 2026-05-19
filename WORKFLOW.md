# Payroll Workflow

## 1. Employee Master Data

1. Default companies are already seeded:
   - `MSA`
   - `TSA`
   - `A9`
2. Create client, site, branch, and field officer master data as needed.
3. Add employees from `EMPLOYEE MASTER DATA`.
4. Employee code is generated automatically on save from the company code.
5. Capture Aadhaar, PF UAN, ESI IP, bank details, photo, application form, site, branch, and status.

## 2. Attendance

1. Open `ATTENDANCE`.
2. Select the site and month.
3. The system creates the monthly attendance sheet automatically.
4. Enter values manually for:
   - Duty
   - Week off
   - OT
   - Leave type
   - Leave availed
   - Late coming
5. Save the sheet.

## 3. Salary Calculation

1. Open `SALARY CALCULATION`.
2. Select the same site and month used for attendance.
3. Enter the fixed salary structure manually for each employee.
4. Enable only the components needed for that employee and month.
5. The system calculates earned salary automatically using:
   - selected month days
   - attendance total duty
6. The system calculates deductions automatically for:
   - PF = PF Earned x 12%
   - ESI = ESI Earned x 0.75%
   - PT from employee master
   - Uniform from uniform balance
   - Advance from advance balance
7. Save the salary sheet.
8. Export bank transfer CSV if required.

## 4. Remaining Modules

- `INVOICE`
- `OUTSTANDING`
- `EXPENSES`
- `ADVANCE`
- `UNIFORM`
- `CLIENT DATABASE`

These remain available in the sidebar and can be expanded in the next phase without changing the current employee-attendance-salary workflow.
