#!/usr/bin/env python3
"""Run a single mobile QA loadout at a time on this Mac."""

import argparse
from contextlib import ExitStack, contextmanager
import fcntl
import json
import os
from pathlib import Path
import signal
import subprocess
import sys
import tempfile
import threading
import time
from urllib.error import URLError
from urllib.request import urlopen

ROOT = Path(__file__).resolve().parent
FIXTURES = ROOT / "backend-fixtures"
FLUTTER = ROOT / "toolchains/flutter/bin/flutter"
SDK = Path(os.environ.get("ANDROID_SDK_ROOT", Path.home() / "Library/Android/sdk"))
ADB = SDK / "platform-tools/adb"
EMULATOR = SDK / "emulator/emulator"
ANDROID_PORT = 5584
IOS_DEFAULT = ""  # empty = first booted simulator, else first available iPhone; or set QA_IOS_DEVICE
# Example loadouts (app key -> local backend port, readiness path). Replace with your own apps.
LOADOUTS = {
    "dify": (18083, "/console/api/setup"),  # Compose stack, started outside this runner
    "n8n": (15679, "/healthz/readiness"),
    "deerflow": (18082, "/health"),
    "hermes": (18080, "/openapi.json"),
    "openhands": (18081, "/server_info"),
}
PLATFORMS = ("ios", "android")
PROBE = r"""
import 'dart:convert';
import 'dart:io';

import 'package:flutter_test/flutter_test.dart';
import 'app_smoke_test.dart' as smoke;

void main() {
  smoke.main();
  testWidgets('virtual device reaches its disposable backend', (tester) async {
    final status = await tester.runAsync(backendStatus);
    expect(status, matches(r'^HTTP/1\.[01] 200(?: |$)'));
  });
}

Future<String> backendStatus() async {
  final endpoint = Uri.parse(const String.fromEnvironment('QA_BACKEND_HEALTH'));
  final socket = await Socket.connect(
    endpoint.host,
    endpoint.port,
    timeout: const Duration(seconds: 8),
  );
  try {
    socket.write(
      'GET ${endpoint.path} HTTP/1.1\r\n'
      'Host: ${endpoint.authority}\r\nConnection: close\r\n\r\n',
    );
    await socket.flush();
    return await socket
        .cast<List<int>>()
        .transform(utf8.decoder)
        .transform(const LineSplitter())
        .first
        .timeout(const Duration(seconds: 12));
  } finally {
    socket.destroy();
  }
}
"""


def stop_process(process):
    """Terminate the process group created by this runner."""
    try:
        os.killpg(process.pid, signal.SIGTERM)
    except ProcessLookupError:
        return
    try:
        process.wait(timeout=10)
    except subprocess.TimeoutExpired:
        os.killpg(process.pid, signal.SIGKILL)
        process.wait()


def run(args, *, cwd=None, env=None, timeout=120, capture=False, log=None):
    with subprocess.Popen(
        args, cwd=cwd, env=env, start_new_session=True, text=True,
        stdout=subprocess.PIPE if capture or log else None,
        stderr=subprocess.STDOUT if log else subprocess.DEVNULL if capture else None,
    ) as process:
        if log:
            def record():
                with log.open("w") as output:
                    for line in process.stdout:
                        output.write(line)
                        output.flush()
                        print(line, end="", flush=True)

            logger = threading.Thread(target=record)
            logger.start()
        try:
            if log:
                process.wait(timeout=timeout)
            else:
                output, _ = process.communicate(timeout=timeout)
        except BaseException:
            stop_process(process)
            raise
        finally:
            if log:
                logger.join()
        if process.returncode:
            raise subprocess.CalledProcessError(process.returncode, args)
        return output.strip() if capture else None


def wait_for(label, predicate, seconds):
    deadline = time.monotonic() + seconds
    while time.monotonic() < deadline:
        if predicate():
            return
        time.sleep(2)
    raise RuntimeError(f"Timed out waiting for {label}")


def healthy(url):
    try:
        with urlopen(url, timeout=3) as response:
            return response.status == 200
    except (URLError, TimeoutError, OSError):
        return False


