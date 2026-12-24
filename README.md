**English** · [繁體中文](README.zh-TW.md)

# Which corner of my room am I in

`sensor.yui_room_zone` is a Home Assistant sensor that says kitchen, work desk, PC desk, bed, bathroom, home (place unknown) or away, for my one-room studio. The listeners are ESP32 boards that already had other jobs (light bar, desk panel, light controller, electricity-meter reader) plus a Raspberry Pi. They hear my phone's Bluetooth and watch how my body disturbs their WiFi.

The part that did not go as planned: adding the WiFi features to the phone's Bluetooth fingerprint made the match worse, 0.82 down to 0.48. WiFi now goes into a small tracker with memory instead.

![Zone accuracy: BLE alone 0.82, BLE plus WiFi features 0.62 and 0.48; a replay where the new tracker scored 0.95 against 0.61 for the classifier it replaced](docs/img/zone-accuracy.png)

Left: leave-one-visit-out on 85 manual labels, 2026-10-28. Right: a replay of the 11-03 to 11-13 logs; the two panels are not comparable. The raw labels are not in this repo, so these numbers come from the notes and commit messages and cannot be re-run from a clone.

## Who is listening

| Node | Day job | What it sends |
|---|---|---|
| `pcdesk` | light bar controller ([lightbar2mqtt](https://github.com/Hydr0neFN/lightbar2mqtt) ESP32-C3), under the PC desk | phone RSSI, WiFi CSI |
| `cyd` | [NLDeskCYD](https://github.com/Hydr0neFN/NLDeskCYD) touch panel, on top of the PC desk | phone RSSI, WiFi CSI |
| `workdesk` | [LightController](https://github.com/Hydr0neFN/LightController) ESP32-C3 at the work bench | phone RSSI, WiFi CSI |
| `kitchen` | [powermon](https://github.com/Hydr0neFN/powermon) ESP32-C3 by the electricity meter | phone RSSI, WiFi CSI |
| `nlpi` | Raspberry Pi under the bed | phone RSSI only |
| kitchenradar, neopixel | ESPHome D1 minis | WiFi link RSSI; kitchenradar also has a presence radar |
| PC | the computer I sit at | idle time and lock state, every 10 s |

The room is one long rectangle: kitchen and door at one end, window and bed at the other, PC desk and work bench facing each other near the bed end. The placement is bad in ways that matter. `pcdesk` sits in the back corner next to a power strip and is shadowed by my body when I sit down. `nlpi` lies on the floor in front of a metal radiator, next to the 2.4 GHz access point. So "the strongest anchor wins" does not work here.

## How a zone is decided

First match wins, top to bottom:

```mermaid
flowchart LR
  E["4 ESP32 anchors<br>phone RSSI + CSI"] --> M[("MQTT")]
  P["Pi<br>phone RSSI"] --> M
  M --> T["tracker on the Pi"]
  M --> F["fingerprint match"]
  T --> H["rule ladder in HA"]
  F --> H
  R["kitchen radar<br>PC idle time"] --> H
  H --> Z["yui_room_zone"]
```

| Order | If | Zone |
|---|---|---|
| 1 | PC unlocked and idle under 60 s | pc_desk |
| 2 | phone not at home | away |
| 3 | I was at the PC, it is unlocked, idle under 5 min, radar quiet | pc_desk (a pause is not leaving) |
| 4 | kitchen radar sees someone | kitchen, or bathroom beyond a set distance |
| 5 | no anchor hears the phone | home |
| 6 | the tracker's answer is fresh and confident enough | its zone |
| 7 | night, at home, nothing moving on the PC or radar, phone steady | bed |
| 8 | otherwise | nearest BLE fingerprint |

The two estimators behind rows 6 and 8:

- **Tracker** (`nlpi/presence-track`): a Gaussian naive Bayes over phone and watch RSSI plus CSI motion and stillness, trained on 7 days of rule-based labels, followed by a hidden Markov filter. The filter strongly prefers to leave me where I was until it sees a burst of motion on two or more nodes. A new zone replaces the old one at confidence 0.7, or after 2 minutes of being ahead.
- **Fingerprint** (the fallback): `calibrate.py --zone <z>` stores the median phone RSSI per node while I stand or sit in a zone, and HA picks the nearest one. `cyd` and `pcdesk` count double, `nlpi` is left out. WiFi features can be mixed in with `rp_feat_weight_db`, which is 0 (off).

`input_boolean.rp_csi_lead` switches the tracker off and leaves the fingerprint-only cascade. There is one exception to the ladder: at night, if the tracker says bed with confidence 0.7 or more, a silent phone does not send me "home", because a phone on the charger drops out for minutes.

## Calibrating

```bash
python calibrate.py --zone pc_desk   # also kitchen, work_desk, bed, bathroom; 60 s each
python calibrate.py --show
```

The broker address is written into `connect()` and the password comes from `pc-idle/mqtt-pass.local` (not in the repo). Carry the phone the way you normally do and keep others still. Redo every zone after moving an anchor, changing firmware or loading the IRK, and give a restarted node 5 minutes for its stationary filter.

## What went wrong on the way

- **I sat at the PC and was in the kitchen.** On 28 October, an 1800 W load and the kitchen light outvoted everything. Now power and light only count if the radar saw someone in the last 2 minutes. In a replay, kitchen rows fell from 603 to 486.
- **The zone jumped about every 45 s while I sat still.** Every tick was decided alone, with stale fingerprints and CSI calibrated from one visit. That is why the tracker exists. Its commit reports 3.8 zone changes per hour on the replay above.
- **Two MacBooks and an iPad advertise all day** from the desk. A filter drops any address whose signal stays within 6 dB for 5 minutes. A phone lying still looks the same, which is one reason to load the phone's IRK.
- **The watch mostly lies on a table at home**, so the fingerprint matcher ignores it for zones. The tracker does take its RSSI as one more feature.

## The signals

- **WiFi CSI**: each ESP32 pings the gateway at 25 Hz, reads the per-subcarrier channel amplitude of the replies and publishes a 1 s summary about twice a second to `presence/<node>/csi`. No extra gear on the access point.
- **BLE**: every anchor publishes the phone's RSSI to `presence/<node>/apple` every 3 s. With the phone's IRK loaded it follows the phone through its rotating private addresses ([how to get the IRK](docs/home-assistant.md)). Without it, it takes the strongest Apple advert that is not stationary, which includes visitors and neighbours.

## Limits

- CSI and link RSSI see motion. Sit still for a few minutes and they read an empty room; the phone and the PC idle time carry that case.
- BLE RSSI swings by 5 to 10 dB with the pocket and the body in the way. Expect flips at zone borders.
- The anchors share the 2.4 GHz band with everything else. If WiFi gets flaky, `csi_off` on the least useful node first.
- Automations ship switched off (`input_boolean.room_presence_automations`). The light bar and work desk rules act only once you turn it on.
- No second person, no direction, no identity beyond the phone.
- This is built around one room and one person. Read it for the method; it will not install on your house as is.

## Trying the parts that need no hardware

The filter, tracker, label-rule and CSI tests run on a laptop:

```bash
python nlpi/presence-track/test_tracker.py
python nlpi/test_stationary.py
python nlpi/test_zone_log.py
python tools/test_weak_labels.py
python nlpi/presence-csi/test_csi.py
```

## Where things are

- `csi/` the firmware CSI module, shared by all ESP32 anchors. The BLE and CSI hooks for the other repos are the `*.patch` and `*.diff` files at the root and in `lc-port/`.
- `ha/room_presence.yaml` the Home Assistant package: the cascade, the fingerprint matcher, the automations.
- `nlpi/` the Pi services: BLE scanner, tracker, calibration, label site, zone and power logs.
- `pc-idle/` the PC idle publisher. `tools/` build, OTA and evaluation scripts. `calibrate.py` fingerprint calibration from the PC.

More: [operations, rollback and bring-up log](docs/operations.md) · [firmware and nodes](docs/firmware.md) · [Home Assistant and data logs](docs/home-assistant.md) · [prior art](docs/prior-art.md)

The last change to the presence code published here is from 2026-11-14. The copy running at home has later changes (a sleep latch, 2026-11-27) that are not in this repo. MIT License, see [LICENSE](LICENSE).
