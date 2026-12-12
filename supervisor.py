"""External supervisor. No SDL/aiortc imports in this process."""
import ctypes as C
from ctypes import wintypes as W
import datetime as dt
import os
from pathlib import Path
import signal
import subprocess
import sys
import tempfile
import time
from recovery_state import ENV, pending, read
from version import VERSION

ROOT = Path(__file__).resolve().parent


class BasicLimits(C.Structure):
    _fields_ = [('PerProcessUserTimeLimit', C.c_int64), ('PerJobUserTimeLimit', C.c_int64),
                ('LimitFlags', W.DWORD), ('MinimumWorkingSetSize', C.c_size_t),
                ('MaximumWorkingSetSize', C.c_size_t), ('ActiveProcessLimit', W.DWORD),
                ('Affinity', C.c_size_t), ('PriorityClass', W.DWORD), ('SchedulingClass', W.DWORD)]


class IoCounters(C.Structure):
    _fields_ = [(name, C.c_uint64) for name in ('ReadOperationCount','WriteOperationCount','OtherOperationCount',
                                                 'ReadTransferCount','WriteTransferCount','OtherTransferCount')]


class ExtendedLimits(C.Structure):
    _fields_ = [('BasicLimitInformation', BasicLimits), ('IoInfo', IoCounters),
                ('ProcessMemoryLimit', C.c_size_t), ('JobMemoryLimit', C.c_size_t),
                ('PeakProcessMemoryUsed', C.c_size_t), ('PeakJobMemoryUsed', C.c_size_t)]


class Job:
    def __init__(self):
        self.k = C.WinDLL('kernel32', use_last_error=True)
        k = self.k
        k.CreateJobObjectW.argtypes = [C.c_void_p, W.LPCWSTR]
        k.CreateJobObjectW.restype = W.HANDLE
        k.SetInformationJobObject.argtypes = [W.HANDLE, C.c_int, C.c_void_p, W.DWORD]
        k.SetInformationJobObject.restype = W.BOOL
        k.AssignProcessToJobObject.argtypes = [W.HANDLE, W.HANDLE]
        k.AssignProcessToJobObject.restype = W.BOOL
        k.TerminateJobObject.argtypes = [W.HANDLE, W.UINT]
        k.TerminateJobObject.restype = W.BOOL
        k.OpenProcess.argtypes = [W.DWORD, W.BOOL, W.DWORD]
        k.OpenProcess.restype = W.HANDLE
        k.IsProcessInJob.argtypes = [W.HANDLE, W.HANDLE, C.POINTER(W.BOOL)]
        k.IsProcessInJob.restype = W.BOOL
        k.CloseHandle.argtypes = [W.HANDLE]
        k.CloseHandle.restype = W.BOOL
        self.handle = k.CreateJobObjectW(None, None)
        if not self.handle:
            raise C.WinError(C.get_last_error())
        info = ExtendedLimits()
        info.BasicLimitInformation.LimitFlags = 0x2000  # KILL_ON_JOB_CLOSE
        if not k.SetInformationJobObject(self.handle, 9, C.byref(info), C.sizeof(info)):
            err = C.get_last_error()
            self.close()
            raise C.WinError(err)

    def assign(self, proc):
        if not self.k.AssignProcessToJobObject(self.handle, int(proc._handle)):
            raise C.WinError(C.get_last_error())

    def assign_pid(self, pid):
        # Windows venv python.exe can spawn the real interpreter before assignment.
        h = self.k.OpenProcess(0x0100 | 0x0001 | 0x0400, False, pid)
        if not h:
            raise C.WinError(C.get_last_error())
        try:
            inside = W.BOOL()
            if not self.k.IsProcessInJob(h, self.handle, C.byref(inside)):
                raise C.WinError(C.get_last_error())
            if not inside.value and not self.k.AssignProcessToJobObject(self.handle, h):
                raise C.WinError(C.get_last_error())
        finally:
            self.k.CloseHandle(h)

    def terminate(self):
        if self.handle and not self.k.TerminateJobObject(self.handle, 1):
            raise C.WinError(C.get_last_error())

    def close(self):
        if self.handle:
            self.k.CloseHandle(self.handle)
            self.handle = None


def run_worker(gate, argv):
    # No robot connection or child process until parent has assigned our job.
    gate = Path(gate)
    pidfile = gate.with_suffix(".pid")
    temporary = pidfile.with_suffix(".tmp")
    temporary.write_text(str(os.getpid()), encoding="ascii")
    os.replace(temporary, pidfile)
    deadline = time.monotonic() + 15
    while not gate.exists():
        if time.monotonic() >= deadline:
            return 1
        time.sleep(.05)
    sys.argv = [str(ROOT / 'fpv.py'), *argv]
    from fpv import run_cli
    run_cli()
    return 0


