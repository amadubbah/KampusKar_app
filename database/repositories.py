"""
repositories.py
KampusKar - Repository classes (all the SQL the application runs)

Each repository looks after ONE part of the database. All SQL uses %s
placeholders, so values typed by users are never pasted into the SQL text
(this protects the database from SQL injection).

    Repository (abstract base class)
      |-- UserRepository        users, passengers, sign-in
      |-- DriverRepository      drivers, approvals, online status, vehicle assignment
      |-- VehicleRepository     vehicles, owners, approvals
      |-- CampusRepository      campuses, pickup points, routes, fare rates
      |-- RideRepository        booking, matching, status changes, shared rides
      |-- FeedbackRepository    ratings and complaints
      |-- FinanceRepository     payments, earnings, commission, expenses
      |-- ReportRepository      dashboard figures, KPIs, SMS outbox, audit log
      |-- PlaceRepository       map positions of typed addresses (saved after a map search)

Much of the business logic lives in the database itself (triggers, functions and
stored procedures), so the repositories mostly CALL procedures and read views.
"""

from abc import ABC, abstractmethod

from database.connection import DatabaseConnection


class Repository(ABC):

    # Class attributes that every subclass overrides
    TABLE = ""
    KEY = ""

    def __init__(self, db=None):
        self._db = db or DatabaseConnection.get_instance()      # protected

    @abstractmethod
    def fetch_all(self):
        """Return the main rows of this repository as a list of dictionaries."""

    # The same delete() works for every table because TABLE and KEY are overridden
    def delete(self, key_value):
        return self._db.execute(f"DELETE FROM {self.TABLE} WHERE {self.KEY} = %s", (key_value,))


# ----------------------------------------------------------------------
class UserRepository(Repository):
    TABLE = "users"
    KEY = "user_id"

    def fetch_all(self):
        return self._db.fetch_all(
            "SELECT u.*, c.campus_code FROM users u LEFT JOIN campuses c ON u.campus_id = c.campus_id ORDER BY u.user_id")

    def authenticate(self, phone, password_hash):
        return self._db.fetch_one(
            """SELECT u.user_id, u.full_name, u.phone, u.role, u.account_status, c.campus_code,
                      p.category, p.university_id,
                      d.licence_no, d.licence_expiry, d.employment_type, d.approval_status, d.is_online,
                      d.rating_avg, d.rating_count
               FROM users u
               LEFT JOIN campuses c   ON u.campus_id = c.campus_id
               LEFT JOIN passengers p ON u.user_id = p.passenger_id
               LEFT JOIN drivers d    ON u.user_id = d.driver_id
               WHERE u.phone = %s AND u.password_hash = %s""", (phone, password_hash))

    def passengers(self):
        return self._db.fetch_all(
            """SELECT u.user_id, u.full_name, u.phone, u.email, p.university_id, p.category, c.campus_code,
                      u.account_status, u.created_at::DATE AS joined,
                      COUNT(rp.ride_id) FILTER (WHERE r.status = 'Completed') AS trips,
                      COALESCE(SUM(rp.fare_share) FILTER (WHERE r.status = 'Completed'), 0) AS spent
               FROM passengers p
               JOIN users u ON p.passenger_id = u.user_id
               LEFT JOIN campuses c ON u.campus_id = c.campus_id
               LEFT JOIN ride_passengers rp ON rp.passenger_id = p.passenger_id
               LEFT JOIN rides r ON rp.ride_id = r.ride_id
               GROUP BY u.user_id, p.university_id, p.category, c.campus_code
               ORDER BY u.full_name""")

    def register_passenger(self, full_name, phone, email, password_hash, campus_code, category, university_id):
        """Two INSERTs in ONE transaction: the users row and the passengers row."""
        with self._db.transaction() as cur:
            cur.execute(
                """INSERT INTO users (full_name, phone, email, password_hash, role, campus_id)
                   VALUES (%s, %s, %s, %s, 'Passenger', (SELECT campus_id FROM campuses WHERE campus_code = %s))
                   RETURNING user_id""", (full_name, phone, email or None, password_hash, campus_code))
            user_id = cur.fetchone()["user_id"]
            cur.execute("INSERT INTO passengers (passenger_id, university_id, category) VALUES (%s, %s, %s)",
                        (user_id, university_id or None, category))
        return user_id

    def find_passenger(self, phone):
        return self._db.fetch_one(
            """SELECT u.user_id, u.full_name, u.phone, u.account_status FROM users u
               JOIN passengers p ON p.passenger_id = u.user_id WHERE u.phone = %s""", (phone,))

    def update_passenger(self, user_id, full_name, phone, email, category, university_id):
        with self._db.transaction() as cur:
            cur.execute("UPDATE users SET full_name = %s, phone = %s, email = %s WHERE user_id = %s",
                        (full_name, phone, email or None, user_id))
            cur.execute("UPDATE passengers SET category = %s, university_id = %s WHERE passenger_id = %s",
                        (category, university_id or None, user_id))

    def set_account_status(self, user_id, status):
        return self._db.execute("UPDATE users SET account_status = %s WHERE user_id = %s", (status, user_id))

    def change_password(self, user_id, password_hash):
        return self._db.execute("UPDATE users SET password_hash = %s WHERE user_id = %s", (password_hash, user_id))


