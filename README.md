# Roborock FPV Controller

**English** · [Italiano](README.IT.md)

Drive your Roborock like an RC vehicle using a gamepad and a Windows PC. Watch the live camera feed, follow your robot on the map and see directional collision alerts directly on screen.

![FPV with HUD minimap — illustrative mockup](docs/mockups/01-fpv-hud.png)

No Home Assistant, Android emulator, root access or modified firmware required.

## Features

- Proportional throttle, reverse and steering with a gamepad.
- Live FPV video, adjustable HUD minimap or side-by-side map.
- Directional collision alerts and controller vibration where supported.
- Return to dock and autonomous spot cleaning from the controller.
- Camera-only and map-only modes, including monitoring autonomous cleaning.
- Vacuum-only setup and supervised automatic mop detachment on compatible robots.
- Encrypted login and camera PIN storage, automatic video server management and a watchdog for session cleanup.
- One launcher with an English or Italian menu and automatic installation.

## Compatibility

- **Windows 10/11 x64.** Linux and macOS are not supported yet: secure credential storage and process supervision currently use Windows-specific APIs.
- **Roborock Qrevo Edge 2:** used for development and field testing. Other models may work, but have not been verified. FPV requires a supported camera.
- **Gamepads:** tested with the PS4 controller (DualShock 4). Xbox, PS5 (DualSense) and other SDL-compatible gamepads are expected to work if their buttons, sticks and analog triggers are correctly mapped. These controllers have not been field-tested. Touchpad and vibration support depend on the device and driver.

## Getting started

1. Open [Releases](../../releases/latest), download **Source code (zip)** and extract the entire archive to a writable folder.
2. Double-click `Start.bat` and select **4 — Robot information / status**. Missing dependencies are installed automatically. Internet access is required. If prompted to install Python, approve the expected installation.
3. Sign in with the email address used in the official Roborock app and enter the verification code received by email. Select your robot if requested.
4. Enable remote camera viewing in the official app and set its security PIN or pattern if necessary. Close the app's live camera session. Select **2 — Camera only** and enter the existing camera PIN to test video.
5. Connect a gamepad by USB or Bluetooth. USB is recommended for the first test.
6. Move the robot off its dock using the official controls, stop any cleaning task and close the app's remote controls. Select **1 — FPV driving + live map**. Keep the robot in sight on a clear, level floor, type `DRIVE` when prompted, then press the right shoulder button once to arm it.

Your login and PIN are stored locally using Windows encryption. You do not need to enter them every time or launch go2rtc manually.

### Camera pattern

If your camera uses a graphical pattern, enter the corresponding digits in the order you trace it, without spaces:

```text
  1   2   3
  4   5   6
  7   8   9
```

Do not share your PIN or pattern. Use menu option 14 if it changes.

## Launcher

All modes are available from `Start.bat`. Close a mode and press Enter to return to the menu.

| Option | Mode |
|---|---|
| **1** | FPV driving + live map (recommended) |
| **2** | Camera only |
| **3** | Live map only |
| **4** | Robot information / status |
| 5 | Vacuum-only FPV |
| 6 | Configure vacuum-only, without movement |
| 7 | Detach mops at the dock |
| 8 | FPV with experimental suction adjustment |
| 9 | FPV with diagnostic logging |
| 10 | Stationary collision test |
| 11 | Experimental suction test |
| 12 | Select another robot |
| 13 | Sign in again |
| 14 | Reset camera PIN |
| 15 | Remove saved local session and PIN |
| 16 | Install / repair dependencies |
| 17 | Switch menu language |
| 18 | Audio devices and volumes |
| 19 | Robot general voice volume |
| 20 | FPV without audio (fallback) |
| 21 | Camera only without audio (fallback) |
| 0 | Exit |

## Gamepad controls

| Action | PlayStation | Xbox |
|---|---|---|
| Arm / disarm | R1 | RB |
| Accelerate | R2 | RT |
| Reverse | L2 | LT |
| Steer / turn in place | Left stick ↔ | Left stick ↔ |
| Stop | Circle | B |
| Stop / dock (3 s) / dock + empty (6 s) | Triangle | Y |
| Spot cleaning (hold 3 s) | Cross (X) | A |
| Show / hide map | Touchpad / SHARE or Create | View / Back |
| HUD / side map | OPTIONS | Menu / Start |
| Map size | D-pad ← / → | D-pad ← / → |
| Push-to-talk (hold) | L1 | LB |
| Listen on/off | D-pad ↑ | D-pad ↑ |
| Increase suction* | L3 | Left stick click |
| Decrease suction* | R3 | Right stick click |
| Max+ suction* | D-pad ↓ | D-pad ↓ |

\* Experimental: option 8 only, with the robot armed but stationary. Xbox labels are the equivalent SDL mappings, not a guarantee of tested compatibility.

Release the triggers and center the stick to stop without disarming. With both triggers released, the stick rotates the robot in place. Pressing both triggers together stops movement. Driving speed is capped at 0.12 m/s. Loss of focus, controller or video disarms manual driving, but does not intentionally cancel an autonomous return to dock or spot clean. Circle / B or Space stops a client-started task explicitly.

