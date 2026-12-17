"""Create a small demo school so every role can be tried in a couple of minutes.

    python manage.py seed_demo

Demo logins (all share the password printed at the end):
    admin    - management dashboard and the Django admin site (/admin/)
    teacher  - teacher dashboard
    student  - student dashboard
"""
from datetime import timedelta
from decimal import Decimal

from django.core.management.base import BaseCommand, CommandError
from django.db import transaction
from django.utils import timezone

from apps.accounts.models import User
from apps.accounts.testing import (
    enroll,
    make_assignment,
    make_management,
    make_student,
    make_subject,
    make_teacher,
)
from apps.teachers.models import Attendance, Grade, Salary

DEMO_PASSWORD = 'demo-pass-2026'


class Command(BaseCommand):
    help = 'Create demo users and sample data (admin, teacher, student). Refuses to run twice.'

    @transaction.atomic
    def handle(self, *args, **options):
        if User.objects.filter(username__in=['admin', 'teacher', 'student']).exists():
            raise CommandError('Demo data already exists. Delete db.sqlite3 and run migrate to start fresh.')

        admin = make_management('admin', first_name='Amina', last_name='Khan', password=DEMO_PASSWORD)
        # The demo admin can also open the Django admin site at /admin/ to add or edit records.
        admin.is_staff = True
        admin.is_superuser = True
        admin.save(update_fields=['is_staff', 'is_superuser'])
        teacher = make_teacher('teacher', teacher_id='T-001', first_name='Daniel',
                               last_name='Wong', password=DEMO_PASSWORD)
        students = [
            make_student('student', student_id='S-1001', first_name='Sara',
                         last_name='Ali', password=DEMO_PASSWORD),
            make_student('student2', student_id='S-1002', first_name='Leo',
                         last_name='Chan', password=DEMO_PASSWORD),
            make_student('student3', student_id='S-1003', first_name='Maya',
                         last_name='Patel', password=DEMO_PASSWORD),
        ]

        programming = make_subject('CS101', 'Introduction to Programming', teacher=teacher)
        databases = make_subject('CS201', 'Database Systems', teacher=teacher)
        for student in students:
            enroll(student, programming)
            enroll(student, databases)

        graded = make_assignment(teacher, programming, title='Loops and Functions', total_marks=50)
        make_assignment(teacher, databases, title='SQL Joins Practice', total_marks=100)

        for student, marks in zip(students, [46, 38.5, 27], strict=True):
            Grade.objects.create(student=student, subject=programming, assignment=graded,
                                 exam_type='Assignment', marks_obtained=marks,
                                 total_marks=graded.total_marks, uploaded_by=teacher)

        today = timezone.now().date()
        for days_ago in range(10):
            day = today - timedelta(days=days_ago)
            for index, student in enumerate(students):
                Attendance.objects.create(student=student, subject=programming, date=day,
                                          is_present=(days_ago + index) % 4 != 0, marked_by=teacher)

        this_month = today.replace(day=1)
        last_month = (this_month - timedelta(days=1)).replace(day=1)
        Salary.objects.create(teacher=teacher, month=last_month, amount=Decimal('28000'),
                              bonus=Decimal('1500'), payment_status='paid', payment_date=last_month)
        Salary.objects.create(teacher=teacher, month=this_month, amount=Decimal('28000'))

        self.stdout.write(self.style.SUCCESS('Demo data created.'))
        self.stdout.write(f'Log in as admin, teacher or student with password: {DEMO_PASSWORD}')