# ----------------------------------------------------------------------
class DriverRepository(Repository):
    TABLE = "users"            # deleting the user row removes the driver row too (ON DELETE CASCADE)
    KEY = "user_id"

    def fetch_all(self):
        return self._db.fetch_all(
            """SELECT p.*, d.licence_no, d.licence_expiry, u.email, c.campus_code, au.full_name AS approved_by_name
               FROM v_driver_performance p
               JOIN drivers d ON p.driver_id = d.driver_id
               JOIN users u   ON d.driver_id = u.user_id
               LEFT JOIN campuses c ON u.campus_id = c.campus_id
               LEFT JOIN users au   ON d.approved_by = au.user_id
               ORDER BY p.approval_status = 'Approved' DESC, p.full_name""")

    def fetch_one(self, driver_id):
        return self._db.fetch_one(
            """SELECT p.*, d.licence_no, d.licence_expiry, u.email, da.vehicle_id
               FROM v_driver_performance p
               JOIN drivers d ON p.driver_id = d.driver_id
               JOIN users u   ON d.driver_id = u.user_id
               LEFT JOIN driver_assignments da ON da.driver_id = d.driver_id AND da.end_date IS NULL
               WHERE p.driver_id = %s""", (driver_id,))

    def register(self, full_name, phone, email, password_hash, campus_code, licence_no, licence_expiry, employment_type):
        """A new driver always starts as Pending: an administrator must approve them."""
        with self._db.transaction() as cur:
            cur.execute(
                """INSERT INTO users (full_name, phone, email, password_hash, role, campus_id)
                   VALUES (%s, %s, %s, %s, 'Driver', (SELECT campus_id FROM campuses WHERE campus_code = %s))
                   RETURNING user_id""", (full_name, phone, email or None, password_hash, campus_code))
            driver_id = cur.fetchone()["user_id"]
            cur.execute("""INSERT INTO drivers (driver_id, licence_no, licence_expiry, employment_type)
                           VALUES (%s, %s, %s, %s)""", (driver_id, licence_no, licence_expiry, employment_type))
        return driver_id

    def update(self, driver_id, full_name, phone, email, licence_no, licence_expiry, employment_type):
        with self._db.transaction() as cur:
            cur.execute("UPDATE users SET full_name = %s, phone = %s, email = %s WHERE user_id = %s",
                        (full_name, phone, email or None, driver_id))
            cur.execute("""UPDATE drivers SET licence_no = %s, licence_expiry = %s, employment_type = %s
                           WHERE driver_id = %s""", (licence_no, licence_expiry, employment_type, driver_id))

    def decide(self, driver_id, admin_id, decision):
        """Approve, reject or suspend (stored procedure sp_decide_driver)."""
        return self._db.execute("CALL sp_decide_driver(%s, %s, %s)", (driver_id, admin_id, decision))

    def set_online(self, driver_id, online):
        return self._db.execute("UPDATE drivers SET is_online = %s WHERE driver_id = %s", (online, driver_id))

    def assign_vehicle(self, driver_id, vehicle_id):
        """End the current assignments of this driver and vehicle, then start the new one."""
        with self._db.transaction() as cur:
            cur.execute("""UPDATE driver_assignments SET end_date = CURRENT_DATE
                           WHERE end_date IS NULL AND (driver_id = %s OR vehicle_id = %s)""", (driver_id, vehicle_id))
            cur.execute("INSERT INTO driver_assignments (driver_id, vehicle_id, start_date) VALUES (%s, %s, CURRENT_DATE)",
                        (driver_id, vehicle_id))

    def earnings(self, driver_id, date_from, date_to):
        return self._db.fetch_one("SELECT * FROM fn_driver_earnings(%s, %s, %s)", (driver_id, date_from, date_to))

    def weekly_earnings(self, driver_id):
        return self._db.fetch_all(
            """SELECT DATE_TRUNC('week', r.completed_at)::DATE AS week, COUNT(*) AS rides,
                      SUM(e.gross_fare) AS fares, SUM(e.driver_amount) AS earned,
                      SUM(e.company_amount) FILTER (WHERE e.model_name = 'Independent') AS commission
               FROM ride_earnings e JOIN rides r ON e.ride_id = r.ride_id
               WHERE r.driver_id = %s GROUP BY 1 ORDER BY 1 DESC""", (driver_id,))


