# KampusKar - Campus Ride-Hailing and Transport Management System

**PROG211 Object-Oriented Programming 1 - Group Project**
A Python desktop application (PyQt6) built with object-oriented programming and connected to a PostgreSQL
database (`kampuskar_db`, DCOMP 114 final project).

KampusKar helps university students, lecturers and staff in Sierra Leone get safe, affordable transport from campus.
Passengers see the fare before they request, choose a kekeh, taxi or private car, ride alone or share a
"board and go" ride with classmates going the same way, and receive the driver's name, phone number, vehicle
registration and rating before boarding (also by SMS for passengers without mobile data). It serves every campus in the
system: Limkokwing (where the pilot started), FBC, IPAM, COMAHS, MMTU, Njala University Bo, Eastern Technical University
Kenema and the University of Makeni.

## Team

| Name | Student ID | Role |
|---|---|---|
| John M.A Koroma | 905006289 | Frontend Developer: PyQt6 interface (pages, forms, sign-in and theme) |
| Amadu Borboh Bah  | 905005866| Model classes: inheritance, abstraction and encapsulation |
| Mohamed Alpha Dumbuya | 905004250| Database layer: DatabaseConnection and repository classes (psycopg2) |
| Zainab M. Jalloh | 905006306 | Testing: unit tests and end-to-end checks |
| Princess S. Turay | 905006326| Documentation: README, report and presentation |
Lecturer: Mr. Amadu Kamara | Limkokwing University of Creative Technology, Sierra Leone

## Features

**Passengers**
- Create an account with a phone number (sign-up on the login screen).
- Book a ride by **typing** where you are and where you are going: any place, such as *Calaba Town* to *Limkokwing*
  (going to campus from home), *Main Gate* to *Congo Cross*, or *Car Park* to *Hill Cot Road, house 12*. Suggestions
  appear while you type. For a saved route the distance fills in by itself (in either direction); for any other place
  click **Find on map** to measure the road distance on OpenStreetMap (internet needed), or type it. **View on map**
  opens the route in your web browser. Places found on the map are saved, so they work offline next time. The fare for all three vehicle types and a breakdown are shown before you request.
- Any address can be typed (Lumley, Dwazark, Allen Town, Hamilton, a street and house number...): the suggestions are
  only hints, never a list you must choose from.
- Every form can be typed in: lists filter as you type (for example "kek" finds Kekeh), and staff booking for someone
  type the passenger's name and phone number; a known number fills in the name, and a new number gets an account
  straight away.
- Private requests are matched straight away with the best available approved driver; the driver card shows name,
  phone, vehicle registration and rating.
- Book from any campus's gate, not only your own: a UNIMAK student visiting Limkokwing books from the Limkokwing gate and
  is matched with a Limkokwing driver.
- Shared rides leave after classes: 11:30 (morning), 14:30 (afternoon), 17:30 (evening) and 20:30 (night). A new shared booking joins a ride going to
  the same place at about the same time, if it has seats, and the fare is divided (SLE 85 by 3 = SLE 28.33 each).
- Departure board: join or leave shared rides.
- My trips: rate the driver (1-5 stars), report a problem, cancel a booking, read the SMS messages sent to the phone.

**Drivers**
- Go online or offline (only an approved driver with a valid licence can go online).
- See requests for their type of vehicle, accept one, start the trip and complete it; the fare split is shown.
- Earnings by week, commission owed and settlement status.

**Campus coordinators**
- Today page: figures for the day, the departure board, rides on the road, items that need a decision.
- Book rides for passengers, find drivers, move rides through their stages, cancel with a reason.
- Register drivers, vehicles, owners and passengers; handle complaints; record payments, commission settlements and
  vehicle expenses; reports.

**Administrators** - everything a coordinator can do, plus approving, rejecting and suspending drivers and vehicles,
changing fares, destinations and pickup points, and deleting records.

**Money** - the three supply models are kept apart, as the business plan requires:

| Supply model | Driver | Vehicle owner | KampusKar |
|---|---|---|---|
| Independent driver | 95% | - | 5% commission, settled weekly by mobile money |
| Owner partnership | paid by KampusKar | 25% | 75% (pays the driver, fuel and maintenance) |
| Company fleet | paid by KampusKar | - | 100% (pays every cost) |

**Reports** - pilot evaluation per campus and month (requests, completion rate, average waiting time, shared rides,
average rating, complaints, fares), the monthly commission projection from the business plan
(150 rides x 26 days x SLE 75 x 5% = SLE 14,625), driver performance, campus roll-out plan, SMS outbox and audit log.

## Object-oriented design

