# Roborock FPV Controller

**English** · [Italiano](README.IT.md)

Drive your Roborock from a Windows PC using a PlayStation 4 DualShock 4 controller, with live camera video, a live floor plan and a game-style minimap. No Home Assistant, Android emulator, modified firmware or root access required.

![FPV with HUD minimap — illustrative mockup](docs/mockups/01-fpv-hud.png)

> Experimental community project, not affiliated with Roborock or Sony. The Qrevo Edge 2 is the model used for development and field tests. Other models are not confirmed. **Windows 10/11 x64 only in this release.**

## Quick start (no command line required)

1. Download the release ZIP and **extract all files** to a writable folder (for example `Documents\Roborock-FPV`). Do not run files from inside the ZIP or move Start.bat away from the folder.
2. Double-click `Start.bat` and select 16 (install/repair), or choose a mode directly to start setup if required. It finds normal 64-bit Python 3.12/3.13 or installs Python 3.12 through WinGet, creates an isolated `.venv`, installs dependencies and downloads the required go2rtc v1.10.0 from its official GitHub release. The archive is checked against the GitHub release's SHA-256 digest. Internet access is required. If a Windows installer prompt appears, read it and approve only the expected Python installation.
3. Connect the DualShock 4 by USB, or pair it via Bluetooth (hold PS + SHARE until the light flashes, then add a Bluetooth device in Windows). USB is recommended for the first test.
4. Select option 4 (robot information). Enter your Roborock account email and the code sent to your email. Select the robot if requested. This is the account already used in the official Roborock app; the robot must be set up there first.
5. In the official app, enable remote camera viewing and set up its security PIN/pattern. Close the app's live camera session. Select option 2 (camera only) to verify the video feed. Enter the **existing camera PIN**, not the email code.
6. Move the robot off its base using the official controls, stop any cleaning task, keep it in sight on a clear, level floor, and close the app's remote controls. Select option 1 (FPV driving). Type `DRIVE` when asked. With the triggers and steering at rest, press R1 once to arm. Drive gently at first.

Subsequent launches reuse the encrypted account session and camera PIN. No manual start of go2rtc is required. Closing the window or pressing Esc releases the program's sessions; the watchdog attempts recovery after crashes.

### Camera pattern conversion

If the app uses a 3×3 pattern, enter the corresponding digits in the order you trace your existing pattern, without spaces:

```text
  1   2   3
  4   5   6
  7   8   9
```

Your pattern is private. Do not send it to anyone. If it changes, select option 14 (reset camera PIN). A transport error does not necessarily mean the PIN is incorrect.

## Single launcher menu

Open `Start.bat` and enter an option number. The menu uses the Windows display language (Italian or English); option 17 switches languages. After a mode closes, press Enter to return to the menu.

| Option | Function |
|---|---|
| 1 | FPV driving + live map (recommended; experimental fan adjustment disabled) |
| 2 | Camera only |
| 3 | Live map only, no movement |
| 4 | Robot information and status |
| 5 | Vacuum-only FPV, experimental fan adjustment disabled |
| 6 | Configure vacuum-only without starting cleaning |
| 7 | Supervised mop detachment at dock |
| 8 | FPV with experimental suction adjustment |
| 9 | FPV diagnostic logging, experimental fan adjustment disabled |
| 10 | Stationary collision test |
| 11 | Experimental suction test |
| 12 | Select another robot |
| 13 | Sign in again |
| 14 | Reset camera PIN |
| 15 | Remove local saved session and PIN (confirmation required) |
| 16 | Install / repair dependencies |
| 17 | Switch menu language |
| 0 | Exit |

Modes use `Run.ps1` and the watchdog. Setup starts automatically when prerequisites are missing; option 16 allows manual repair. Option 1 retains driving, camera, minimap, collision alerts, docking and spot cleaning; it does not promise actual suction power adjustment.

## Controller