# ----------------------------------------------------------------------
class VehicleRepository(Repository):
    TABLE = "vehicles"
    KEY = "vehicle_id"

    def fetch_all(self):
        return self._db.fetch_all(
            """SELECT v.*, vt.type_name, vt.max_passengers, o.full_name AS owner_name, o.agreement_ref,
                      u.full_name AS driver_name, da.driver_id,
                      (SELECT COUNT(*) FROM rides r WHERE r.vehicle_id = v.vehicle_id AND r.status = 'Completed') AS rides
               FROM vehicles v
               JOIN vehicle_types vt ON v.type_id = vt.type_id
               LEFT JOIN vehicle_owners o ON v.owner_id = o.owner_id
               LEFT JOIN driver_assignments da ON da.vehicle_id = v.vehicle_id AND da.end_date IS NULL
               LEFT JOIN users u ON da.driver_id = u.user_id
               ORDER BY v.supply_model, v.registration_no""")

    def save(self, record, vehicle_id=None):
        values = (record["registration_no"], record["type_name"], record["make_model"], record["colour"],
                  record["supply_model"], record.get("owner_id"), record["roadworthy_expiry"], record["insurance_expiry"])
        if vehicle_id is None:
            return self._db.execute(
                """INSERT INTO vehicles (registration_no, type_id, make_model, colour, supply_model, owner_id,
                                         roadworthy_expiry, insurance_expiry)
                   VALUES (%s, (SELECT type_id FROM vehicle_types WHERE type_name = %s), %s, %s, %s, %s, %s, %s)
                   RETURNING vehicle_id""", values)
        return self._db.execute(
            """UPDATE vehicles SET registration_no = %s, type_id = (SELECT type_id FROM vehicle_types WHERE type_name = %s),
                      make_model = %s, colour = %s, supply_model = %s, owner_id = %s,
                      roadworthy_expiry = %s, insurance_expiry = %s
               WHERE vehicle_id = %s""", values + (vehicle_id,))

    def decide(self, vehicle_id, decision):
        return self._db.execute("CALL sp_decide_vehicle(%s, %s)", (vehicle_id, decision))

    def owners(self):
        return self._db.fetch_all(
            """SELECT o.*, COUNT(v.vehicle_id) AS vehicles FROM vehicle_owners o
               LEFT JOIN vehicles v ON v.owner_id = o.owner_id GROUP BY o.owner_id ORDER BY o.full_name""")

    def add_owner(self, full_name, phone, agreement_ref, agreement_date):
        return self._db.execute(
            """INSERT INTO vehicle_owners (full_name, phone, agreement_ref, agreement_date)
               VALUES (%s, %s, %s, %s) RETURNING owner_id""", (full_name, phone, agreement_ref, agreement_date))


