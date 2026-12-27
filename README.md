# Mill Heat Pump Local

Local Home Assistant integration for the Mill Compact Pro WiFi 7400 W (MHP7400) with a Gree V1 or V2 Wi-Fi controller (tested with U-WB05RT13 firmware 1.16 and 1.45). Uses unicast UDP 7000 on your LAN. No cloud account. Independent community project.

[Add to HACS](https://my.home-assistant.io/redirect/hacs_repository/?owner=z3roq&repository=mill-heat-pump-local&category=integration) · [Releases](https://github.com/z3roq/mill-heat-pump-local/releases) · [Issues](https://github.com/z3roq/mill-heat-pump-local/issues)

## Installation and updates

1. Install [HACS](https://www.hacs.xyz/docs/use/) and open the link above. Alternatively, in HACS open **⋮ → Custom repositories** and add `https://github.com/z3roq/mill-heat-pump-local` as **Integration**.
2. Download the latest release and restart Home Assistant. Use Home Assistant 2026.6 or newer. The test target is 2026.12.2.
3. Open **Settings → Devices & services → Add integration → Mill Heat Pump Local**. Enter the local IPv4 address. A DHCP reservation is recommended. To update a changed address, add the same unit again. Its MAC identifies the existing entry.
4. Start in read-only mode. Enable controls under **Configure** when ready. Keep only one automation system in charge of the pump.
5. HACS tracks GitHub releases through an update entity. Install available versions in **Settings → Updates**, then restart Home Assistant. To roll back, use HACS to redownload a previous release and restart.

## Asennus suomeksi

Lisää yllä oleva GitHub-osoite HACSissa mukautettuna integraationa. Lataa julkaisu ja käynnistä Home Assistant uudelleen. Valitse **Asetukset → Laitteet ja palvelut → Lisää integraatio → Mill Heat Pump Local**. Syötä pumpun paikallinen IPv4-osoite. Ohjaus otetaan käyttöön integraation asetuksista. Päivitykset tulevat HACSin kautta Home Assistantin päivitysnäkymään.

## Module diagnostics (1.4.0)

Eight read-only sensors are enabled by default when reported. Lowercase `mode` is sampled alongside HVAC `Mod` every 15 seconds. Its meaning is unconfirmed. The full cycle samples `brand`, `country`, `lat`, `lon`, `model`, `rssi` (dBm) and `time` (raw device clock). Zero can be a placeholder.

**Privacy:** Latitude and longitude may reveal location in Home Assistant history, backups and exports. Disable these sensors or exclude them from Recorder if needed.

## Half-degree estimates (1.2.0)

TemSen and EnvTem each have a separate experimental temperature sensor. Every fast poll requests both values and DFPoint together. The estimates add 0.5 °C when DFPoint is 2 and zero when it is 0. Missing or unexpected fractions give an unknown reading. The association is stronger for EnvTem. Use these for comparison until confirmed on your hardware. The original readings and climate controls are unchanged. [Protocol discussion](https://github.com/cmroche/greeclimate/issues/280).

## What to look for

- Room (TemSen), alternative indoor (EnvTem) and outdoor (TemsSenOut) temperatures use the MHP7400 offset of 40. The two indoor readings can differ in heating mode.
- Key readings including Defrost and error status refresh about every 15 seconds. The full list of 309 named fields is queried about once a minute. The protocol does not enumerate every possible firmware field.
- **Changed fields since setup** lists observed changes in its fields attribute. Reloading resets the session list. The discovered_fields attribute retains discoveries across restarts. Download the integration diagnostics for a current snapshot. Device name, cloud host and bc are excluded. Review diagnostics before sharing.
- Since 1.1.0, a change between valid polls enables the corresponding integration-disabled raw sensor by default. HA reloads the entry after about 30 seconds. History starts when the sensor becomes active. User-disabled sensors and controls are untouched. Disable this in Configure to stop further activations. Re-enabling includes previous discoveries. To graph a specific field manually, open the device, show disabled entities and enable its **Raw** sensor. Raw zero may be a placeholder. Defrost, DFPoint, CpsTem and energy counters have no confirmed interpretation on this model. Compressor frequency and coil temperatures were absent on the test unit.
- Controls include power, mode, 16–30 °C target, 8 °C Away heating, fan, both swing axes, boost, eco (cooling), sleep, quiet, panel light, health, fresh air and X-Fan. Some modes restrict available settings.
- Optional controls for beeps, automatic display lighting, UV-C, direct airflow, child lock, cleaning, auxiliary heat, sleep programs and humidity start disabled. Only enable functions documented for your hardware. Acknowledged settings do not prove physical support. The integration checks requested values by reading them back. A failed check can mean a partial change. Verify the unit before retrying.
- Hardware checks covered status reads and a reversible panel light command. Other writes need device-specific testing. Unknown fields, firmware and network settings are read-only.

## Development

The workflow runs protocol tests and boots Home Assistant with a simulated pump. The HACS check skips the external brands registration for this custom repository. Release maintainers update manifest.json and CHANGELOG.md together, merge through a PR, then publish a GitHub release tagged with the same version.

Protocol references include [hass-gree/gree-climate](https://github.com/hass-gree/gree-climate/blob/master/docs/protocol.md) and its [property names](https://github.com/hass-gree/gree-climate/blob/master/custom_components/gree_custom/aiogree/api.py). MIT license.