| DualShock 4 | Action |
|---|---|
| R1 | Arm/disarm RC (toggle). |
| R2 | Proportional forward throttle. |
| L2 | Proportional reverse throttle. |
| Left stick (horizontal) | Proportional steering; turn in place with both triggers released. |
| Circle | Stop RC or cancel a client-started autonomous task. |
| Triangle, hold 3 s | Leave RC and return to dock autonomously. |
| Cross (X), hold 3 s | Leave RC and start autonomous spot cleaning (model support required). |
| Touchpad / SHARE | Show/hide map. |
| OPTIONS | Switch between side map and HUD minimap. |
| D-pad left / right | Decrease/increase map size, 15–55%, in 5% steps. |
| L3 / R3 | Increase/decrease configured suction preset (experimental, stationary RC only; option 8). |
| D-pad down | Select Max+ preset (experimental, stationary RC only; option 8). |

Releasing all driving controls stops movement while leaving RC armed. Pressing both triggers together stops movement. The speed cap is 0.12 m/s. Do not rely on video, bump alerts or the watchdog as substitutes for physical supervision. If the controller disconnects, the window loses focus or video becomes stale, manual RC disarms. An autonomous return to dock or spot clean is not canceled merely because focus/video/controller is lost. Circle/Space explicitly cancels a task started by this client.

Keyboard: `M` map toggle, `Tab` HUD/side mode, `+`/`-` size, `F5` refresh, `Space` stop, `Esc` exit. `F8` then physical touchpad click learns the raw button if SDL exposes it; SHARE or M remains available if it does not. The side panel divider can also be dragged with the mouse. The map modes have independent sizes during the session.

## Interface previews

The images are **illustrative mockups**, not captures of a real home or robot. Camera image, map, pose and telemetry are fictional; layout is based on the actual SDL interface.

| Side-by-side map | Collision HUD |
|---|---|
| ![Side map mockup](docs/mockups/02-fpv-side.png) | ![Collision mockup](docs/mockups/03-collision.png) |

The map updates approximately every five seconds when active, depending on response time, and backs off on errors. Map polling is suspended on the dock after a final update, while lightweight status checks continue. When hidden, map requests are suspended. Map-only mode can monitor autonomous cleaning without sending movement commands. Robot pose is shown only if supplied by the device.

Collision alerts use the observed Edge 2 `adbumper_status` mapping (left/center/right). The red gradient highlights the corresponding edge and fades over 750 ms; controller vibration is best-effort. Rapid transient impacts can be missed by polling. Obstacle count changes are not necessarily collisions.

## Vacuum-only, mop detachment and suction limitations

1. In the official app, enable automatic mop removal if your robot supports it. Select vacuum-only. The robot must be on its dock for the detachment procedure.
2. Close other FPV modes and select option 7 (detach mops). Enter `DETACH` only while next to the robot and ready for it to move. It configures water off (`200`) and starts a short ordinary cleaning task so the firmware can detach the mops. When the robot has left the dock with the pads physically removed, press Enter to stop. Q/Esc cancels; timeout is approximately 60 seconds plus request latency. The program does not directly actuate the detachment mechanism. If it fails, use the official app. Never pull the mops while motors are moving.
3. Select option 8 (FPV with experimental suction adjustment) with the robot stationary and off the dock. When RC is armed but the robot is stationary, L3/R3/D-pad down select Quiet, Balanced, Turbo, Max or Max+. The program checks the vacuum-only configuration first.

**Known limitation:** the Edge 2 accepted preset changes and reported the new `fan_power`, including with mops detached, but actual turbine speed did not follow the requested preset in field tests. There is no confirmed manual fan-power override. The robot may use fixed RC suction; the controls are experimental. A preset acknowledgement is not proof of actual suction. Spot cleaning is autonomous, not equivalent to manual cleaning. Use option 1 or 5 to avoid experimental fan adjustment. Changes to cleaning settings persist on the robot; restore your normal vacuum/mop settings in the official app afterwards.

## Troubleshooting

