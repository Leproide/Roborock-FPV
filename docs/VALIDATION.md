# Validation / Validazione

## Current update: docking + emptying and default HUD

- Reconstructed the previous source from the release and successive patches (including the installer filename fix).
- `python -m unittest discover -v`: 132 tests passed in the Linux build environment, including fresh-status gating, one-shot dispatch, cancellation, timeout, hold timing and default map size.
- Python compilation and patch applicability checked. No Windows/gamepad or physical dust collection test performed; firmware acceptance and status transitions require a supervised test.
- The confirmed six-second request is kept only in the running client; exiting cancels any future unsent emptying command.

## Historical packaging validation

Build: full source distribution with the unified launcher menu. The core is based on the previously validated v0.11.1 application.

## Prior full release validation (application core)

- `python -m unittest discover -v`: **95 tests passed**, Python 3.13, Linux build environment.
- Python source compilation and launcher/mode consistency checks.
- Archive integrity and completeness checks; interface preview images checked visually.

The tests use mocks/fakes and do not require a physical Roborock or an account. They exercise application logic, not the native Windows API. The application core is unchanged from the v0.11.1 hotfix.

## Unified launcher validation

- Static check of all 15 application mode mappings against `Run.ps1` and both README menus.
- Python source compilation and archive integrity checks; application source unchanged except the version constant.
- The 95-test suite result above refers to the previous full release; it was not rerun for this packaging-only change.

## Not executed here

- End-to-end `Start.bat`/`Menu.ps1`/PowerShell execution, WinGet installation and go2rtc download on Windows.
- Native Windows DPAPI / Job Object tests, real controller and camera playback on this packaged release.
- Physical docking after the focus-loss fix, actual RC suction adjustment (known limitation).
- Linux/macOS runtime compatibility: not supported by this release.

The installer checks Python architecture/type, pip dependency health and imports, and validates the downloaded go2rtc archive against GitHub's published digest **at installation time**. No downloaded executable or virtual environment is embedded in the ZIP.

## Re-run application tests

After installation, from the project directory:

```powershell
.\.venv\Scripts\python.exe -m unittest discover -v
```

These are simulated software checks, not a substitute for supervised field tests.
