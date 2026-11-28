import unittest

from config import Config

Config.SQLALCHEMY_DATABASE_URI = 'sqlite://'

from app import create_app, db
from app.models import FoodItem, Inventory, Sale, User, Waste


class InventoryRoutesTestCase(unittest.TestCase):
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
        user = User(username='inventory-test', email='inventory-test@example.org', role='admin')
        user.set_password('Strongpass1')
        db.session.add(user)
        db.session.commit()
        self.client.post('/auth/login', data={
            'email': user.email,
            'password': 'Strongpass1',
        })

    def tearDown(self):
        self.client.get('/auth/logout')
        db.session.remove()

    def test_food_item_delete_preserves_linked_records_and_deletes_unused_item(self):
        items = [
            FoodItem(name='Stocked item', category='Grains', unit='kg', unit_price=10),
            FoodItem(name='Sold item', category='Grains', unit='kg', unit_price=10),
            FoodItem(name='Wasted item', category='Grains', unit='kg', unit_price=10),
            FoodItem(name='Unused item', category='Grains', unit='kg', unit_price=10),
        ]
        db.session.add_all(items)
        db.session.commit()
        db.session.add_all([
            Inventory(food_item_id=items[0].id, quantity=5),
            Sale(food_item_id=items[1].id, quantity=1, unit_price=10, total_price=10),
            Waste(food_item_id=items[2].id, quantity=1, reason='Expired'),
        ])
        db.session.commit()

        for item in items[:3]:
            with self.subTest(item=item.name):
                response = self.client.post('/inventory/food-items/delete/{}'.format(item.id))

                self.assertEqual(response.status_code, 302)
                self.assertIsNotNone(db.session.get(FoodItem, item.id))

        response = self.client.post('/inventory/food-items/delete/{}'.format(items[3].id))

        self.assertEqual(response.status_code, 302)
        self.assertIsNone(db.session.get(FoodItem, items[3].id))

    def test_inventory_form_accepts_prefilled_stock_recommendations(self):
        first_item = FoodItem(name='First stock item', category='Grains', unit='kg', unit_price=10)
        suggested_item = FoodItem(name='Suggested stock item', category='Grains', unit='kg', unit_price=10)
        db.session.add_all((first_item, suggested_item))
        db.session.commit()

        response = self.client.get(
            '/inventory/add?food_item_id={}&quantity=12.5'.format(suggested_item.id),
        )

        self.assertEqual(response.status_code, 200)
        self.assertRegex(
            response.data,
            rb'<option[^>]*selected[^>]*value="%d"' % suggested_item.id,
        )
        self.assertIn(b'value="12.5"', response.data)
        self.assertIn(b'Suggested quantity prefilled from the 30-day sales estimate.', response.data)
        self.assertEqual(self.client.get('/inventory/add?quantity=NaN').status_code, 400)


if __name__ == '__main__':
    unittest.main()
