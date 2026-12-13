# Changelog

## 0.13.0 — dock emptying and default HUD
- Triangle/Y stops immediately, requests docking at 3 seconds and queues one dustbin emptying at 6 seconds.
- Fresh status confirmation before emptying, bounded wait, no automatic retry and explicit cancellation.
- Default minimap overlay at the second size step (20%).

## 0.12.0 — experimental two-way audio
- WebSocket WebRTC audio negotiation, playback and hold-to-talk; legacy video-only fallback.
- Local device and volume settings, ordinary robot voice volume and optional conversation speaker volume.
- Firmware privacy notices unchanged; audio hardware compatibility not yet verified.

## 0.11.4 — docking and throttle validation
- Rebase throttle confirmed working in an Edge 2 hardware test; short and legacy remain diagnostic CLI options.
- Triangle/Y stops immediately and disarms RC; hold for three seconds to request docking once. Releasing early leaves the robot stopped.
- Loss of focus, controller or video cancels an unconfirmed hold, not an already requested autonomous docking task.

## 0.11.3 — experimental throttle correction
- Rebase significant speed changes with a neutral command and a bounded expiry gap; keep RC armed.
- Optional short non-overlapping pulses and legacy scheduling for comparison.
- HUD reports requested and last acknowledged translation; diagnostics record throttle rebase events.
- Actual Edge 2 speed response still requires hardware testing.

## 0.11.2 — unified launcher
- One Start.bat menu, Italian/English; recommended modes first.
- Default menu driving disables experimental suction adjustments; experimental modes remain accessible.
- Version-independent README files and updated quick start.
- No changes to application control logic or watchdog.

## 0.11.1 — full release packaging
- Full source distribution, bilingual README, illustrative interface mockups.
- New automated Windows installer and double-click launchers.
- Fixed go2rtc release v1.10.0; archive integrity checked at installation time.
- Existing DPAPI session compatible with previous project copies.
- Core application unchanged from 0.11.1 hotfix (except packaging).

## 0.11.1 — application hotfix
- Preserve client-started autonomous docking and spot cleaning when focus, controller or video is lost; retain manual RC disarm and explicit stop.

## Earlier milestones
- 0.11: vacuum-only preparation and supervised automatic mop detachment.
- 0.10: directional bumper HUD and experimental fan preset controls.
- 0.9.x: diagnostic trace, Windows watchdog, recovery journal, faster collision polling.
- 0.8: transparent HUD minimap; 0.7: proportional forward/reverse throttle.
- 0.6: adaptive map polling; 0.5: RC toggle and adjustable map.
- 0.4: automatic go2rtc and camera authorization; 0.3: DPAPI session and MQTT event loop fix.
- 0.2: map rendering; 0.1: original FPV prototype.
