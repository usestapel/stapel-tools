"""The emitted iOS launch smoke reads markers the app writes before ``log stream`` attaches."""

import os
import subprocess
from pathlib import Path

import stapel_tools

TEMPLATE = Path(stapel_tools.__file__).parent / "composition" / "kmp" / "templates" / "ios-smoke.sh"
MARKERS = ("stapel.push unavailable", "stapel.analytics unavailable firebase unconfigured")

# The device: the first launch happens while the log stream is still attaching, so
# what the app writes before its first composition is never shown.
XCRUN = """#!/bin/sh
case "$*" in
  *"log stream"*) exec tail -n +1 -f "$FAKE/device.log" ;;
  "simctl launch"*)
    if [ -e "$FAKE/attached" ]; then
      echo "stapel.push unavailable unconfigured" >>"$FAKE/device.log"
      echo "stapel.analytics unavailable firebase unconfigured x" >>"$FAKE/device.log"
    fi
    touch "$FAKE/attached"
    echo "stapel.app.ready" >>"$FAKE/device.log"
    echo "stapel.nav auth.login" >>"$FAKE/device.log"
    case "$*" in *-stapelOpenUrl*) echo "stapel.link app://app/home opened" >>"$FAKE/device.log" ;; esac ;;
esac
"""
XCODEBUILD = """#!/bin/sh
while [ "$1" != "-derivedDataPath" ]; do shift; done
mkdir -p "$2/Build/Products/Debug-iphonesimulator/App.app"
"""
OTOOL = """#!/bin/sh
printf 'LC_BUILD_VERSION\\n minos 15.0\\n'
"""


def test_markers_written_at_start_are_seen(tmp_path):
    mobile = tmp_path / "mobile"
    project = mobile / "iosApp" / "iosApp.xcodeproj"
    project.mkdir(parents=True)
    (project / "project.pbxproj").write_text("IPHONEOS_DEPLOYMENT_TARGET = 15.0;\n")
    script = TEMPLATE.read_text()
    for key, value in {
        "SLUG": "app", "APP_ID": "com.example.app", "IOS_PRODUCT": "App",
        "SMOKE_LINK": "app://app/home",
        "SMOKE_MARKERS": "".join(f"wait_for '{m}' 5\n" for m in MARKERS),
    }.items():
        script = script.replace("{{" + key + "}}", value)
    (mobile / "scripts").mkdir()
    smoke = mobile / "scripts" / "ios-smoke.sh"
    smoke.write_text(script)
    bin_dir = tmp_path / "bin"
    bin_dir.mkdir()
    for name, body in {"xcrun": XCRUN, "xcodebuild": XCODEBUILD, "otool": OTOOL}.items():
        (bin_dir / name).write_text(body)
        (bin_dir / name).chmod(0o755)
    (tmp_path / "device.log").write_text("")
    env = dict(os.environ, FAKE=str(tmp_path), PATH=f"{bin_dir}{os.pathsep}{os.environ['PATH']}")

    result = subprocess.run(["bash", str(smoke), "SIM"], env=env, text=True,
                            capture_output=True, timeout=120)

    assert result.returncode == 0, result.stdout + result.stderr