- **Installer fails:** close all FPV/go2rtc instances, check Internet, select option 16 in the menu. If WinGet is unavailable, install normal x64 Python 3.12 or 3.13 from [python.org](https://www.python.org/downloads/windows/) and retry. Avoid Microsoft Store Python: Windows Job Object assignment can fail with `PermissionError`.
- **No video:** select option 2 (camera only) first. Close the phone app's live view and any separately started go2rtc. Ports 1984, 8554 and 8555 are local-only and must be free. Do not expose them on the Internet. Reset the camera PIN only if it really changed. If `go2rtc.exe` is missing, rerun setup.
- **No controller:** connect by USB, run `joy.cpl`, test the controller in Windows, and avoid competing controller emulation software if possible. Keep the FPV window focused while driving.
- **Watchdog error or unexpected exit:** check the `logs` folder. If remote release is not confirmed, use the official app or physical controls to stop the robot. Do not start a second remote session while recovery runs. Network failure, PC power loss or killing the watchdog itself can prevent remote cleanup.
- **Map not changing:** the robot supplies map data; availability and refresh cadence depend on firmware/network. F5 requests a refresh. Map-only does not start a cleaning task.
- **Account failure:** select option 13 (sign in again) only if the stored session is invalid/revoked. A timeout alone does not require reauth.
- **Diagnostic logs:** `logs/runtime-*.log`, `logs/watchdog-*.log`, and `logs/collision-*.jsonl`. Review before sharing; automatic redaction cannot guarantee removal of all sensitive data.

## Supported systems and architecture

Windows 10/11 x64, standard CPython 3.12/3.13, Internet access, a compatible Roborock account/device, camera-enabled robot for FPV, and SDL-recognized controller. A writable directory is required. No administrator privileges are normally needed for the app. Dependencies are installed in the local virtual environment, not globally.

This release is **not Linux/macOS compatible**: saved credentials use Windows DPAPI, recovery uses Windows Job Objects and `msvcrt`, and the video manager launches `go2rtc.exe`. Python, pygame-ce, aiortc and go2rtc have cross-platform components, but a proper port needs secure credential storage and equivalent crash-safe process/session supervision. Do not run `fpv.py` directly to bypass this.

Hybrid connection: LAN commands when supported, cloud fallback as provided by python-roborock; maps through the library's MQTT path, camera via go2rtc/WebRTC (P2P or relay depending on negotiation). Keep the official cloud service enabled. Session/PIN are encrypted per Windows user under `%LOCALAPPDATA%\RoborockFPV\session.dpapi`; no email OTP or account password is stored by this project. The watchdog uses session recovery journals in the same profile. No personal data is bundled with the release.

## Developer / PowerShell usage

```powershell
powershell -NoProfile -ExecutionPolicy Bypass -File .\Install.ps1
.\Run.ps1 drive -LiveMap -DisableSuction
.\Run.ps1 drive -LiveMap -VacuumOnly -DisableSuction
.\Run.ps1 drive -LiveMap -VacuumOnly -ExperimentalSuction
.\Run.ps1 drive -LiveMap -CollisionDebug -DisableSuction
.\Run.ps1 map
.\Run.ps1 video
.\Run.ps1 inspect
.\Run.ps1 vacuum-only -DetachMops
```

Always use `Run.ps1` or `Start.bat`, never bypass `supervisor.py`. Existing users can extract this release to a fresh folder; DPAPI session follows the Windows account. Close the previous instance before starting another. Menu option 16 refreshes the pinned go2rtc download. Source tests are included (see [validation](docs/VALIDATION.md)); mock tests do not establish hardware or native Windows compatibility.

Upstream projects: [python-roborock](https://github.com/Python-roborock/python-roborock), [go2rtc v1.10.0](https://github.com/AlexxIT/go2rtc/releases/tag/v1.10.0), [pygame-ce](https://pyga.me/), [aiortc](https://github.com/aiortc/aiortc). Third-party dependencies retain their respective licenses. This package does not assign a license to the project's own source code; the maintainer should choose one before publishing as open source.