Triangle / Y stops manual driving immediately and disarms RC; hold for 3 seconds to request docking, or keep holding the same button for 6 seconds to request docking plus one dustbin emptying. Releasing before 3 seconds leaves the robot stopped; releasing between 3 and 6 seconds leaves only docking active. The client must remain open until the emptying request is sent. Emptying requires fresh docked status and may be refused by the firmware; Circle/B or Space cancels pending emptying and requests a stop. A running automatic emptying cycle is not duplicated. The default throttle correction was tested on the Qrevo Edge 2; alternative motion modes are for diagnostics only.

Keyboard shortcuts: `M` toggle map, `Tab` switch map layout, `+` / `-` resize, `F5` refresh map, `Space` stop, `Esc` exit. If your touchpad click is not recognized, use SHARE/Create, View/Back or M instead. Press F8 and click the touchpad to learn a raw button when the driver exposes it. The side map divider can also be dragged with the mouse.

## Two-way audio (experimental)

FPV and camera modes negotiate audio over WebRTC. Hold L1/LB (or T) to talk; press D-pad up (or U) to toggle listening. In camera-only mode use T and U. The PC microphone opens only during push-to-talk and closes on release or focus loss; playback is temporarily muted during talk to reduce feedback. No audio is recorded to disk.

Option 18 configures audio devices, PC playback volume and optional robot conversation speaker volume. Option 19 adjusts general robot voice volume, not camera-specific notices. Firmware privacy notices are unchanged. If audio fails, use options 20/21 or `-NoAudio`. Edge 2 audio has not yet been hardware-tested. Headphones are recommended.

## Interface previews

| Side-by-side map | Directional collision alert |
|---|---|
| ![Side map mockup](docs/mockups/02-fpv-side.png) | ![Collision mockup](docs/mockups/03-collision.png) |

All images are illustrative mockups, not actual screenshots. The driving view starts with the HUD minimap at 20% (second size step). HUD and side map sizes are independently adjustable from 15% to 55% in 5% steps. The map refreshes roughly every five seconds when active and suspends periodic map requests at the dock or when hidden. The robot's firmware and network determine actual map availability and update frequency. Rapid collisions may be missed by polling.

## Vacuum-only and mop detachment

For vacuum-only operation use option 5 or 6. To detach the mops automatically, enable the corresponding setting in the official app on a compatible robot and place it on the dock. Select option 7, stay beside the robot and type `DETACH`. The program starts an ordinary vacuum-only task so the firmware can handle the mechanism. Press Enter once the robot has left the dock without its mops (Q/Esc cancels; timeout approximately 60 seconds plus request latency). Never pull the mops while motors are moving.

**Experimental suction adjustment:** option 8 can change the configured suction preset, but on the Edge 2 the actual turbine speed did not follow the requested preset during RC, even with mops detached. The feature is not a verified manual fan-power override. Option 1 and 5 disable experimental fan adjustment. Spot cleaning is autonomous. Restore your normal cleaning settings in the official app if necessary.

## Troubleshooting

- **Installation:** select option 16. If WinGet is unavailable, install standard 64-bit Python 3.12 or 3.13 from [python.org](https://www.python.org/downloads/windows/). Avoid Microsoft Store Python, which can cause watchdog permission errors.
- **No video:** test option 2 first. Close the official app's camera session and any separately started go2rtc instance. Local ports 1984, 8554 and 8555 must be free; do not expose them to the Internet.
- **No gamepad:** try USB and verify the device with `joy.cpl`. The controller must be recognized as an SDL gamepad; a generic joystick or an unmapped controller may not work. Avoid competing controller emulators.
- **Session or PIN:** use option 13 only if your session is invalid, and option 14 if the camera PIN changed. A network timeout does not necessarily mean invalid credentials.
- **Crash or remote session still active:** check the `logs` folder. If session release is not confirmed, use the official app or physical controls to stop the robot. Do not start another session while recovery runs. Network failure, power loss or killing the watchdog can prevent remote cleanup.

Keep the robot in sight while driving. Video, collision alerts and automatic recovery are not substitutes for supervision. Review diagnostic logs for private data before sharing them.

## Technical details

The project uses python-roborock, pygame-ce/SDL, aiortc and go2rtc. Commands prefer LAN where supported, with cloud fallback; map retrieval uses MQTT and video uses WebRTC (P2P or relay). The official cloud remains available. Account session and camera PIN are encrypted in `%LOCALAPPDATA%\RoborockFPV\session.dpapi`; email OTPs and account passwords are not stored.

For advanced users, run from the project directory:

```powershell
.\Run.ps1 drive -LiveMap -DisableSuction
.\Run.ps1 video
.\Run.ps1 map
.\Run.ps1 inspect
.\Run.ps1 drive -LiveMap -VacuumOnly -ExperimentalSuction
```

Always use `Start.bat` or `Run.ps1` to preserve watchdog protection. For updates, extract the latest GitHub release into a new folder and close any older instances first. Saved sessions follow the Windows user. See [validation notes](docs/VALIDATION.md) for software test details; these do not guarantee hardware compatibility.

Community project, not affiliated with Roborock or any controller manufacturer. Upstream projects: [python-roborock](https://github.com/Python-roborock/python-roborock), [go2rtc](https://github.com/AlexxIT/go2rtc), [pygame-ce](https://pyga.me/), [aiortc](https://github.com/aiortc/aiortc). Third-party dependencies retain their respective licenses.