def run_recovery(journal, log):
    env = os.environ.copy()
    env[ENV] = str(journal)
    # Separate from terminated Job; no GUI or authentication prompts.
    proc = subprocess.Popen([sys.executable, '-u', str(ROOT/'recover_session.py')], cwd=ROOT,
                            env=env, stdin=subprocess.DEVNULL, stdout=log, stderr=log,
                            creationflags=subprocess.CREATE_NEW_PROCESS_GROUP)
    try:
        return proc.wait(timeout=65)
    except subprocess.TimeoutExpired:
        proc.kill()
        proc.wait()
        print('Recovery timed out.', file=log, flush=True)
        return 1


def supervise(argv):
    if sys.platform != 'win32':
        raise RuntimeError('Windows supervisor requires Windows')
    import msvcrt
    base = Path(os.environ['LOCALAPPDATA']) / 'RoborockFPV' / 'recovery'
    base.mkdir(parents=True, exist_ok=True)
    # Serialize our own sessions, including recovery, across project copies.
    with (base/'supervisor.lock').open('a+b') as lock:
        lock.seek(0, 2)
        if lock.tell() == 0:
            lock.write(b'0'); lock.flush()
        lock.seek(0)
        try:
            msvcrt.locking(lock.fileno(), msvcrt.LK_NBLCK, 1)
        except OSError:
            print('Another Roborock FPV instance is active. Close it first.')
            return 1
        run = Path(tempfile.mkdtemp(prefix='run-', dir=base))
        journal, gate = run/'intent.json', run/'ready'
        directory = ROOT/'logs'; directory.mkdir(exist_ok=True)
        path = directory/('watchdog-'+dt.datetime.now().strftime('%Y%m%d-%H%M%S-%f')+'.log')
        env = os.environ.copy(); env[ENV] = str(journal)
        code = 1; proc = None; job = None; assigned = False
        with path.open('w', encoding='utf-8', buffering=1) as log:
            print(f'Roborock FPV {VERSION} watchdog active.', flush=True)
            print('Watchdog log:', path, flush=True)
            print(f'Roborock FPV {VERSION} watchdog started', file=log, flush=True)
            try:
                job = Job()
                proc = subprocess.Popen([sys.executable, '-u', str(ROOT/'supervisor.py'), '--worker', str(gate), *argv],
                                        cwd=ROOT, env=env, creationflags=subprocess.CREATE_NEW_PROCESS_GROUP)
                job.assign(proc); assigned = True
                # Assign the actual interpreter too, not only the venv redirector.
                pidfile = gate.with_suffix(".pid")
                deadline = time.monotonic() + 10
                while not pidfile.exists():
                    if proc.poll() is not None or time.monotonic() >= deadline:
                        raise RuntimeError("Worker handshake failed")
                    time.sleep(.05)
                job.assign_pid(int(pidfile.read_text(encoding="ascii")))
                gate.touch()
                code = proc.wait()
            except KeyboardInterrupt:
                code = 130
                print('Interrupted: watchdog cleanup.', flush=True)
            except Exception as exc:
                print('Watchdog startup/wait:', type(exc).__name__, file=log)
                print('Watchdog error:', type(exc).__name__, flush=True)
            finally:
                # Repeated Ctrl+C must not interrupt cleanup. Closing console or killing
                # supervisor itself is still outside the remote recovery guarantee.
                old = signal.signal(signal.SIGINT, signal.SIG_IGN)
                try:
                    if job:
                        if assigned:
                            try: job.terminate()
                            except OSError as exc: print('Job termination:', type(exc).__name__, file=log)
                        job.close()
                    if proc is not None and proc.poll() is None:
                        proc.kill()
                        proc.wait(timeout=5)
                    print(f'Worker exit: {code} (0x{code & 0xffffffff:08x}); owned process tree closed.', file=log)
                    if pending(journal):
                        print('Watchdog: recovering outstanding robot session...', flush=True)
                        result = run_recovery(journal, log)
                        if result or pending(journal):
                            print('WARNING: remote release not confirmed. Check robot/app. See', path, flush=True)
                            if code == 0: code = 1
                        else:
                            print('Watchdog: outstanding session cleanup confirmed.', flush=True)
                    else:
                        print('No outstanding remote session.', file=log)
                    if not pending(journal):
                        journal.unlink(missing_ok=True); gate.unlink(missing_ok=True)
                        gate.with_suffix(".pid").unlink(missing_ok=True)
                        gate.with_suffix(".tmp").unlink(missing_ok=True)
                        journal.with_suffix(".tmp").unlink(missing_ok=True)
                        run.rmdir()
                except Exception as exc:
                    print('Recovery failure:', type(exc).__name__, file=log)
                    print('WARNING: cleanup incomplete; check robot/app. See', path, flush=True)
                    if code == 0: code = 1
                finally:
                    signal.signal(signal.SIGINT, old)
        return code


if __name__ == '__main__':
    if len(sys.argv)>2 and sys.argv[1]=='--worker':
        sys.exit(run_worker(sys.argv[2], sys.argv[3:]))
    sys.exit(supervise(sys.argv[1:]))