# ----------------------------------------------------------------------
class CampusRepository(Repository):
    TABLE = "campuses"
    KEY = "campus_id"

    def fetch_all(self):
        return self._db.fetch_all(
            """SELECT c.*, (SELECT COUNT(*) FROM pickup_points p WHERE p.campus_id = c.campus_id) AS pickup_points,
                      (SELECT COUNT(*) FROM routes r WHERE r.campus_id = c.campus_id) AS routes,
                      (SELECT COUNT(*) FROM users u WHERE u.campus_id = c.campus_id AND u.role = 'Passenger') AS passengers
               FROM campuses c ORDER BY c.launch_phase, c.campus_id""")

    def pickup_points(self):
        return self._db.fetch_all(
            """SELECT p.*, c.campus_code FROM pickup_points p JOIN campuses c ON p.campus_id = c.campus_id
               ORDER BY c.campus_id, p.point_id""")

    def routes(self):
        return self._db.fetch_all(
            """SELECT r.route_id, c.campus_code, z.zone_name, z.city, r.distance_km
               FROM routes r JOIN campuses c ON r.campus_id = c.campus_id JOIN zones z ON r.zone_id = z.zone_id
               ORDER BY c.campus_id, r.distance_km""")

    def vehicle_types(self):
        return self._db.fetch_all("SELECT * FROM vehicle_types ORDER BY type_id")

    def revenue_models(self):
        return self._db.fetch_all("SELECT * FROM revenue_models ORDER BY company_pct")

    def update_rates(self, type_id, base_fare, per_km_rate, minimum_fare):
        return self._db.execute(
            "UPDATE vehicle_types SET base_fare = %s, per_km_rate = %s, minimum_fare = %s WHERE type_id = %s",
            (base_fare, per_km_rate, minimum_fare, type_id))

    def add_pickup_point(self, campus_code, name, description, is_standby):
        return self._db.execute(
            """INSERT INTO pickup_points (campus_id, point_name, description, is_standby)
               VALUES ((SELECT campus_id FROM campuses WHERE campus_code = %s), %s, %s, %s)""",
            (campus_code, name, description or None, is_standby))

    def add_route(self, campus_code, zone_name, distance_km):
        """Adds the zone first if it is new, then the route (one transaction)."""
        with self._db.transaction() as cur:
            cur.execute("""INSERT INTO zones (zone_name, city) VALUES (%s, (SELECT city FROM campuses WHERE campus_code = %s))
                           ON CONFLICT (zone_name) DO NOTHING""", (zone_name, campus_code))
            cur.execute(
                """INSERT INTO routes (campus_id, zone_id, distance_km)
                   VALUES ((SELECT campus_id FROM campuses WHERE campus_code = %s),
                           (SELECT zone_id FROM zones WHERE zone_name = %s), %s)""", (campus_code, zone_name, distance_km))

    def update_campus_status(self, campus_id, status):
        return self._db.execute("UPDATE campuses SET status = %s WHERE campus_id = %s", (status, campus_id))

    def estimate(self, type_id, distance_km):
        return self._db.fetch_one("SELECT fn_estimate_fare(%s, %s) AS fare", (type_id, distance_km))["fare"]