def backend(stack, app, probe_url, log_dir):
    # n8n and Dify run as externally managed containers; the runner only waits for them.
    if app not in ("n8n", "dify") and not healthy(probe_url):
        env = os.environ.copy()
        env["DO_NOT_TRACK"] = "1"
        if app == "hermes":
            cwd = FIXTURES / "hermes/source"
            env["HERMES_HOME"] = str(cwd.parent / "state")
            command = [".venv/bin/hermes", "serve", "--host", "127.0.0.1",
                       "--port", "18080", "--skip-build"]
        elif app == "openhands":
            cwd = FIXTURES / "openhands"
            env["SESSION_API_KEY"] = (cwd / "session-key").read_text().strip()
            command = [".venv/bin/python", "-m", "openhands.agent_server",
                       "--host", "127.0.0.1", "--port", "18081"]
        else:
            source = FIXTURES / "deer-flow"
            cwd = source / "backend"
            env.update(DEER_FLOW_CONFIG_PATH=str(source / "config.yaml"),
                       DEER_FLOW_EXTENSIONS_CONFIG_PATH=str(source / "extensions_config.json"),
                       DEER_FLOW_HOME=str(source / ".deer-flow"),
                       DEER_FLOW_PROJECT_ROOT=str(source), LANGSMITH_TRACING="false")
            command = [".venv/bin/python", "-m", "uvicorn", "app.gateway.app:app",
                       "--host", "127.0.0.1", "--port", "18082"]
        with (log_dir / "backend.log").open("w") as output:
            process = subprocess.Popen(command, cwd=cwd, env=env, stdout=output,
                                       stderr=subprocess.STDOUT, start_new_session=True)
        stack.callback(stop_process, process)

    wait_for(probe_url, lambda: healthy(probe_url), 120)
    print(f"Host readiness passed: {probe_url}", flush=True)


def ios_device(stack, device):
    listing = json.loads(run(["xcrun", "simctl", "list", "devices", "available", "-j"],
                             capture=True))
    devices = [item for group in listing["devices"].values() for item in group]
    if not device:
        pick = (next((i for i in devices if i["state"] == "Booted"), None)
                or next((i for i in devices if "iPhone" in i["name"]), None))
        device = pick["udid"] if pick else ""
    selected = next((item for item in devices if item["udid"] == device), None)
    if selected is None:
        raise RuntimeError(f"iOS simulator is unavailable: {device}")
    if selected["state"] != "Booted":
        run(["xcrun", "simctl", "boot", device])
        stack.callback(run, ["xcrun", "simctl", "shutdown", device])
    run(["xcrun", "simctl", "bootstatus", device, "-b"], timeout=240)
    return device


def android_device(stack, avd, log_dir):
    serial = f"emulator-{ANDROID_PORT}"

    def port_available():
        listing = run([ADB, "devices"], capture=True, timeout=8).splitlines()
        return all(line.split()[:1] != [serial] for line in listing)

    # ADB can retain a device briefly after the preceding emulator exits.
    wait_for(f"{serial} to become available", port_available, 20)
    available = run([EMULATOR, "-list-avds"], capture=True).splitlines()
    if avd not in available:
        raise RuntimeError(f"Android AVD is unavailable: {avd}")
    with (log_dir / "emulator.log").open("w") as output:
        process = subprocess.Popen(
            [EMULATOR, "-avd", avd, "-port", str(ANDROID_PORT), "-read-only",
             "-no-snapshot", "-no-boot-anim", "-no-audio"],
            stdout=output, stderr=subprocess.STDOUT, start_new_session=True,
        )
    stack.callback(stop_process, process)

    def booted():
        if process.poll() is not None:
            raise RuntimeError(f"Emulator exited. See {log_dir / 'emulator.log'}")
        try:
            return run([ADB, "-s", serial, "shell", "getprop", "sys.boot_completed"],
                       timeout=8, capture=True) == "1"
        except (subprocess.CalledProcessError, subprocess.TimeoutExpired):
            return False

    wait_for(serial, booted, 300)
    return serial


@contextmanager
def clean_checkout(repo, ref):
    with tempfile.TemporaryDirectory(prefix="checkout.", dir=ROOT / "validation/loadouts") as directory:
        path = Path(directory) / "app"
        commit = run(["git", "-C", repo, "rev-parse", "--verify", f"{ref}^{{commit}}"],
                     capture=True)
        run(["git", "-C", repo, "worktree", "add", "--detach", path, commit])
        try:
            yield path, commit
        finally:
            run(["git", "-C", repo, "worktree", "remove", "--force", path])


