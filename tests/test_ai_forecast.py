import unittest
from datetime import date, datetime, time, timedelta

from config import Config

Config.SQLALCHEMY_DATABASE_URI = 'sqlite://'

from app import create_app, db
from app.ai.forecasting import build_stock_forecast
from app.models import FoodItem, Inventory, Sale, User


class StockForecastTestCase(unittest.TestCase):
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
        admin = User(username='forecast-admin', email='forecast-admin@example.org', role='admin')
        admin.set_password('Strongpass1')
        db.session.add(admin)
        db.session.commit()
        self.client.post('/auth/login', data={
            'email': admin.email,
            'password': 'Strongpass1',
        })

    def tearDown(self):
        self.client.get('/auth/logout')
        db.session.remove()

    def test_forecast_uses_recent_sales_and_minimum_stock_for_recommendations(self):
        today = date(2026, 11, 28)
        items = {
            'restock': FoodItem(
                name='Rice',
                category='Grains',
                unit='kg',
                unit_price=10,
                minimum_stock=5,
            ),
            'urgent': FoodItem(
                name='Beans',
                category='Legumes',
                unit='kg',
                unit_price=10,
                minimum_stock=10,
            ),
            'covered': FoodItem(
                name='Oil',
                category='Oil',
                unit='litre',
                unit_price=10,
                minimum_stock=5,
            ),
            'no_history': FoodItem(
                name='Spices',
                category='Spices',
                unit='kg',
                unit_price=10,
                minimum_stock=2,
            ),
        }
        db.session.add_all(items.values())
        db.session.flush()
        db.session.add_all((
            Inventory(food_item_id=items['restock'].id, quantity=8),
            Inventory(food_item_id=items['urgent'].id, quantity=2),
            Inventory(food_item_id=items['covered'].id, quantity=100),
            Inventory(food_item_id=items['no_history'].id, quantity=10),
            Sale(
                food_item_id=items['restock'].id,
                quantity=60,
                unit_price=10,
                total_price=600,
                sale_date=datetime.combine(today - timedelta(days=1), time(12)),
            ),
            Sale(
                food_item_id=items['covered'].id,
                quantity=30,
                unit_price=10,
                total_price=300,
                sale_date=datetime.combine(today - timedelta(days=1), time(12)),
            ),
            Sale(
                food_item_id=items['no_history'].id,
                quantity=900,
                unit_price=10,
                total_price=9000,
                sale_date=datetime.combine(today - timedelta(days=90), time(12)),
            ),
        ))
        db.session.commit()

        forecast = build_stock_forecast(as_of=today)
        by_name = {item['name']: item for item in forecast['items']}

        self.assertEqual(forecast['forecast_days'], 30)
        self.assertEqual(by_name['Rice']['forecast_demand'], 20)
        self.assertEqual(by_name['Rice']['recommended_order_quantity'], 17)
        self.assertEqual(by_name['Rice']['status'], 'restock')
        self.assertEqual(by_name['Beans']['recommended_order_quantity'], 8)
        self.assertEqual(by_name['Beans']['status'], 'urgent')
        self.assertEqual(by_name['Oil']['status'], 'covered')
        self.assertIsNone(by_name['Spices']['forecast_demand'])
        self.assertEqual(by_name['Spices']['status'], 'no_history')
        self.assertEqual(forecast['summary']['items_without_history'], 2)

    def test_forecast_page_and_api_show_actual_item_stock_actions(self):
        item = FoodItem(name='Lentils', category='Legumes', unit='kg', unit_price=10, minimum_stock=3)
        db.session.add(item)
        db.session.flush()
        db.session.add_all((
            Inventory(food_item_id=item.id, quantity=1),
            Sale(food_item_id=item.id, quantity=30, unit_price=10, total_price=300),
        ))
        db.session.commit()

        response = self.client.get('/ai/forecast')
        self.assertEqual(response.status_code, 200)
        self.assertIn(b'30-Day Stock Forecast', response.data)
        self.assertIn(b'Lentils', response.data)
        self.assertIn(b'Prepare stock entry', response.data)
        self.assertNotIn(b'Random Forest', response.data)

        dashboard = self.client.get('/dashboard')
        self.assertIn(b'30-day stocking outlook', dashboard.data)

        api_response = self.client.get('/ai/api/forecast-data')
        self.assertEqual(api_response.status_code, 200)
        payload = api_response.get_json()
        self.assertEqual(payload['forecast_days'], 30)
        self.assertEqual(payload['items'][0]['name'], 'Lentils')
        self.assertEqual(payload['items'][0]['recommended_order_quantity'], 12)


if __name__ == '__main__':
    unittest.main()
