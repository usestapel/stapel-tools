"""The emitted iOS launch smoke reads markers the app writes before ``log stream`` attaches."""

import os
import subprocess
from pathlib import Path

import pytest

import stapel_tools

TEMPLATE = Path(stapel_tools.__file__).parent / "composition" / "kmp" / "templates" / "ios-smoke.sh"
MARKERS = ("stapel.push unavailable", "stapel.analytics unavailable firebase unconfigured")

# The device. `log stream` writes its header, predicate included, at once and
# attaches seconds later; what the app writes before its first composition is
# shown only by a launch that happens with the stream attached.
XCRUN = r"""#!/bin/sh
line() { echo "Df App[$1:2b] (App.debug.dylib) INFO $2" >>"$FAKE/device.log"; }
markers() {
    line "$1" "stapel.push: stapel.push unavailable unconfigured"
    line "$1" "stapel.analytics: stapel.analytics unavailable firebase unconfigured x"
}
case "$*" in
  *"log stream"*)
    echo 'Filtering the log data using "process == "App" AND composedMessage CONTAINS "stapel.""'
    sleep 6
    touch "$FAKE/attached"
    exec tail -n +1 -f "$FAKE/device.log" ;;
  "simctl launch"*)
    n=$(($(cat "$FAKE/launches" 2>/dev/null || echo 100) + 1))
    echo "$n" >"$FAKE/launches"
    echo "com.example.app: $n"
    case "$SCENARIO" in
      silent) exit 0 ;;
      late) # the first launch's lines arrive after the second one started
        if [ "$n" = 101 ]; then line 101 "stapel.app: stapel.app.ready"; exit 0; fi
        markers 101 ;;
      *) [ -e "$FAKE/attached" ] && markers "$n" ;;
    esac
    line "$n" "stapel.app: stapel.app.ready"
    line "$n" "stapel.app: stapel.nav auth.login"
    case "$*" in *-stapelOpenUrl*) line "$n" "stapel.link: stapel.link app://app/home opened" ;; esac ;;
esac
"""
XCODEBUILD = """#!/bin/sh
while [ "$1" != "-derivedDataPath" ]; do shift; done
mkdir -p "$2/Build/Products/Debug-iphonesimulator/App.app"
"""
OTOOL = """#!/bin/sh
printf 'LC_BUILD_VERSION\\n minos 15.0\\n'
"""


def smoke(tmp_path, scenario=""):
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
    # Waits for what never comes are cut short here, not in the template.
    script = script.replace("""stapel\\.' 60""", """stapel\\.' 12""")
    (mobile / "scripts").mkdir()
    path = mobile / "scripts" / "ios-smoke.sh"
    path.write_text(script)
    bin_dir = tmp_path / "bin"
    bin_dir.mkdir()
    for name, body in {"xcrun": XCRUN, "xcodebuild": XCODEBUILD, "otool": OTOOL}.items():
        (bin_dir / name).write_text(body)
        (bin_dir / name).chmod(0o755)
    (tmp_path / "device.log").write_text("")
    env = dict(os.environ, FAKE=str(tmp_path), SCENARIO=scenario,
               PATH=f"{bin_dir}{os.pathsep}{os.environ['PATH']}")
    return subprocess.run(["bash", str(path), "SIM"], env=env, text=True,
                          capture_output=True, timeout=120)


def test_markers_written_at_start_are_seen(tmp_path):
    result = smoke(tmp_path)
    assert result.returncode == 0, result.stdout + result.stderr


@pytest.mark.parametrize("scenario,missing", [
    # The stream's header is not a line of the app.
    ("silent", "INFO stapel"),
    # The first launch's late lines do not count for the second.
    ("late", "stapel.push unavailable"),
])
def test_what_the_second_launch_did_not_write_is_missing(tmp_path, scenario, missing):
    result = smoke(tmp_path, scenario)
    assert result.returncode != 0, result.stdout
    assert missing in result.stdout.split("did not appear")[0].rsplit("\n", 1)[-1]