```
Displayable (interface)        Storable (interface)          RatableMixin (mixin)
      |                              |                              |
Person (abstract) ---------------------------------------------+    |
  |-- Passenger                                    (single)    |    |
  |-- Driver(RatableMixin, Person)                 (multiple) -+----+
  |-- Coordinator
        |-- Administrator                          (multilevel)

Vehicle (abstract, Displayable + Storable)         RevenueModel (abstract)
  |-- Kekeh        |                                 |-- IndependentDriverModel   95 / 0 / 5
  |-- Taxi         |  (hierarchical)                 |-- OwnerPartnershipModel     0 / 25 / 75
  |-- PrivateCar   |                                 |-- CompanyFleetModel         0 / 0 / 100

Ride (abstract, Displayable)       Campus  -- has --> PickupPoint (list), routes (dictionary)
  |-- PrivateRide                  Rating, Complaint
  |-- SharedRide
```

| Concept | Where it is used |
|---|---|
| Classes and objects | every file in `models/`; rows from PostgreSQL become objects in `services/registry.py` |
| Encapsulation | private attributes (`__phone`, `__approval_status`, `__registration_no`); Lecture 5 getters and setters both ways: `get_phone()` / `set_phone()` and `@property` (`full_name`, `approval_status`, `is_online`) |
| Inheritance | single, multiple (`Driver(RatableMixin, Person)`), multilevel (`Administrator -> Coordinator -> Person`), hierarchical (`Kekeh`, `Taxi`, `PrivateCar`) |
| Polymorphism | `estimate_fare()` gives a different fare for each vehicle class; `split()` divides a fare differently for each supply model; `get_role()`, `description()`, `fare_for()`; GUI pages override `load()` and forms override `save()` |
| Abstraction | `Person`, `Vehicle`, `Ride`, `RevenueModel`, `Repository` and the interfaces cannot be used to create objects |
| Composition | a `Vehicle` has a revenue model, a `Driver` has a vehicle, a `Campus` has pickup points and routes, the registry has repositories |
| Class and static methods | `Vehicle.set_rates()` (fares change with fuel prices), `Vehicle.from_db_row()` / `Ride.from_db_row()` (factories), `Person.hash_password()`, `Person.is_valid_phone()` |
| Data structures | lists (pickup points, passengers), tuples (statuses, categories, menu), dictionaries (routes, allowed status changes `NEXT_STATUS`, permissions by role, registry look-ups) |

## How the OOP code and the database work together

```
PyQt6 pages and forms (gui/)  ->  KampusKarRegistry (services/)  ->  Repositories (database/)  ->  PostgreSQL
        ^                              |  builds objects from rows          psycopg2, %s parameters      triggers, views,
        |______ objects (Taxi, Driver, SharedRide ...) _____|               one transaction per change   procedures
```

The Python classes check what a user types before anything is saved (for example a phone number or a partnership
vehicle without an owner). The database enforces the same rules again with constraints and triggers, so the data
stays correct even if someone uses pgAdmin directly. The app calls stored procedures for the important actions:
`sp_request_ride`, `sp_match_driver`, `sp_update_ride_status`, `sp_decide_driver`, `sp_settle_commission`,
`sp_resolve_complaint`.

## Quick start on Windows

1. Double-click `1_setup_database.bat`, type your PostgreSQL port (or press Enter for 5432) and your password. It creates `kampuskar_db` and runs the full script.
2. Double-click `2_run_app.bat`. The first time, it installs PyQt6 and psycopg2 into a private `.venv` folder; then it starts the app.

## Installation

1. Install **Python 3.10+** and **PostgreSQL 14+** (pgAdmin 4 is included with the PostgreSQL installer).
2. Create the database `kampuskar_db` and run `database/schema.sql` in it
   (pgAdmin: Query Tool > open file > F5, or `psql -U postgres -d kampuskar_db -f database/schema.sql`).
3. Install the Python packages:
   ```bash
   pip install -r requirements.txt
   ```
4. Start the application:
   ```bash
   python main.py
   ```
5. If the login screen cannot connect, click **Database settings** and enter your PostgreSQL server, port, user and
   password. They are saved in `db_settings.json` (not uploaded to GitHub).

Optional: `python oop_demo.py` shows every OOP concept in the terminal without the database.

## Demo accounts

| Role | Phone | Password |
|---|---|---|
| Administrator | 076100001 | Admin@123 |
| Campus coordinator (LUCT) | 076100002 | Coord@123 |
| Driver (taxi, independent) | 077210012 | Driver@123 |
| Driver (pending approval) | 077210020 | Driver@123 |
| Passenger | 078300101 | Pass@123 |