# ----------------------------------------------------------------------
class RideRepository(Repository):
    TABLE = "rides"
    KEY = "ride_id"

    def fetch_all(self, status=None, campus_code=None):
        sql, params = "SELECT * FROM v_ride_details WHERE TRUE", []
        if status:
            sql += " AND status = %s"
            params.append(status)
        if campus_code:
            sql += " AND campus_code = %s"
            params.append(campus_code)
        return self._db.fetch_all(sql + " ORDER BY COALESCE(scheduled_for, requested_at) DESC", params)

    def fetch_one(self, ride_id):
        return self._db.fetch_one("SELECT * FROM v_ride_details WHERE ride_id = %s", (ride_id,))

    def live(self):
        return self._db.fetch_all(
            """SELECT * FROM v_ride_details WHERE status IN ('Requested', 'Accepted', 'In Progress')
               ORDER BY COALESCE(scheduled_for, requested_at)""")

    def passengers_of(self, ride_id):
        return self._db.fetch_all(
            """SELECT rp.passenger_id, u.full_name, u.phone, rp.seats, rp.fare_share, rp.booked_at,
                      (p.payment_id IS NOT NULL) AS paid
               FROM ride_passengers rp JOIN users u ON rp.passenger_id = u.user_id
               LEFT JOIN payments p ON p.ride_id = rp.ride_id AND p.passenger_id = rp.passenger_id
               WHERE rp.ride_id = %s ORDER BY rp.booked_at""", (ride_id,))

    def for_passenger(self, passenger_id):
        return self._db.fetch_all(
            """SELECT v.*, rp.seats, rp.fare_share,
                      (pay.payment_id IS NOT NULL) AS paid, rt.stars AS my_stars,
                      EXISTS (SELECT 1 FROM complaints c WHERE c.ride_id = v.ride_id AND c.passenger_id = rp.passenger_id) AS complained
               FROM ride_passengers rp
               JOIN v_ride_details v ON v.ride_id = rp.ride_id
               LEFT JOIN payments pay ON pay.ride_id = rp.ride_id AND pay.passenger_id = rp.passenger_id
               LEFT JOIN ratings rt   ON rt.ride_id = rp.ride_id AND rt.passenger_id = rp.passenger_id
               WHERE rp.passenger_id = %s
               ORDER BY COALESCE(v.scheduled_for, v.requested_at) DESC""", (passenger_id,))

    def for_driver(self, driver_id):
        return self._db.fetch_all(
            """SELECT v.*, e.driver_amount FROM v_ride_details v LEFT JOIN ride_earnings e ON e.ride_id = v.ride_id
               WHERE v.driver_id = %s ORDER BY COALESCE(v.scheduled_for, v.requested_at) DESC""", (driver_id,))

    def waiting_for_driver(self, type_id, campus_code):
        """Requested rides a driver of this vehicle type could accept."""
        return self._db.fetch_all(
            """SELECT * FROM v_ride_details WHERE status = 'Requested' AND type_id = %s AND campus_code = %s
               ORDER BY COALESCE(scheduled_for, requested_at)""", (type_id, campus_code))

    def departure_board(self):
        return self._db.fetch_all("SELECT * FROM v_departure_board ORDER BY scheduled_for")

    def request(self, passenger_id, campus_code, pickup, dropoff, vehicle_type, ride_type, scheduled_for=None, seats=1,
                distance_km=None):
        """Stored procedure sp_request_ride. The pickup and drop-off are typed places; for a saved route the
        database finds the distance itself. Shared requests join a matching departure if one has seats."""
        row = self._db.execute("CALL sp_request_ride(%s, %s, %s, %s, %s, %s, %s, %s, %s, NULL)",
                               (passenger_id, campus_code, pickup, dropoff, vehicle_type, ride_type, scheduled_for, seats,
                                distance_km))
        return row["p_ride_id"]

    def match_driver(self, ride_id):
        """Stored procedure sp_match_driver: the best-rated available driver is assigned."""
        return self._db.execute("CALL sp_match_driver(%s, NULL)", (ride_id,))["p_driver_id"]

    def accept(self, ride_id, driver_id, vehicle_id):
        """A driver accepts a waiting request (trigger trg_ride_driver_check checks the driver and vehicle)."""
        count = self._db.execute(
            """UPDATE rides SET driver_id = %s, vehicle_id = %s, status = 'Accepted'
               WHERE ride_id = %s AND status = 'Requested'""", (driver_id, vehicle_id, ride_id))
        if not count:
            raise ValueError("Another driver has already accepted this ride.")

    def set_status(self, ride_id, status, reason=None):
        return self._db.execute("CALL sp_update_ride_status(%s, %s, %s)", (ride_id, status, reason))

    def join(self, ride_id, passenger_id, seats=1):
        return self._db.execute("INSERT INTO ride_passengers (ride_id, passenger_id, seats) VALUES (%s, %s, %s)",
                                (ride_id, passenger_id, seats))

    def leave(self, ride_id, passenger_id):
        """A passenger leaves a shared ride; the others' shares are recalculated by a trigger."""
        with self._db.transaction() as cur:
            cur.execute("SELECT status, (SELECT COUNT(*) FROM ride_passengers WHERE ride_id = %s) AS n FROM rides WHERE ride_id = %s",
                        (ride_id, ride_id))
            ride = cur.fetchone()
            if ride["status"] not in ("Requested", "Accepted"):
                raise ValueError("You can only leave a ride before it starts.")
            if ride["n"] <= 1:
                cur.execute("UPDATE rides SET status = 'Cancelled', cancel_reason = 'Passenger cancelled' WHERE ride_id = %s",
                            (ride_id,))
            else:
                cur.execute("DELETE FROM ride_passengers WHERE ride_id = %s AND passenger_id = %s", (ride_id, passenger_id))


