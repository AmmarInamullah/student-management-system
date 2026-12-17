from datetime import date
from decimal import Decimal

from django.core.exceptions import ValidationError
from django.test import TestCase
from django.urls import reverse
from django.utils import timezone

from apps.accounts.testing import (
    enroll,
    make_assignment,
    make_student,
    make_subject,
    make_teacher,
)
from apps.teachers.models import Assignment, Grade, Salary, letter_grade_for


class LetterGradeTests(TestCase):
    def test_every_band_and_its_boundaries(self):
        cases = [
            (100, 'A'), (90, 'A'), (89.99, 'B+'),
            (80, 'B+'), (79.99, 'B'),
            (70, 'B'), (69.99, 'C+'),
            (60, 'C+'), (59.99, 'C'),
            (50, 'C'), (49.9, 'D'),
            (40, 'D'), (39.9, 'F'),
            (0, 'F'),
        ]
        for percentage, expected in cases:
            with self.subTest(percentage=percentage):
                self.assertEqual(letter_grade_for(percentage), expected)


class GradeModelTests(TestCase):
    def setUp(self):
        self.teacher = make_teacher()
        self.subject = make_subject(teacher=self.teacher)
        self.student = make_student()

    def make_grade(self, marks, total=100):
        return Grade.objects.create(
            student=self.student,
            subject=self.subject,
            exam_type='Quiz',
            marks_obtained=marks,
            total_marks=total,
            uploaded_by=self.teacher,
        )

    def test_percentage_and_letter_are_calculated_on_save(self):
        grade = self.make_grade(45, total=50)
        self.assertEqual(grade.percentage, 90)
        self.assertEqual(grade.grade_letter, 'A')

    def test_decimal_marks_are_allowed(self):
        grade = self.make_grade(37.5, total=50)
        self.assertEqual(grade.percentage, 75)
        self.assertEqual(grade.grade_letter, 'B')

    def test_full_and_zero_marks_are_allowed(self):
        self.assertEqual(self.make_grade(100).grade_letter, 'A')
        self.assertEqual(self.make_grade(0).grade_letter, 'F')

    def test_negative_marks_are_rejected(self):
        with self.assertRaises(ValidationError):
            self.make_grade(-1)

    def test_marks_above_total_are_rejected(self):
        with self.assertRaises(ValidationError):
            self.make_grade(101)

    def test_zero_total_marks_is_rejected_instead_of_crashing(self):
        with self.assertRaises(ValidationError):
            self.make_grade(0, total=0)
        self.assertEqual(Grade.objects.count(), 0)


class UploadGradesTests(TestCase):
    def setUp(self):
        self.teacher = make_teacher('bob')
        self.subject = make_subject(teacher=self.teacher)
        self.assignment = make_assignment(self.teacher, self.subject, total_marks=50)
        self.alice = make_student('alice')
        self.dan = make_student('dan')
        enroll(self.alice, self.subject)
        enroll(self.dan, self.subject)
        self.url = reverse('upload_grades', args=[self.assignment.id])
        self.client.force_login(self.teacher.user)

    def post_marks(self, alice_marks, dan_marks='', alice_exam='Quiz'):
        return self.client.post(self.url, {
            f'marks_{self.alice.id}': alice_marks,
            f'exam_type_{self.alice.id}': alice_exam,
            f'marks_{self.dan.id}': dan_marks,
        })

    def test_teacher_sees_the_enrolled_students(self):
        response = self.client.get(self.url)
        self.assertContains(response, self.alice.student_id)
        self.assertContains(response, self.dan.student_id)

    def test_valid_marks_are_saved(self):
        response = self.post_marks('40', '25.5')
        self.assertRedirects(response, reverse('teacher_dashboard'))
        alice_grade = Grade.objects.get(student=self.alice)
        self.assertEqual(alice_grade.percentage, 80)
        self.assertEqual(alice_grade.exam_type, 'Quiz')
        self.assertEqual(Grade.objects.get(student=self.dan).percentage, 51)

    def test_resubmitting_updates_instead_of_duplicating(self):
        self.post_marks('40')
        self.post_marks('45')
        self.assertEqual(Grade.objects.filter(student=self.alice).count(), 1)
        self.assertEqual(Grade.objects.get(student=self.alice).marks_obtained, 45)

    def test_empty_rows_are_skipped(self):
        self.post_marks('40', '')
        self.assertFalse(Grade.objects.filter(student=self.dan).exists())

    def test_invalid_marks_save_nothing_and_keep_entered_values(self):
        for bad_value in ['abc', '-5', '51', 'nan', 'inf']:
            with self.subTest(value=bad_value):
                response = self.post_marks('40', bad_value)
                self.assertEqual(response.status_code, 400)
                self.assertEqual(Grade.objects.count(), 0)
                self.assertContains(response, 'value="40"', status_code=400)

    def test_unknown_exam_type_falls_back_to_assignment(self):
        self.post_marks('40', alice_exam='<script>')
        self.assertEqual(Grade.objects.get(student=self.alice).exam_type, 'Assignment')

    def test_teacher_cannot_grade_another_teachers_assignment(self):
        other_teacher = make_teacher('eve')
        other_subject = make_subject('CS999', teacher=other_teacher)
        other_assignment = make_assignment(other_teacher, other_subject)
        response = self.client.get(reverse('upload_grades', args=[other_assignment.id]))
        self.assertEqual(response.status_code, 404)


