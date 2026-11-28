import unittest

from config import Config

Config.SQLALCHEMY_DATABASE_URI = 'sqlite://'

from app import create_app, db
from app.models import User, UserFeedback


class FeedbackRoutesTestCase(unittest.TestCase):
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
        self.users = {}
        for role in ('staff', 'manager', 'admin', 'ngo', 'volunteer'):
            user = User(
                username='feedback-{}'.format(role),
                email='feedback-{}@example.org'.format(role),
                role=role,
            )
            user.set_password('Strongpass1')
            db.session.add(user)
            self.users[role] = user
        db.session.commit()

    def tearDown(self):
        self.client.get('/auth/logout')
        db.session.remove()

    def login(self, role):
        self.client.get('/auth/logout')
        return self.client.post('/auth/login', data={
            'email': self.users[role].email,
            'password': 'Strongpass1',
        })

    def submit_message(self, kind='feedback', rating='', subject='A helpful note'):
        return self.client.post('/feedback', data={
            'kind': kind,
            'subject': subject,
            'rating': rating,
            'message': 'This is a detailed message for the kitchen team.',
        })

    def test_all_roles_can_open_safety_guidance_and_send_feedback(self):
        for role in self.users:
            with self.subTest(role=role):
                self.login(role)
                safety = self.client.get('/food-safety')
                self.assertEqual(safety.status_code, 200)
                self.assertIn(b'Keep food safe from delivery to serving.', safety.data)

                form_page = self.client.get('/feedback')
                self.assertEqual(form_page.status_code, 200)
                self.assertIn(b'Feedback &amp; Complaints', form_page.data)
                self.assertNotIn(b'Home &amp; Motto', form_page.data)

                response = self.submit_message(subject='Note from {}'.format(role))
                self.assertEqual(response.status_code, 302)

        self.assertEqual(UserFeedback.query.count(), len(self.users))
        landing = self.client.get('/auth/logout')
        self.assertEqual(landing.status_code, 302)
        homepage = self.client.get('/')
        self.assertIn(b'About &amp; Motto', homepage.data)

    def test_reviews_require_rating_and_submissions_are_private(self):
        self.login('staff')
        response = self.submit_message(kind='review', rating='')
        self.assertEqual(response.status_code, 200)
        self.assertEqual(UserFeedback.query.count(), 0)
        self.assertIn(b'Choose a rating to submit a review.', response.data)

        response = self.submit_message(kind='review', rating='5')
        self.assertEqual(response.status_code, 302)
        entry = UserFeedback.query.one()
        self.assertEqual(entry.rating, 5)

        self.login('ngo')
        private_page = self.client.get('/feedback')
        self.assertNotIn(b'A helpful note', private_page.data)
        self.assertNotIn(b'This is a detailed message', private_page.data)

    def test_admin_can_review_and_respond_but_other_roles_cannot(self):
        self.login('staff')
        self.assertEqual(self.submit_message().status_code, 302)
        entry = UserFeedback.query.one()

        self.login('manager')
        self.assertEqual(self.client.get('/feedback/review').status_code, 403)
        self.assertEqual(
            self.client.post('/feedback/{}/review'.format(entry.id), data={
                'status': 'resolved',
                'staff_response': 'Not permitted',
            }).status_code,
            403,
        )

        self.login('admin')
        queue = self.client.get('/feedback/review')
        self.assertEqual(queue.status_code, 200)
        self.assertIn(b'A helpful note', queue.data)
        response = self.client.post('/feedback/{}/review'.format(entry.id), data={
            'status': 'in_review',
            'staff_response': 'We are checking this with the kitchen team.',
        })
        self.assertEqual(response.status_code, 302)
        self.assertEqual(entry.status, 'in_review')
        self.assertEqual(entry.staff_response, 'We are checking this with the kitchen team.')

        self.login('staff')
        user_page = self.client.get('/feedback')
        self.assertIn(b'We are checking this with the kitchen team.', user_page.data)


if __name__ == '__main__':
    unittest.main()