# ----------------------------------------------------------------------
class FeedbackRepository(Repository):
    TABLE = "complaints"
    KEY = "complaint_id"

    def fetch_all(self):
        return self._db.fetch_all(
            """SELECT cp.*, pu.full_name AS passenger, pu.phone AS passenger_phone, r.ride_code,
                      du.full_name AS driver, hu.full_name AS handler
               FROM complaints cp
               JOIN users pu      ON cp.passenger_id = pu.user_id
               LEFT JOIN rides r  ON cp.ride_id = r.ride_id
               LEFT JOIN users du ON r.driver_id = du.user_id
               LEFT JOIN users hu ON cp.handled_by = hu.user_id
               ORDER BY cp.status IN ('Resolved', 'Dismissed'), cp.created_at DESC""")

    def ratings(self):
        return self._db.fetch_all(
            """SELECT rt.rating_id, rt.created_at, r.ride_code, pu.full_name AS passenger, du.full_name AS driver,
                      rt.stars, rt.comment
               FROM ratings rt JOIN rides r ON rt.ride_id = r.ride_id
               JOIN users pu ON rt.passenger_id = pu.user_id JOIN users du ON r.driver_id = du.user_id
               ORDER BY rt.created_at DESC""")

    def add_rating(self, ride_id, passenger_id, stars, comment):
        return self._db.execute("INSERT INTO ratings (ride_id, passenger_id, stars, comment) VALUES (%s, %s, %s, %s)",
                                (ride_id, passenger_id, stars, comment or None))

    def add_complaint(self, passenger_id, category, description, ride_id=None):
        return self._db.execute(
            """INSERT INTO complaints (ride_id, passenger_id, category, description)
               VALUES (%s, %s, %s, %s) RETURNING complaint_id, status""", (ride_id, passenger_id, category, description))

    def investigate(self, complaint_id, handler_id):
        return self._db.execute(
            "UPDATE complaints SET status = 'Investigating', handled_by = %s WHERE complaint_id = %s AND status = 'Open'",
            (handler_id, complaint_id))

    def resolve(self, complaint_id, handler_id, status, resolution, suspend_driver=False):
        return self._db.execute("CALL sp_resolve_complaint(%s, %s, %s, %s, %s)",
                                (complaint_id, handler_id, status, resolution, suspend_driver))