def loadout(args, app, platform, output):
    port, path = LOADOUTS[app]
    reverse = platform == "android" and app == "hermes"
    host = "127.0.0.1" if platform == "ios" or reverse else "10.0.2.2"
    base = f"http://{host}:{port}" if port else ""
    host_probe = f"http://127.0.0.1:{port}{path}" if port else ""
    device_probe = base + path if port else ""
    log_dir = output / f"{app}-{platform}"
    log_dir.mkdir(mode=0o700)
    repo = ROOT / f"{app}-mobile"
    print(f"\n== {app} / {platform} ==\nEvidence: {log_dir}", flush=True)
    with ExitStack() as stack:
        checkout, commit = stack.enter_context(clean_checkout(repo, args.ref))
        if port:
            backend(stack, app, host_probe, log_dir)
        else:
            print("Running app shell smoke without a live backend", flush=True)
        device = (ios_device(stack, args.ios_device) if platform == "ios"
                  else android_device(stack, args.android_avd, log_dir))
        if reverse:
            # Hermes accepts its bound hostname in the HTTP Host header.
            socket = f"tcp:{port}"
            run([ADB, "-s", device, "reverse", "--no-rebind", socket, socket])
            stack.callback(run, [ADB, "-s", device, "reverse", "--remove", socket])
        env = os.environ.copy()
        temp = stack.enter_context(tempfile.TemporaryDirectory(prefix="mobile-qa.", dir="/private/tmp"))
        env.update(QA_APP=app, QA_PLATFORM=platform, QA_DEVICE_ID=device,
                   QA_BACKEND_URL=base, QA_BACKEND_HEALTH=device_probe, TMPDIR=temp,
                   QA_HOST_READINESS_URL=host_probe, QA_FLUTTER=str(FLUTTER),
                   QA_LOG_DIR=str(log_dir), ANDROID_HOME=str(SDK), ANDROID_SDK_ROOT=str(SDK))
        metadata = {"app": app, "platform": platform, "commit": commit, "device": device,
                    "hostReadiness": host_probe or None, "deviceReadiness": device_probe or None}
        (log_dir / "loadout.json").write_text(json.dumps(metadata, indent=2) + "\n")
        print(f"Commit {commit}\nDevice {device}\nBackend URL {base or '(shell only)'}", flush=True)
        if args.command:
            run(args.command, cwd=checkout, env=env, timeout=args.test_timeout,
                log=log_dir / "command.log")
        else:
            run([FLUTTER, "pub", "get", "--enforce-lockfile"], cwd=checkout, env=env, timeout=180,
                log=log_dir / "pub.log")
            command = [FLUTTER, "test", "--no-pub", "-d", device]
            test = "integration_test/app_smoke_test.dart"
            if device_probe:
                test = "integration_test/loadout_test.dart"
                (checkout / test).write_text(PROBE.lstrip())
                command.append(f"--dart-define=QA_BACKEND_HEALTH={device_probe}")
            run([*command, test],
                cwd=checkout, env=env, timeout=args.test_timeout, log=log_dir / "flutter.log")


def interrupted(signum, _frame):
    raise KeyboardInterrupt(f"Received signal {signum}")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("app", choices=(*LOADOUTS, "all"))
    parser.add_argument("platform", choices=(*PLATFORMS, "both"))
    parser.add_argument("--ref", default="origin/dev")
    parser.add_argument("--ios-device", default=os.environ.get("QA_IOS_DEVICE", IOS_DEFAULT))
    parser.add_argument("--android-avd", default=os.environ.get("QA_ANDROID_AVD", "test"))
    parser.add_argument("--test-timeout", type=int, default=900)
    # Accept invocations recorded before native fixtures became the default.
    parser.add_argument("--no-docker", action="store_true", help=argparse.SUPPRESS)
    parser.add_argument("--list", action="store_true", help="Print the selected loadouts only.")
    argv = sys.argv[1:]
    if "--" in argv:
        separator = argv.index("--")
        args = parser.parse_args(argv[:separator])
        args.command = argv[separator + 1:]
        if not args.command:
            parser.error("a command must follow --")
    else:
        args = parser.parse_args()
        args.command = []
    apps = LOADOUTS if args.app == "all" else [args.app]
    platforms = PLATFORMS if args.platform == "both" else [args.platform]
    matrix = [(app, platform) for app in apps for platform in platforms]
    if args.list:
        for app, platform in matrix:
            port, _ = LOADOUTS[app]
            print(f"{app}\t{platform}\t{ROOT / (app + '-mobile')}\t{port or 'shell only'}")
        return 0

    evidence = ROOT / "validation/loadouts"
    evidence.mkdir(mode=0o700, parents=True, exist_ok=True)
    signal.signal(signal.SIGTERM, interrupted)
    with (evidence / "rotation.lock").open("a") as lock:
        print("Waiting for the mobile QA rotation lock", flush=True)
        fcntl.flock(lock, fcntl.LOCK_EX)
        output = Path(tempfile.mkdtemp(prefix=time.strftime("%Y%m%d-%H%M%S-"), dir=evidence))
        results = []
        for app, platform in matrix:
            port, _ = LOADOUTS[app]
            mode = "custom" if args.command else "shell and readiness" if port else "shell only"
            result = {"app": app, "platform": platform, "checks": mode}
            try:
                loadout(args, app, platform, output)
            except (OSError, RuntimeError, subprocess.SubprocessError) as error:
                print(f"{app}/{platform}: FAILED: {error}", file=sys.stderr, flush=True)
                result["result"] = "failed"
            else:
                print(f"{app}/{platform}: PASSED", flush=True)
                result["result"] = "passed"
            results.append(result)
            (output / "summary.json").write_text(json.dumps(results, indent=2) + "\n")
        print(f"Summary: {output / 'summary.json'}", flush=True)
        return int(any(item["result"] == "failed" for item in results))


if __name__ == "__main__":
    try:
        sys.exit(main())
    except KeyboardInterrupt:
        sys.exit(130)
