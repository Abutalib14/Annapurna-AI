import unittest

from config import Config

Config.SQLALCHEMY_DATABASE_URI = 'sqlite://'

from app import create_app, db
from app.models import User


class AuthRoutesTestCase(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = create_app()
        cls.app.config.update(TESTING=True, WTF_CSRF_ENABLED=False)
        cls.app_context = cls.app.app_context()
        cls.app_context.push()
        db.create_all()

    @classmethod
    def tearDownClass(cls):
        db.session.remove()
        db.drop_all()
        cls.app_context.pop()

    def setUp(self):
        db.drop_all()
        db.create_all()
        self.client = self.app.test_client()

    def tearDown(self):
        self.client.get('/auth/logout')
        db.session.remove()

    def test_public_registration_supports_staff_and_ngo_roles(self):
        for role in ('staff', 'ngo', 'volunteer'):
            with self.subTest(role=role):
                email = 'test-{}@example.org'.format(role)
                response = self.client.post('/auth/register', data={
                    'role': role,
                    'username': 'test-{}'.format(role),
                    'email': email,
                    'password': 'Strongpass1',
                    'confirm_password': 'Strongpass1',
                })

                self.assertEqual(response.status_code, 302)
                self.assertIsNotNone(User.query.filter_by(email=email, role=role).first())

                response = self.client.post('/auth/login', data={
                    'role': role,
                    'email': email,
                    'password': 'Strongpass1',
                })
                self.assertEqual(response.status_code, 302)
                if role == 'volunteer':
                    self.assertTrue(response.headers['Location'].endswith('/volunteer'))
                    self.assertEqual(self.client.get('/volunteer').status_code, 200)
                    self.assertEqual(self.client.get('/dashboard').status_code, 403)
                else:
                    self.assertTrue(response.headers['Location'].endswith('/dashboard'))
                    self.assertEqual(self.client.get('/dashboard').status_code, 200)
                self.client.get('/auth/logout')

    def test_public_registration_cannot_assign_management_roles(self):
        for role in ('manager', 'admin'):
            with self.subTest(role=role):
                response = self.client.post('/auth/register', data={
                    'role': role,
                    'username': 'untrusted-{}'.format(role),
                    'email': 'untrusted-{}@example.org'.format(role),
                    'password': 'Strongpass1',
                    'confirm_password': 'Strongpass1',
                })
                self.assertEqual(response.status_code, 200)
                self.assertIsNone(User.query.filter_by(role=role).first())

    def test_auth_pages_render_and_invalid_registration_does_not_create_user(self):
        self.assertEqual(self.client.get('/auth/login').status_code, 200)
        self.assertEqual(self.client.get('/auth/register?role=ngo').status_code, 200)
        volunteer_registration = self.client.get('/auth/register?role=volunteer')
        self.assertEqual(volunteer_registration.status_code, 200)
        self.assertIn(b'/auth/login?role=volunteer', volunteer_registration.data)
        volunteer_login = self.client.get('/auth/login?role=volunteer')
        self.assertIn(b'/auth/register?role=volunteer', volunteer_login.data)

        response = self.client.post('/auth/register', data={
            'role': 'ngo',
            'username': 'test-ngo',
            'email': 'test-ngo@example.org',
            'password': 'Strongpass1',
            'confirm_password': 'Differentpass1',
        })

        self.assertEqual(response.status_code, 200)
        self.assertIsNone(User.query.filter_by(email='test-ngo@example.org').first())

    def test_signed_in_user_is_redirected_from_public_landing_to_dashboard(self):
        user = User(username='staff-user', email='staff@example.org', role='staff')
        user.set_password('Strongpass1')
        db.session.add(user)
        db.session.commit()

        response = self.client.post('/auth/login', data={
            'email': 'staff@example.org',
            'password': 'Strongpass1',
        })
        self.assertTrue(response.headers['Location'].endswith('/dashboard'))

        for path in ('/', '/home'):
            with self.subTest(path=path):
                response = self.client.get(path)
                self.assertEqual(response.status_code, 302)
                self.assertTrue(response.headers['Location'].endswith('/dashboard'))

    def test_volunteer_is_redirected_to_volunteer_hub(self):
        user = User(username='volunteer-user', email='volunteer@example.org', role='volunteer')
        user.set_password('Strongpass1')
        db.session.add(user)
        db.session.commit()

        response = self.client.post('/auth/login', data={
            'email': 'volunteer@example.org',
            'password': 'Strongpass1',
        })
        self.assertEqual(response.status_code, 302)
        self.assertTrue(response.headers['Location'].endswith('/volunteer'))

        for path in ('/', '/home'):
            with self.subTest(path=path):
                response = self.client.get(path)
                self.assertEqual(response.status_code, 302)
                self.assertTrue(response.headers['Location'].endswith('/volunteer'))


if __name__ == '__main__':
    unittest.main()
