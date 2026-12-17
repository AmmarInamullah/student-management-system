"""Small helpers for building test data. Used by the test suites and seed_demo."""
from datetime import date, timedelta

from django.utils import timezone

from apps.accounts.models import AcademicYear, Department, Semester, User
from apps.students.models import Enrollment, StudentProfile, Subject
from apps.teachers.models import Assignment, TeacherProfile

DEFAULT_PASSWORD = 'test-pass-123'


def make_semester():
    year, _ = AcademicYear.objects.get_or_create(
        year='2025/26',
        defaults={'start_date': date(2025, 9, 1), 'end_date': date(2026, 6, 30), 'is_current': True},
    )
    semester, _ = Semester.objects.get_or_create(
        academic_year=year,
        semester_type='fall',
        defaults={'start_date': date(2025, 9, 1), 'end_date': date(2025, 12, 31), 'is_current': True},
    )
    return semester


def make_department(code='CS', name='Computer Science'):
    department, _ = Department.objects.get_or_create(code=code, defaults={'name': name})
    return department


def make_user(username, user_type, first_name='', last_name='', password=DEFAULT_PASSWORD):
    return User.objects.create_user(
        username=username,
        password=password,
        user_type=user_type,
        first_name=first_name or username.title(),
        last_name=last_name or 'Test',
    )


def make_student(username='student', student_id=None, **user_fields):
    user = make_user(username, 'student', **user_fields)
    return StudentProfile.objects.create(
        user=user,
        student_id=student_id or f'S-{username}',
        department=make_department(),
        current_semester=make_semester(),
    )


def make_teacher(username='teacher', teacher_id=None, **user_fields):
    user = make_user(username, 'teacher', **user_fields)
    return TeacherProfile.objects.create(
        user=user,
        teacher_id=teacher_id or f'T-{username}',
        department=make_department(),
        employment_type='full_time',
        qualification='MSc Computer Science',
        specialization='Software Engineering',
        joining_date=date(2024, 9, 1),
    )


def make_management(username='admin_user', **user_fields):
    return make_user(username, 'management', **user_fields)


def make_subject(code='CS101', name='Intro to Programming', teacher=None):
    subject = Subject.objects.create(
        code=code,
        name=name,
        department=make_department(),
        semester=make_semester(),
    )
    if teacher is not None:
        teacher.subjects_taught.add(subject)
    return subject


def enroll(student, subject):
    return Enrollment.objects.create(student=student, subject=subject)


def make_assignment(teacher, subject, title='Homework 1', total_marks=100, status='published'):
    return Assignment.objects.create(
        teacher=teacher,
        subject=subject,
        title=title,
        description='Practice problems',
        due_date=timezone.now() + timedelta(days=7),
        total_marks=total_marks,
        status=status,
    )