All passengers use `Pass@123` and all drivers use `Driver@123`. Every campus has a passenger and two drivers:

| Campus | Passenger | Kekeh driver | Taxi driver |
|---|---|---|---|
| Limkokwing (LUCT) | 078300101 to 078300114 | 077210011 | 077210012 |
| FBC | 078400001 | 077230001 | 077230002 |
| IPAM | 078400002 | 077230003 | 077230004 |
| COMAHS | 078400003 | 077230005 | 077230006 |
| MMTU | 078400004 | 077230007 | 077230008 |
| Njala University Bo | 078400005 | 077230009 | 077230010 |
| Eastern Technical University, Kenema | 078400006 | 077230011 | 077230012 |
| University of Makeni | 078400007 | 077230013 | 077230014 |

## Testing

- `python -m unittest discover tests -v` - 25 unit tests of the classes (fares, fare splits, typed places, the map service with a fake internet, permissions,
  capacity, status flow, validation). All pass.
- `testing/gui_test_results.md` - 43 end-to-end checks run through the real forms and pages against the database
  for all four roles (sign-up, booking, typed places and addresses, Find on map and View on map, typed passenger details, booking from another campus, matching, shared fare division, capacity, accepting and completing a ride,
  rating, safety complaint, approvals, fares, payments, commission). All pass.

## Project structure

```
kampuskar-app/
├── main.py                 start the application
├── oop_demo.py             OOP concepts in the terminal
├── config.py               database connection settings
├── models/                 OOP classes (people, vehicle, revenue, ride, campus, feedback, mixins, interfaces)
├── services/
│   ├── registry.py         turns database rows into objects; fare quotes
│   └── maps.py             MapService: road distance from OpenStreetMap
├── database/
│   ├── connection.py       DatabaseConnection (one connection, transactions)
│   ├── repositories.py     Repository classes (all SQL)
│   └── schema.sql          the full PostgreSQL script
├── gui/                    PyQt6: theme, icons, widgets, forms, login, main window
│   └── pages/              one file per screen
├── assets/fonts/           Inter font (SIL Open Font Licence)
├── tests/                  unit tests
├── testing/                end-to-end test results
├── screenshots/
├── requirements.txt
└── LICENSE
```

## Screenshots

**Sign in**

<img width="898" height="610" alt="WhatsApp Image 2026-12-07 at 8 11 28 AM (1)" src="https://github.com/user-attachments/assets/1e0aea1a-bfb6-48f1-9345-0dfc2667e848" />


**Today (coordinator and administrator)**

<img width="1352" height="689" alt="WhatsApp Image 2026-12-07 at 8 19 05 AM (2)" src="https://github.com/user-attachments/assets/379d4026-6f05-46ed-a793-5397f48e4afe" />


**Book a ride (passenger)**

<img width="1364" height="691" alt="image" src="https://github.com/user-attachments/assets/af5f76c0-cb45-4a64-bd7a-21ae2e8681b0" />


**Driver: My shift**

<img width="1330" height="684" alt="WhatsApp Image 2026-12-07 at 8 28 35 AM (2)" src="https://github.com/user-attachments/assets/d4692d86-8334-456c-97ac-3b8a8e768295" />


**Money (three supply models)**

<img width="1358" height="686" alt="WhatsApp Image 2026-12-07 at 8 30 02 AM (1)" src="https://github.com/user-attachments/assets/027d71c2-7e51-4afd-abd5-b60fd3d4fadf" />


## Digital Public Good alignment

| DPG standard | How KampusKar meets it |
|---|---|
| Relevance to the SDGs | SDG 9 (infrastructure and innovation), SDG 11 (safe, affordable transport), SDG 4 (students reach class), SDG 8 (income for local drivers and owners) |
| Open licence | MIT licence; the bundled Inter font uses the SIL Open Font Licence |
| Clear ownership | copyright held by the group, named in `LICENSE` |
| Platform independence | Python, PyQt6 and PostgreSQL are free and run on Windows, macOS and Linux |
| Documentation | this README, code comments, the database README, data dictionary and physical model |
| Non-personal data / data extraction | reports and every table can be exported to CSV |
| Privacy and applicable laws | only the data a ride needs; passwords stored as SHA-256 hashes; role-based access; only the typed addresses (never names or phone numbers) are sent to OpenStreetMap when Find on map is used |
| Standards and best practice | parameterised SQL (no SQL injection), transactions, 3NF database, unit tests |
| Do no harm | driver and vehicle approval, document checks, safety complaints take drivers offline, ratings |

## Licence

MIT - see `LICENSE`.