# ----------------------------------------------------------------------
class FinanceRepository(Repository):
    TABLE = "vehicle_expenses"
    KEY = "expense_id"

    def fetch_all(self):
        """Fare split of every completed ride."""
        return self._db.fetch_all(
            """SELECT e.*, r.ride_code, r.completed_at, u.full_name AS driver, v.registration_no
               FROM ride_earnings e JOIN rides r ON e.ride_id = r.ride_id
               JOIN users u ON r.driver_id = u.user_id JOIN vehicles v ON r.vehicle_id = v.vehicle_id
               ORDER BY r.completed_at DESC""")

    def revenue_by_model(self):
        return self._db.fetch_all("SELECT * FROM v_revenue_by_model ORDER BY month DESC, model_name")

    def totals_by_model(self):
        return self._db.fetch_all(
            """SELECT m.model_name, COUNT(e.ride_id) AS rides, COALESCE(SUM(e.gross_fare), 0) AS gross,
                      COALESCE(SUM(e.driver_amount), 0) AS drivers, COALESCE(SUM(e.owner_amount), 0) AS owners,
                      COALESCE(SUM(e.company_amount), 0) AS kampuskar
               FROM revenue_models m LEFT JOIN ride_earnings e ON e.model_name = m.model_name
               GROUP BY m.model_name ORDER BY m.model_name""")

    def settlements(self):
        return self._db.fetch_all(
            """SELECT s.*, u.full_name AS driver, u.phone FROM commission_settlements s
               JOIN users u ON s.driver_id = u.user_id ORDER BY s.status = 'Settled', s.week_start DESC, u.full_name""")

    def commission_owed(self):
        return self._db.fetch_all("SELECT * FROM v_commission_owed ORDER BY balance_owed DESC")

    def generate_week(self, week_start):
        return self._db.execute("CALL sp_generate_weekly_settlements(%s)", (week_start,))

    def settle(self, settlement_id, amount, method, reference):
        return self._db.execute("CALL sp_settle_commission(%s, %s, %s, %s)", (settlement_id, amount, method, reference))

    def vehicle_profit(self):
        return self._db.fetch_all("SELECT * FROM v_vehicle_monthly_profit ORDER BY month DESC, supply_model, registration_no")

    def expenses(self):
        return self._db.fetch_all(
            """SELECT x.*, v.registration_no, v.supply_model FROM vehicle_expenses x
               JOIN vehicles v ON x.vehicle_id = v.vehicle_id ORDER BY x.expense_date DESC, x.expense_id DESC""")

    def add_expense(self, vehicle_id, expense_date, category, amount, notes):
        return self._db.execute(
            "INSERT INTO vehicle_expenses (vehicle_id, expense_date, category, amount, notes) VALUES (%s, %s, %s, %s, %s)",
            (vehicle_id, expense_date, category, amount, notes or None))

    def payments(self):
        return self._db.fetch_all(
            """SELECT p.*, r.ride_code, u.full_name AS passenger FROM payments p
               JOIN rides r ON p.ride_id = r.ride_id JOIN users u ON p.passenger_id = u.user_id
               ORDER BY p.paid_at DESC""")

    def unpaid(self):
        return self._db.fetch_all(
            """SELECT rp.ride_id, rp.passenger_id, r.ride_code, u.full_name AS passenger, rp.fare_share, r.completed_at
               FROM ride_passengers rp JOIN rides r ON rp.ride_id = r.ride_id JOIN users u ON rp.passenger_id = u.user_id
               LEFT JOIN payments p ON p.ride_id = rp.ride_id AND p.passenger_id = rp.passenger_id
               WHERE r.status = 'Completed' AND p.payment_id IS NULL ORDER BY r.completed_at""")

    def record_payment(self, ride_id, passenger_id, amount, method):
        return self._db.execute("INSERT INTO payments (ride_id, passenger_id, amount, method) VALUES (%s, %s, %s, %s)",
                                (ride_id, passenger_id, amount, method))


