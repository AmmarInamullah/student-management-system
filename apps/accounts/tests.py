from io import StringIO

from django.core.management import CommandError, call_command
from django.test import TestCase
from django.urls import reverse

from apps.accounts.testing import (
    DEFAULT_PASSWORD,
    make_assignment,
    make_management,
    make_student,
    make_subject,
    make_teacher,
    make_user,
)

STUDENT_PAGES = ['student_dashboard', 'student_grades', 'student_attendance']
TEACHER_PAGES = ['teacher_dashboard', 'create_assignment', 'upload_grades', 'teacher_salary']
MANAGEMENT_PAGES = ['management_dashboard', 'manage_students', 'manage_teachers']


class LoginTests(TestCase):
    def setUp(self):
        self.student = make_student('alice')
        self.teacher = make_teacher('bob')
        self.manager = make_management('carol')

    def login(self, username, password=DEFAULT_PASSWORD):
        return self.client.post(reverse('login'), {'username': username, 'password': password})

    def test_each_role_lands_on_its_own_dashboard(self):
        cases = [
            ('alice', 'student_dashboard'),
            ('bob', 'teacher_dashboard'),
            ('carol', 'management_dashboard'),
        ]
        for username, dashboard in cases:
            with self.subTest(username=username):
                response = self.login(username)
                self.assertRedirects(response, reverse(dashboard))
                self.client.logout()

    def test_wrong_password_does_not_log_in(self):
        response = self.login('alice', password='wrong-password')
        self.assertRedirects(response, reverse('login'))
        self.assertNotIn('_auth_user_id', self.client.session)

    def test_logout_ends_the_session(self):
        self.login('alice')
        response = self.client.get(reverse('logout'))
        self.assertRedirects(response, reverse('login'))
        self.assertNotIn('_auth_user_id', self.client.session)

    def test_site_root_redirects_to_login(self):
        response = self.client.get('/')
        self.assertRedirects(response, reverse('login'))

    def test_logged_in_user_visiting_login_goes_to_dashboard(self):
        self.client.force_login(self.student.user)
        response = self.client.get(reverse('login'))
        self.assertRedirects(response, reverse('dashboard_redirect'), target_status_code=302)


class AccessControlTests(TestCase):
    """Every protected page refuses logged-out visitors and users with the wrong role."""

    def setUp(self):
        self.student = make_student('alice')
        self.teacher = make_teacher('bob')
        self.manager = make_management('carol')

    def assert_denied(self, url_names):
        for name in url_names:
            with self.subTest(page=name):
                response = self.client.get(reverse(name))
                self.assertRedirects(response, reverse('dashboard_redirect'), target_status_code=302)

    def test_logged_out_visitors_are_sent_to_login(self):
        for name in STUDENT_PAGES + TEACHER_PAGES + MANAGEMENT_PAGES:
            with self.subTest(page=name):
                url = reverse(name)
                response = self.client.get(url)
                self.assertRedirects(response, f"{reverse('login')}?next={url}")

    def test_student_cannot_open_teacher_or_management_pages(self):
        self.client.force_login(self.student.user)
        self.assert_denied(TEACHER_PAGES + MANAGEMENT_PAGES)

    def test_teacher_cannot_open_student_or_management_pages(self):
        self.client.force_login(self.teacher.user)
        self.assert_denied(STUDENT_PAGES + MANAGEMENT_PAGES)

    def test_management_cannot_open_student_or_teacher_pages(self):
        self.client.force_login(self.manager)
        self.assert_denied(STUDENT_PAGES + TEACHER_PAGES)

    def test_student_cannot_upload_grades_for_an_assignment(self):
        subject = make_subject(teacher=self.teacher)
        assignment = make_assignment(self.teacher, subject)
        self.client.force_login(self.student.user)
        response = self.client.post(reverse('upload_grades', args=[assignment.id]), {})
        self.assertRedirects(response, reverse('dashboard_redirect'), target_status_code=302)

    def test_each_role_can_open_its_own_pages(self):
        for user, pages in [
            (self.student.user, STUDENT_PAGES),
            (self.teacher.user, TEACHER_PAGES),
            (self.manager, MANAGEMENT_PAGES),
        ]:
            self.client.force_login(user)
            for name in pages:
                with self.subTest(user=user.username, page=name):
                    self.assertEqual(self.client.get(reverse(name)).status_code, 200)


class MissingProfileTests(TestCase):
    def test_teacher_account_without_profile_is_logged_out_not_looped(self):
        user = make_user('no_profile', 'teacher')
        self.client.force_login(user)
        response = self.client.get(reverse('teacher_dashboard'))
        self.assertRedirects(response, reverse('login'))
        self.assertNotIn('_auth_user_id', self.client.session)

    def test_student_account_without_profile_is_logged_out_not_looped(self):
        user = make_user('no_profile', 'student')
        self.client.force_login(user)
        response = self.client.get(reverse('student_grades'))
        self.assertRedirects(response, reverse('login'))


class SeedDemoTests(TestCase):
    def test_demo_data_lets_every_role_log_in(self):
        call_command('seed_demo', stdout=StringIO())
        for username, dashboard in [('admin', 'management_dashboard'),
                                    ('teacher', 'teacher_dashboard'),
                                    ('student', 'student_dashboard')]:
            with self.subTest(username=username):
                response = self.client.post(reverse('login'),
                                            {'username': username, 'password': 'demo-pass-2026'})
                self.assertRedirects(response, reverse(dashboard))
                self.assertEqual(self.client.get(reverse(dashboard)).status_code, 200)
                self.client.logout()

    def test_demo_admin_can_open_django_admin(self):
        call_command('seed_demo', stdout=StringIO())
        self.client.login(username='admin', password='demo-pass-2026')
        self.assertEqual(self.client.get('/admin/').status_code, 200)

    def test_running_twice_is_refused(self):
        call_command('seed_demo', stdout=StringIO())
        with self.assertRaises(CommandError):
            call_command('seed_demo', stdout=StringIO())
