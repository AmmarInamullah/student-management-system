from datetime import date

from django.test import TestCase
from django.urls import reverse

from apps.accounts.testing import enroll, make_student, make_subject, make_teacher
from apps.teachers.models import Attendance, Grade


class StudentRecordPrivacyTests(TestCase):
    """A student only ever sees their own grades and attendance."""

    def setUp(self):
        teacher = make_teacher()
        self.subject = make_subject(teacher=teacher)
        self.alice = make_student('alice')
        self.dan = make_student('dan')
        for student in (self.alice, self.dan):
            enroll(student, self.subject)
        Grade.objects.create(student=self.alice, subject=self.subject, exam_type='Quiz',
                             marks_obtained=80, total_marks=100, uploaded_by=teacher)
        Grade.objects.create(student=self.dan, subject=self.subject, exam_type='Quiz',
                             marks_obtained=30, total_marks=100, uploaded_by=teacher)
        Attendance.objects.create(student=self.alice, subject=self.subject, date=date(2026, 3, 1), is_present=True)
        Attendance.objects.create(student=self.dan, subject=self.subject, date=date(2026, 3, 1), is_present=False)
        self.client.force_login(self.alice.user)

    def test_grades_page_lists_only_own_grades(self):
        response = self.client.get(reverse('student_grades'))
        students = {grade.student_id for grade in response.context['grades']}
        self.assertEqual(students, {self.alice.id})

    def test_attendance_page_lists_only_own_records(self):
        response = self.client.get(reverse('student_attendance'))
        students = {record.student_id for record in response.context['attendance_records']}
        self.assertEqual(students, {self.alice.id})
        self.assertEqual(response.context['attendance_by_subject'][self.subject.name], {'total': 1, 'present': 1})

    def test_dashboard_shows_average_score_not_gpa(self):
        response = self.client.get(reverse('student_dashboard'))
        self.assertEqual(response.context['average_percentage'], 80)
        self.assertContains(response, 'Average Score')
        self.assertNotContains(response, 'GPA')
        self.assertEqual(response.context['attendance_rate'], 100)


class StudentDashboardEmptyStateTests(TestCase):
    def test_new_student_with_no_grades_sees_na(self):
        student = make_student('newbie')
        self.client.force_login(student.user)
        response = self.client.get(reverse('student_dashboard'))
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.context['average_percentage'], 'N/A')
