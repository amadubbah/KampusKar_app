| # | Check | Result | Detail |
|---|---|---|---|
| 1 | Login refuses a wrong password | PASS | The phone number or password is not correct. |
| 2 | Suspended driver can sign in but sees the suspension | PASS |  |
| 3 | Sign-up rejects an invalid phone number | PASS | Phone must be 9 digits starting with 0, e.g. 076512340. |
| 4 | Sign-up creates a passenger account | PASS |  |
| 5 | New passenger can sign in | PASS |  |
| 6 | Private request is matched to a driver | PASS | KK-00070 confirmed: Main Gate to Congo Cross, SLE 85.00. An SMS with these details has bee |
| 7 | Shared booking joins the open departure | PASS | Booked on KK-00066 from Main Gate to Congo Cross, leaving Mon 07 Dec at 14:30. 3 other passenger(s) are alread |
| 8 | Fare divided between 4 seats (85 / 4 = 21.25) | PASS |  |
| 9 | Full shared taxi refuses a fifth passenger | PASS | Ride KK-00066 has only 0 seat(s) left (limit 4). |
| 10 | Driver accepts the shared request | PASS |  |
| 11 | Passengers get an SMS with driver, phone and registration | PASS |  |
| 12 | Completed ride is split 95/5 (Independent) | PASS | 80.75 / 4.25 |
| 13 | Rating saved and the driver's average updated | PASS | 4.33 -> 4.25 |
| 14 | Safety complaint: Investigating and driver offline | PASS |  |
| 15 | Coordinator's Approve and Suspend buttons are disabled | PASS |  |
| 16 | Coordinator dismisses the complaint | PASS |  |
| 17 | Coordinator cannot delete vehicles | PASS |  |
| 18 | New driver saved as Pending | PASS |  |
| 19 | Driver approved with partnership taxi AKT 812 | PASS |  |
| 20 | Approval written to the audit log | PASS |  |
| 21 | Partnership vehicle without owner is refused | PASS | A partnership vehicle needs an owner, and only a partnership vehicle has one. |
| 22 | New taxi rate gives 25 + 11 x 6 = SLE 91 | PASS | 91.00 |
| 23 | Payment recorded for the exact fare share | PASS |  |
| 24 | Weekly commission settled by Orange Money | PASS |  |
| 25 | Vehicle expense recorded | PASS |  |
| 26 | Ride details built from a SharedRide object | PASS |  |
| 27 | New destination and pickup point available for booking | PASS |  |
| 28 | Every campus is offered, own campus first | PASS | UNIMAK, LUCT, FBC, IPAM, COMAHS, MMTU, NUBO, ETU |
| 29 | Typing 'limk' picks Limkokwing; UNIMAK student matched with a Limkokwing driver | PASS | KK-00071: Zainab Sankoh (UNIMAK) at LUCT Main Gate, driver Hassan Bangura |
| 30 | From home (Calaba Town) to Limkokwing finds the saved 15 km route | PASS | Saved route: 15 km. |
| 31 | Ride saved with the typed places and SLE 105 kekeh fare | PASS | KK-00072 Calaba Town -> Limkokwing SLE 105.00 |
| 32 | Typed areas Allen Town, Hamilton, Dwazark and Lumley fill in their distances | PASS | 17, 19, 6 and 9 km |
| 33 | Find on map measures the road distance (3.2 km) | PASS | Measured on the map along the roads: 3.2 km. |
| 34 | Found places are saved in the PLACES table | PASS | Limkokwing, Freetown, Sierra Leone, Kroo Bay, Freetown, Sierra Leone |
| 35 | View map opens the route on OpenStreetMap | PASS | https://www.openstreetmap.org/directions?engine=fossgis_osrm_car&route=8.49,-13. |
| 36 | Request without measuring first measures on the map automatically | PASS | KK-00073 3.2 km |
| 37 | Without internet the app asks for the distance instead | PASS | The map could not be reached (check the internet connection). Type the |
| 38 | Unknown place asks for the distance | PASS |  |
| 39 | Typed address and distance: 4.5 km taxi = SLE 70 | PASS | KK-00074 SLE 70.00 |
| 40 | Typing a known phone number fills in the name | PASS | Mohamed Koroma |
| 41 | New typed passenger gets an account and a shared ride at the typed time | PASS | New passenger account created for Musu Bangura (079123456). First password: Pass@3456. Booked on KK-00075 from Main Gate |
| 42 | The new passenger can sign in with the first password | PASS |  |
| 43 | Typing 'kek' and 'compan' picks Kekeh and Company fleet | PASS |  |
