from django.test import TestCase
from django.urls import reverse

from apps.accounts.testing import make_management, make_student, make_subject, make_teacher


class ManagementPagesTests(TestCase):
    def setUp(self):
        make_student('alice', student_id='S-1001', first_name='Alice')
        make_student('dan', student_id='S-1002', first_name='Dan')
        make_subject(teacher=make_teacher('bob'))
        self.client.force_login(make_management('carol'))

    def test_dashboard_shows_school_totals(self):
        response = self.client.get(reverse('management_dashboard'))
        self.assertEqual(response.context['total_students'], 2)
        self.assertEqual(response.context['total_teachers'], 1)
        self.assertEqual(response.context['total_subjects'], 1)

    def test_student_search_by_name_and_id(self):
        for query, expected in [('Alice', {'S-1001'}), ('S-1002', {'S-1002'}), ('', {'S-1001', 'S-1002'})]:
            with self.subTest(query=query):
                response = self.client.get(reverse('manage_students'), {'search': query})
                found = {student.student_id for student in response.context['students']}
                self.assertEqual(found, expected)

    def test_teacher_list_page_loads(self):
        response = self.client.get(reverse('manage_teachers'))
        self.assertEqual(len(response.context['teachers']), 1)
