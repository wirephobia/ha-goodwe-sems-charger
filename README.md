# GoodWe SEMS+ EV Charger

Unofficial Home Assistant integration for a GoodWe EV charger (tested with the
GW22K-HCA-20) through the SEMS+ cloud.

- **Buttons:** Start charging, Stop charging
- **Sensors:** Charging power, Session energy, Session duration, Charging (on/off)

It uses the same calls as the SEMS+ website. GoodWe doesn't publish this API,
so it can stop working without warning. Your SEMS+ login is stored in Home
Assistant's config entry. Two-step sign-in isn't supported.

Install through HACS as a custom repository (Integration), restart, then add
"GoodWe SEMS+ EV Charger" and enter your SEMS+ email and password.