# ----------------------------------------------------------------------
class ReportRepository(Repository):
    TABLE = "audit_log"
    KEY = "log_id"

    def fetch_all(self):
        return self._db.fetch_all("SELECT * FROM audit_log ORDER BY changed_at DESC, log_id DESC")

    def dashboard(self):
        return self._db.fetch_one(
            """SELECT
                 (SELECT COUNT(*) FROM rides WHERE requested_at::DATE = CURRENT_DATE)                       AS rides_today,
                 (SELECT COUNT(*) FROM rides WHERE status IN ('Requested', 'Accepted', 'In Progress'))      AS live_rides,
                 (SELECT COUNT(*) FROM rides WHERE status = 'Requested')                                     AS waiting,
                 (SELECT COUNT(*) FROM v_available_drivers)                                                  AS drivers_free,
                 (SELECT COUNT(*) FROM drivers WHERE is_online)                                              AS drivers_online,
                 (SELECT COUNT(*) FROM drivers WHERE approval_status = 'Approved')                          AS drivers_approved,
                 (SELECT COUNT(*) FROM v_pending_approvals)                                                  AS pending,
                 (SELECT COUNT(*) FROM complaints WHERE status IN ('Open', 'Investigating'))                AS complaints_open,
                 (SELECT COALESCE(SUM(company_amount), 0) FROM ride_earnings e JOIN rides r ON e.ride_id = r.ride_id
                   WHERE DATE_TRUNC('month', r.completed_at) = DATE_TRUNC('month', CURRENT_DATE))           AS income_month,
                 (SELECT COALESCE(SUM(balance_owed), 0) FROM v_commission_owed)                             AS commission_owed,
                 (SELECT ROUND(AVG(stars), 2) FROM ratings)                                                 AS avg_rating""")

    def daily_rides(self, days=14):
        return self._db.fetch_all(
            """SELECT d::DATE AS day, COUNT(r.ride_id) FILTER (WHERE r.status = 'Completed') AS completed
               FROM GENERATE_SERIES(CURRENT_DATE - %s + 1, CURRENT_DATE, INTERVAL '1 day') d
               LEFT JOIN rides r ON r.completed_at::DATE = d::DATE
               GROUP BY d ORDER BY d""", (days,))

    def campus_kpis(self, campus_code, date_from, date_to):
        return self._db.fetch_one("SELECT * FROM fn_campus_kpis(%s, %s, %s)", (campus_code, date_from, date_to))

    def rides_by_destination(self):
        return self._db.fetch_all(
            """SELECT destination, COUNT(*) AS rides FROM v_ride_details WHERE status = 'Completed'
               GROUP BY destination ORDER BY rides DESC LIMIT 8""")

    def rides_by_slot(self):
        return self._db.fetch_all(
            """SELECT fn_departure_slot(COALESCE(scheduled_for, requested_at)) AS slot, COUNT(*) AS rides
               FROM rides WHERE status = 'Completed' GROUP BY 1""")

    def pending_approvals(self):
        return self._db.fetch_all("SELECT * FROM v_pending_approvals")

    def sms_outbox(self, user_id=None):
        if user_id:
            return self._db.fetch_all("""SELECT s.*, u.full_name, u.phone FROM sms_outbox s JOIN users u ON s.user_id = u.user_id
                                         WHERE s.user_id = %s ORDER BY s.sms_id DESC""", (user_id,))
        return self._db.fetch_all("""SELECT s.*, u.full_name, u.phone FROM sms_outbox s JOIN users u ON s.user_id = u.user_id
                                     ORDER BY s.sms_id DESC""")

    def mark_sms_sent(self):
        return self._db.execute("UPDATE sms_outbox SET status = 'Sent' WHERE status = 'Queued'")


# ----------------------------------------------------------------------
class PlaceRepository(Repository):
    TABLE = "places"
    KEY = "place_id"

    def fetch_all(self):
        return self._db.fetch_all("SELECT * FROM places ORDER BY looked_up_at DESC")

    def find(self, place_key):
        return self._db.fetch_one("SELECT * FROM places WHERE place_key = %s", (place_key,))

    def save(self, place_key, display_name, latitude, longitude):
        return self._db.execute(
            """INSERT INTO places (place_key, display_name, latitude, longitude) VALUES (%s, %s, %s, %s)
               ON CONFLICT (place_key) DO NOTHING""", (place_key, display_name, round(latitude, 6), round(longitude, 6)))
