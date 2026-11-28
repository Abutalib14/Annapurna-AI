import unittest
from datetime import date, timedelta

from config import Config

Config.SQLALCHEMY_DATABASE_URI = 'sqlite://'

from app import create_app, db
from app.meals.services import build_historical_insights, calculate_recommended_prep_qty
from app.models import (
    AuditLog,
    FoodItem,
    MealPlan,
    MealWasteOutcome,
    Sale,
    SurplusBatch,
    SystemSettings,
    User,
    Waste,
    utc_now,
)


class MealRoutesTestCase(unittest.TestCase):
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
                username='meal-{}'.format(role),
                email='meal-{}@example.org'.format(role),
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

    def create_plan(self, meal_date='2026-12-01', headcount=100, buffer=5):
        data = {
            'meal_date': meal_date,
            'meal_slot': 'lunch',
            'day_type': 'normal',
            'expected_headcount': str(headcount),
            'buffer_percent': str(buffer),
            'notes': 'Planning test',
        }
        preview = self.client.post('/meals/plans/new', data=data)
        self.assertEqual(preview.status_code, 200)
        self.assertIn(b'Review Before Saving', preview.data)
        data['confirm_plan'] = '1'
        created = self.client.post('/meals/plans/new', data=data)
        self.assertEqual(created.status_code, 200)
        return MealPlan.query.filter_by(meal_date=date.fromisoformat(meal_date), meal_slot='lunch').one()

    def record_consumption(self, plan, prepared=105, attendance=82, consumed=82, remaining=23, demand=82):
        return self.client.post('/meals/plans/{}/consumption'.format(plan.id), data={
            'actual_prepared_qty': str(prepared),
            'actual_attendance': str(attendance),
            'actual_meals_consumed': str(consumed),
            'remaining_meals': str(remaining),
            'actual_demand': str(demand),
        })

    def create_batch(self, plan, quantity=15):
        return self.client.post('/meals/plans/{}/surplus'.format(plan.id), data={
            'quantity': str(quantity),
            'food_category': 'Vegetarian lunch',
            'prepared_at': utc_now().strftime('%Y-%m-%dT%H:%M'),
            'storage_condition': 'Hot holding; temperature checked',
            'food_safety_confirmed': 'y',
            'food_safety_notes': 'Holding condition checked before pickup.',
        })

    def test_recommendation_calculation_and_validation(self):
        self.assertEqual(calculate_recommended_prep_qty(100, 5, 50), 105)
        self.assertEqual(calculate_recommended_prep_qty(1, 0, 50), 1)
        for headcount, buffer, maximum in ((0, 5, 50), (-1, 5, 50), (100, -1, 50), (100, 51, 50)):
            with self.subTest(headcount=headcount, buffer=buffer):
                with self.assertRaises(ValueError):
                    calculate_recommended_prep_qty(headcount, buffer, maximum)

    def test_plan_is_previewed_before_saving_and_duplicate_slots_are_rejected(self):
        self.login('staff')
        plan = self.create_plan()
        self.assertEqual(plan.recommended_prep_qty, 105)
        self.assertEqual(plan.approved_prep_qty, 105)
        self.assertEqual(plan.buffer_percent, 5)

        duplicate = self.client.post('/meals/plans/new', data={
            'meal_date': '2026-12-01',
            'meal_slot': 'lunch',
            'day_type': 'normal',
            'expected_headcount': '100',
            'buffer_percent': '5',
        })
        self.assertEqual(duplicate.status_code, 200)
        self.assertEqual(MealPlan.query.count(), 1)

    def test_staff_cannot_override_and_manager_override_is_audited(self):
        self.login('staff')
        plan = self.create_plan()
        denied = self.client.post('/meals/plans/{}/override'.format(plan.id), data={
            'approved_prep_qty': '110',
            'reason': 'Expected attendance increase',
        })
        self.assertEqual(denied.status_code, 403)
        self.assertEqual(plan.approved_prep_qty, 105)

        self.login('manager')
        missing_reason = self.client.post('/meals/plans/{}/override'.format(plan.id), data={
            'approved_prep_qty': '110',
        })
        self.assertEqual(missing_reason.status_code, 302)
        self.assertEqual(plan.approved_prep_qty, 105)

        updated = self.client.post('/meals/plans/{}/override'.format(plan.id), data={
            'approved_prep_qty': '110',
            'reason': 'Expected headcount increased',
        })
        self.assertEqual(updated.status_code, 302)
        self.assertEqual(plan.recommended_prep_qty, 105)
        self.assertEqual(plan.approved_prep_qty, 110)
        self.assertEqual(plan.approved_by_id, self.users['manager'].id)
        audit = AuditLog.query.filter_by(action='preparation_overridden').one()
        self.assertEqual(audit.reason, 'Expected headcount increased')

    def test_donation_lifecycle_counts_only_verified_pickup(self):
        self.login('staff')
        plan = self.create_plan()
        self.record_consumption(plan)
        self.assertIsNotNone(plan.consumption_recorded_at)
        self.assertEqual(plan.surplus, 23)

        self.create_batch(plan, quantity=15)
        batch = SurplusBatch.query.one()
        self.assertEqual(batch.status, 'pending')
        self.assertTrue(batch.food_safety_confirmed)
        self.assertEqual(batch.pickup_deadline - batch.created_at, timedelta(minutes=90))

        self.login('ngo')
        accepted = self.client.post('/donations/{}/accept'.format(batch.id), data={'submit': 'Confirm'})
        self.assertEqual(accepted.status_code, 302)
        db.session.refresh(batch)
        self.assertEqual(batch.status, 'accepted')
        self.assertEqual(batch.accepted_by_id, self.users['ngo'].id)

        self.login('staff')
        picked_up = self.client.post('/donations/{}/pickup'.format(batch.id), data={'submit': 'Confirm'})
        self.assertEqual(picked_up.status_code, 302)
        db.session.refresh(batch)
        self.assertEqual(batch.status, 'picked_up')
        self.assertIsNotNone(batch.picked_up_at)

        duplicate_pickup = self.client.post('/donations/{}/pickup'.format(batch.id), data={'submit': 'Confirm'})
        self.assertEqual(duplicate_pickup.status_code, 302)
        db.session.refresh(batch)
        self.assertEqual(batch.status, 'picked_up')
        self.assertEqual(self.client.get('/dashboard').status_code, 200)

    def test_volunteer_hub_accepts_pickups_and_blocks_kitchen_operations(self):
        self.login('staff')
        plan = self.create_plan()
        self.record_consumption(plan)
        self.create_batch(plan)
        batch = SurplusBatch.query.one()

        self.login('volunteer')
        hub = self.client.get('/volunteer')
        self.assertEqual(hub.status_code, 200)
        self.assertIn(b'Available pickups', hub.data)
        self.assertIn(b'Vegetarian lunch', hub.data)

        accepted = self.client.post(
            '/donations/{}/accept'.format(batch.id),
            data={'submit': 'Confirm'},
        )
        self.assertEqual(accepted.status_code, 302)
        db.session.refresh(batch)
        self.assertEqual(batch.status, 'accepted')
        self.assertEqual(batch.accepted_by_id, self.users['volunteer'].id)
        self.assertEqual(self.client.get('/volunteer').status_code, 200)

        self.assertEqual(self.client.get('/inventory/').status_code, 403)
        self.assertEqual(self.client.get('/dashboard').status_code, 403)
        self.assertEqual(
            self.client.post('/donations/{}/pickup'.format(batch.id), data={'submit': 'Confirm'}).status_code,
            403,
        )

    def test_expired_batches_cannot_be_accepted_or_picked_up_and_are_not_donated(self):
        self.login('staff')
        plan = self.create_plan()
        self.record_consumption(plan)
        self.create_batch(plan)
        batch = SurplusBatch.query.one()
        batch.pickup_deadline = utc_now() - timedelta(seconds=1)
        db.session.commit()

        self.login('ngo')
        self.client.get('/donations')
        db.session.refresh(batch)
        self.assertEqual(batch.status, 'expired')
        self.client.post('/donations/{}/accept'.format(batch.id), data={'submit': 'Confirm'})
        db.session.refresh(batch)
        self.assertEqual(batch.status, 'expired')

        self.login('staff')
        self.client.post('/donations/{}/pickup'.format(batch.id), data={'submit': 'Confirm'})
        db.session.refresh(batch)
        self.assertEqual(batch.status, 'expired')
        self.assertEqual(batch.picked_up_at, None)

        compost = self.client.post(
            '/meals/plans/{}/outcomes?batch_id={}'.format(plan.id, batch.id),
            data={
                'quantity': '15',
                'outcome': 'composted',
                'reason': 'late_ngo_pickup',
                'notes': 'Batch expired before collection.',
            },
        )
        self.assertEqual(compost.status_code, 302)
        self.assertEqual(MealWasteOutcome.query.one().outcome, 'composted')
        self.assertEqual(SurplusBatch.query.filter_by(status='picked_up').count(), 0)

    def test_below_threshold_surplus_cannot_be_donated_and_zero_headcount_is_invalid(self):
        self.login('staff')
        plan = self.create_plan(meal_date='2026-12-02')
        self.record_consumption(
            plan,
            prepared=105,
            attendance=100,
            consumed=100,
            remaining=5,
            demand=100,
        )
        rejected = self.create_batch(plan, quantity=5)
        self.assertEqual(rejected.status_code, 302)
        self.assertEqual(SurplusBatch.query.count(), 0)

        invalid = self.client.post('/meals/plans/new', data={
            'meal_date': '2026-12-03',
            'meal_slot': 'lunch',
            'day_type': 'normal',
            'expected_headcount': '0',
            'buffer_percent': '5',
        })
        self.assertEqual(invalid.status_code, 200)
        self.assertEqual(MealPlan.query.filter_by(meal_date=date(2026, 12, 3)).count(), 0)

    def test_settings_are_manager_only_logged_and_snapshotted(self):
        self.login('staff')
        self.assertEqual(self.client.get('/meals/settings').status_code, 403)

        self.login('manager')
        response = self.client.post('/meals/settings', data={
            'default_buffer_percent': '8',
            'surplus_threshold': '20',
            'pickup_window_minutes': '60',
            'backup_alert_minutes': '10',
            'maximum_buffer_percent': '40',
            'historical_min_sample_size': '3',
        })
        self.assertEqual(response.status_code, 302)
        settings = db.session.get(SystemSettings, 1)
        self.assertEqual(settings.default_buffer_percent, 8)
        self.assertEqual(settings.surplus_threshold, 20)
        self.assertEqual(AuditLog.query.filter_by(action='settings_updated').count(), 1)

        plan = self.create_plan(meal_date='2026-12-04', buffer=8)
        self.assertEqual(plan.surplus_threshold_snapshot, 20)
        self.assertEqual(plan.pickup_window_snapshot, 60)
        self.assertEqual(plan.backup_alert_snapshot, 10)

    def test_only_admin_can_assign_manager_access_and_role_changes_are_audited(self):
        self.login('staff')
        self.assertEqual(self.client.get('/meals/users').status_code, 403)

        self.login('admin')
        self.assertEqual(self.client.get('/meals/users').status_code, 200)
        changed = self.client.post(
            '/meals/users/{}/role'.format(self.users['staff'].id),
            data={'role': 'manager', 'reason': 'Trusted mess supervisor'},
        )
        self.assertEqual(changed.status_code, 302)
        self.assertEqual(db.session.get(User, self.users['staff'].id).role, 'manager')
        role_audit = AuditLog.query.filter_by(action='user_role_updated').one()
        self.assertEqual(role_audit.actor_id, self.users['admin'].id)
        self.assertEqual(role_audit.reason, 'Trusted mess supervisor')

        self.login('manager')
        denied = self.client.post(
            '/meals/users/{}/role'.format(self.users['ngo'].id),
            data={'role': 'admin', 'reason': 'Privilege escalation attempt'},
        )
        self.assertEqual(denied.status_code, 403)
        self.assertEqual(db.session.get(User, self.users['ngo'].id).role, 'ngo')

    def test_historical_surplus_rule_requires_and_reports_three_completed_records(self):
        for day in (1, 2, 3):
            db.session.add(MealPlan(
                meal_date=date(2026, 1, day),
                meal_slot='lunch',
                day_type='normal',
                expected_headcount=100,
                buffer_percent=5,
                recommended_prep_qty=105,
                approved_prep_qty=105,
                actual_prepared_qty=105,
                actual_attendance=80,
                actual_meals_consumed=80,
                remaining_meals=25,
                actual_demand=80,
                surplus_threshold_snapshot=15,
                pickup_window_snapshot=90,
                backup_alert_snapshot=15,
                historical_min_sample_snapshot=3,
                created_by_id=self.users['staff'].id,
                consumption_recorded_at=utc_now(),
            ))
        db.session.commit()

        insights = build_historical_insights('lunch', 'normal', 100, 3)
        self.assertEqual(len(insights), 1)
        self.assertEqual(insights[0]['evidence_count'], 3)
        self.assertEqual(insights[0]['sample_size'], 3)

        self.assertEqual(build_historical_insights('dinner', 'normal', 100, 3), [])

    def test_primary_meal_pages_render_for_an_authorized_user(self):
        self.login('manager')
        plan = self.create_plan(meal_date='2026-12-05')
        paths = [
            '/meals',
            '/meals/plans/{}'.format(plan.id),
            '/meals/plans/{}/consumption'.format(plan.id),
            '/meals/plans/{}/outcomes'.format(plan.id),
            '/meals/outcomes',
            '/donations',
            '/meals/insights',
            '/meals/settings',
            '/meals/audit',
            '/dashboard',
        ]
        for path in paths:
            with self.subTest(path=path):
                self.assertEqual(self.client.get(path).status_code, 200)
        dashboard = self.client.get('/dashboard')
        self.assertNotIn(b'Administrator workspace', dashboard.data)
        self.assertNotIn(b'30-day stocking outlook', dashboard.data)

    def test_dashboard_date_range_filters_sales_waste_and_recent_sales(self):
        self.login('admin')
        recent_item = FoodItem(
            name='Recent dashboard grain',
            category='Grains',
            unit='kg',
            unit_price=12.5,
            minimum_stock=0,
        )
        old_item = FoodItem(
            name='Older dashboard grain',
            category='Grains',
            unit='kg',
            unit_price=80,
            minimum_stock=0,
        )
        db.session.add_all((recent_item, old_item))
        db.session.flush()
        now = utc_now()
        db.session.add_all((
            Sale(
                food_item_id=recent_item.id,
                quantity=2,
                unit_price=12.5,
                total_price=25,
                sale_date=now,
            ),
            Sale(
                food_item_id=old_item.id,
                quantity=1,
                unit_price=80,
                total_price=80,
                sale_date=now - timedelta(days=15),
            ),
            Waste(food_item_id=recent_item.id, quantity=2.5, reason='Expired', waste_date=now),
            Waste(food_item_id=old_item.id, quantity=9, reason='Other', waste_date=now - timedelta(days=15)),
        ))
        db.session.commit()

        response = self.client.get('/dashboard?range=7d')
        self.assertEqual(response.status_code, 200)
        self.assertIn(b'25.00', response.data)
        self.assertIn(b'2.50 kg', response.data)
        self.assertIn(b'Recent dashboard grain', response.data)
        self.assertIn(b'data: [25.0]', response.data)
        self.assertIn(b'data: [2.5, 0.0, 0.0, 0.0, 0.0]', response.data)
        self.assertIn(b'Administrator workspace', response.data)
        recent_sales_table = response.data.split(b'Recent Sales Transactions', 1)[1].split(
            b'Low Stock Thresholds',
            1,
        )[0]
        self.assertIn(b'Recent dashboard grain', recent_sales_table)
        self.assertNotIn(b'Older dashboard grain', recent_sales_table)

    def test_dashboard_date_presets_and_custom_range_validation(self):
        self.login('admin')
        for date_range in ('today', '7d', '30d', '90d', 'month'):
            with self.subTest(date_range=date_range):
                self.assertEqual(
                    self.client.get('/dashboard?range={}'.format(date_range)).status_code,
                    200,
                )

        response = self.client.get(
            '/dashboard?range=custom&start_date=2026-12-02&end_date=2026-12-01',
        )
        self.assertEqual(response.status_code, 400)


if __name__ == '__main__':
    unittest.main()