class CreateAssignmentTests(TestCase):
    def setUp(self):
        self.teacher = make_teacher('bob')
        self.own_subject = make_subject('CS101', teacher=self.teacher)
        self.other_subject = make_subject('CS999', teacher=make_teacher('eve'))
        self.client.force_login(self.teacher.user)

    def form_data(self, subject, total_marks=100):
        return {
            'subject': subject.id,
            'title': 'Lab 1',
            'description': 'Build a calculator',
            'due_date': (timezone.now() + timezone.timedelta(days=3)).strftime('%Y-%m-%dT%H:%M'),
            'total_marks': total_marks,
            'status': 'published',
        }

    def test_form_only_offers_the_teachers_own_subjects(self):
        response = self.client.get(reverse('create_assignment'))
        subjects = list(response.context['form'].fields['subject'].queryset)
        self.assertEqual(subjects, [self.own_subject])

    def test_teacher_can_create_assignment_for_own_subject(self):
        response = self.client.post(reverse('create_assignment'), self.form_data(self.own_subject))
        self.assertRedirects(response, reverse('teacher_dashboard'))
        assignment = Assignment.objects.get()
        self.assertEqual(assignment.teacher, self.teacher)

    def test_crafted_post_for_another_teachers_subject_is_rejected(self):
        response = self.client.post(reverse('create_assignment'), self.form_data(self.other_subject))
        self.assertEqual(response.status_code, 200)
        self.assertIn('subject', response.context['form'].errors)
        self.assertFalse(Assignment.objects.exists())

    def test_total_marks_must_be_positive(self):
        response = self.client.post(reverse('create_assignment'), self.form_data(self.own_subject, total_marks=0))
        self.assertIn('total_marks', response.context['form'].errors)
        self.assertFalse(Assignment.objects.exists())


class SalaryTests(TestCase):
    def test_net_amount_includes_bonus_and_deduction(self):
        salary = Salary.objects.create(
            teacher=make_teacher(),
            month=date(2026, 1, 1),
            amount=Decimal('5000'),
            bonus=Decimal('500'),
            deduction=Decimal('200'),
        )
        self.assertEqual(salary.net_amount, Decimal('5300'))

    def test_teacher_only_sees_own_salary_records(self):
        bob = make_teacher('bob')
        eve = make_teacher('eve')
        Salary.objects.create(teacher=bob, month=date(2026, 1, 1), amount=Decimal('1111'))
        Salary.objects.create(teacher=eve, month=date(2026, 1, 1), amount=Decimal('9999'))
        self.client.force_login(bob.user)
        response = self.client.get(reverse('teacher_salary'))
        self.assertEqual(list(response.context['salaries'].values_list('teacher', flat=True)), [bob.id])


class SubjectStudentsTests(TestCase):
    def setUp(self):
        self.teacher = make_teacher('bob')
        self.subject = make_subject('CS101', teacher=self.teacher)
        self.client.force_login(self.teacher.user)

    def test_teacher_can_view_students_in_own_subject(self):
        student = make_student('alice')
        enroll(student, self.subject)
        response = self.client.get(reverse('view_subject_students', args=[self.subject.id]))
        self.assertContains(response, student.student_id)

    def test_teacher_cannot_view_another_teachers_subject(self):
        other = make_subject('CS999', teacher=make_teacher('eve'))
        response = self.client.get(reverse('view_subject_students', args=[other.id]))
        self.assertRedirects(response, reverse('teacher_dashboard'))

    def test_missing_subject_redirects_with_message(self):
        response = self.client.get(reverse('view_subject_students', args=[9999]))
        self.assertRedirects(response, reverse('teacher_dashboard'))
