# Changelog

## 1.4.0

- Add eight read-only module diagnostics, enabled by default when available. Latitude and longitude may be recorded in HA history. Sample raw mode alongside HVAC mode every 15 seconds.

## 1.3.0

- Automatically use Gree V2 on V3.4.M / U-WB05RT13 1.45. Existing V1 configurations continue to work. No firmware is installed by this integration.

## 1.2.0

- Poll TemSen, EnvTem and DFPoint together on the 15-second cycle.
- Add two parallel half-degree estimates without changing existing readings or controls.

## 1.1.0

- Automatically enable changing raw sensors, with an opt-out under Configure.
- Persist discovered field names across reloads. Respect manual disables and leave controls untouched.

## 1.0.0

- Initial MHP7400 local integration with English and Finnish setup.
- Read-only mode, diagnostics, raw sensors and change tracking.
- Opt-in climate, switches, selects and humidity target with readback.
- HACS custom repository installation and release updates.
