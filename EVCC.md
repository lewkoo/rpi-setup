# evcc Setup Notes

evcc is deployed at:

```text
http://<pi-ip>:7070
```

The charger and energy devices are already visible in Home Assistant:

- Charger: ChargePoint CPH50
- Grid/PV/battery/load source: Solarman inverter
- EV energy archive: `sensor.ev_charging_energy_total`

Recommended initial policy, based on the existing Home Assistant automations:

- Do not charge when the grid is offline and inverter power-save mode is active.
- Prefer solar surplus charging.
- Keep a house battery reserve before EV charging.
- Pause/resume EV charging around the existing low-SoC threshold behavior.
- Let ChargePoint remain the source of charger start/stop/current-limit control.

Useful Home Assistant entities for evcc UI configuration:

- Grid power: `sensor.inverter_grid_power`
- PV power: `sensor.inverter_pv_power`
- Battery SoC: `sensor.inverter_battery`
- Battery power: `sensor.inverter_battery_power`
- House load: `sensor.inverter_load_power`
- Charger power: `sensor.cph50_power_output`
- Charger status: `sensor.cph50_charging_status`
- Charger cable: `sensor.cph50_charging_cable`
- Charger start: `button.cph50_start_charging`
- Charger stop: `button.cph50_stop_charging`
- Charger current limit: `select.cph50_charging_amperage_limit`

Configure this through the evcc UI rather than committing ChargePoint credentials
or Home Assistant tokens into the Ansible repo.
