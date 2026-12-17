import math

from django.contrib import messages
from django.db import transaction
from django.db.models import Sum
from django.shortcuts import get_object_or_404, redirect, render
from django.utils import timezone

from apps.accounts.decorators import missing_profile, role_required
from apps.students.models import Enrollment, StudentProfile, Subject

from .forms import AssignmentForm
from .models import Assignment, Grade, Salary

EXAM_TYPES = ('Assignment', 'Quiz', 'Midterm', 'Final')


def _teacher_profile(request):
    return getattr(request.user, 'teacher_profile', None)


@role_required('teacher')
def teacher_dashboard(request):
    teacher = _teacher_profile(request)
    if teacher is None:
        return missing_profile(request, 'teacher')

    subjects = teacher.subjects_taught.all()
    students_count = StudentProfile.objects.filter(
        enrollments__subject__in=subjects
    ).distinct().count()

    recent_assignments = Assignment.objects.filter(
        teacher=teacher
    ).order_by('-created_at')[:5]

    pending_grades = Assignment.objects.filter(
        teacher=teacher,
        status='published'
    ).exclude(
        grade__isnull=False
    ).count()

    current_month = timezone.now().replace(day=1).date()
    current_salary = Salary.objects.filter(
        teacher=teacher,
        month=current_month
    ).first()

    context = {
        'teacher': teacher,
        'subjects': subjects,
        'subjects_count': subjects.count(),
        'students_count': students_count,
        'recent_assignments': recent_assignments,
        'pending_grades': pending_grades,
        'current_salary': current_salary,
    }

    return render(request, 'teachers/dashboard.html', context)


@role_required('teacher')
def create_assignment(request):
    teacher = _teacher_profile(request)
    if teacher is None:
        return missing_profile(request, 'teacher')

    if request.method == 'POST':
        form = AssignmentForm(request.POST, request.FILES, teacher=teacher)
        if form.is_valid():
            assignment = form.save(commit=False)
            assignment.teacher = teacher
            assignment.save()
            messages.success(request, f'Assignment "{assignment.title}" created successfully!')
            return redirect('teacher_dashboard')
    else:
        form = AssignmentForm(teacher=teacher)

    return render(request, 'teachers/create_assignment.html', {'form': form})


def _parse_marks(raw_marks, total_marks):
    """Turn the submitted text into a mark, or return (None, error message)."""
    try:
        marks = float(raw_marks)
    except (TypeError, ValueError):
        return None, 'must be a number'
    if not math.isfinite(marks):
        return None, 'must be a number'
    if marks < 0:
        return None, 'cannot be negative'
    if marks > total_marks:
        return None, f'cannot be more than {total_marks}'
    return marks, None


@role_required('teacher')
def upload_grades(request, assignment_id=None):
    teacher = _teacher_profile(request)
    if teacher is None:
        return missing_profile(request, 'teacher')

    if assignment_id:
        assignment = get_object_or_404(Assignment, id=assignment_id, teacher=teacher)
        students = StudentProfile.objects.filter(
            enrollments__subject=assignment.subject,
            enrollments__is_active=True
        ).select_related('user').distinct()

        submitted = {}
        if request.method == 'POST':
            # Check every row first, and save nothing unless all rows are valid.
            errors = []
            valid_rows = []
            for student in students:
                raw_marks = (request.POST.get(f'marks_{student.id}') or '').strip()
                exam_type = request.POST.get(f'exam_type_{student.id}', 'Assignment')
                submitted[student.id] = raw_marks
                if not raw_marks:
                    continue
                if exam_type not in EXAM_TYPES:
                    exam_type = 'Assignment'
                marks, error = _parse_marks(raw_marks, assignment.total_marks)
                if error:
                    errors.append(f'{student.user.get_full_name() or student.student_id}: marks {error}.')
                else:
                    valid_rows.append((student, marks, exam_type))

            if errors:
                for error in errors:
                    messages.error(request, error)
            else:
                with transaction.atomic():
                    for student, marks, exam_type in valid_rows:
                        Grade.objects.update_or_create(
                            student=student,
                            subject=assignment.subject,
                            assignment=assignment,
                            defaults={
                                'marks_obtained': marks,
                                'total_marks': assignment.total_marks,
                                'exam_type': exam_type,
                                'uploaded_by': teacher,
                            },
                        )
                messages.success(request, f'Grades uploaded for {assignment.title}!')
                return redirect('teacher_dashboard')

        context = {
            'assignment': assignment,
            'students': students,
            'submitted': submitted,
        }
        status = 400 if request.method == 'POST' else 200
        return render(request, 'teachers/upload_grades.html', context, status=status)

    pending_assignments = Assignment.objects.filter(
        teacher=teacher,
        status='published'
    ).exclude(
        grade__isnull=False
    ).distinct()

    return render(request, 'teachers/grade_assignments.html', {
        'pending_assignments': pending_assignments
    })


@role_required('teacher')
def salary_view(request):
    teacher = _teacher_profile(request)
    if teacher is None:
        return missing_profile(request, 'teacher')

    salaries = Salary.objects.filter(teacher=teacher).order_by('-month')

    total_earned = salaries.aggregate(total=Sum('net_amount'))['total'] or 0
    total_paid = salaries.filter(payment_status='paid').aggregate(total=Sum('net_amount'))['total'] or 0
    total_pending = salaries.filter(payment_status='pending').aggregate(total=Sum('net_amount'))['total'] or 0

    context = {
        'salaries': salaries,
        'total_earned': total_earned,
        'total_paid': total_paid,
        'total_pending': total_pending,
    }
    return render(request, 'teachers/salary.html', context)


@role_required('teacher')
def view_subject_students(request, subject_id):
    teacher = _teacher_profile(request)
    if teacher is None:
        return missing_profile(request, 'teacher')

    subject = Subject.objects.filter(id=subject_id).first()
    if subject is None:
        messages.error(request, 'Subject not found.')
        return redirect('teacher_dashboard')

    if not teacher.subjects_taught.filter(id=subject.id).exists():
        messages.error(request, 'You are not authorized to view this subject.')
        return redirect('teacher_dashboard')

    enrollments = Enrollment.objects.filter(
        subject=subject,
        is_active=True
    ).select_related('student', 'student__user')

    students = [e.student for e in enrollments]

    grades = Grade.objects.filter(
        subject=subject,
        student__in=students
    ).select_related('student')

    grade_dict = {grade.student.id: grade for grade in grades}

    context = {
        'subject': subject,
        'students': students,
        'grades': grade_dict,
        'student_count': len(students),
    }
    return render(request, 'teachers/subject_students.html', context)
