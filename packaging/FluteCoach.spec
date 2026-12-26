# PyInstaller build file. Builds FluteCoach for the system it runs on.
# Windows: FluteCoach.exe.  macOS: FluteCoach.app (with the microphone permission text).
import sys

block_cipher = None

mac_info = {
    "NSMicrophoneUsageDescription": "Flute Coach listens to your flute through the microphone to show the notes you play.",
    "CFBundleShortVersionString": "1.3.2",
    "CFBundleName": "Flute Coach",
}

a = Analysis(
    ["../main.py"],
    pathex=[".."],
    binaries=[],
    datas=[("../flute_coach/tabla/samples", "flute_coach/tabla/samples")],
    hiddenimports=[],
    hookspath=[],
    runtime_hooks=[],
    excludes=[],
    cipher=block_cipher,
)
pyz = PYZ(a.pure, a.zipped_data, cipher=block_cipher)
exe = EXE(
    pyz,
    a.scripts,
    [],
    exclude_binaries=True,
    name="FluteCoach",
    console=False,
    target_arch=None,          # build for the runner's own chip (Apple Silicon on current runners)
)
coll = COLLECT(exe, a.binaries, a.zipfiles, a.datas, strip=False, upx=False, name="FluteCoach")

if sys.platform == "darwin":
    app = BUNDLE(
        coll,
        name="FluteCoach.app",
        bundle_identifier="org.fluteCoach.app",
        info_plist=mac_info,
    )
