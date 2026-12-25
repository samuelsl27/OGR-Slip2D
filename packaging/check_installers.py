# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2026 Samuel Sáez López — Universidad Politécnica de Cartagena
"""Install, check and uninstall the installers of OGR Slip2D (spec 011 RF-16).

    python packaging/check_installers.py --scope user      # Windows, this PC, no administrator rights
    python packaging/check_installers.py --scope machine   # Windows, all users: run elevated (GitHub Actions)
    python packaging/check_installers.py                   # macOS (.pkg) or Linux (.deb, or .rpm on Fedora)

Windows (OGR Data's checks, its spec 044), for the setup .exe and the .msi of
the current version in build/release (or --exe / --msi), each in turn:

1. installs it silently in the chosen scope (RF-4, RF-14);
2. checks the uninstall entry (name, version, publisher), the Start menu
   shortcut, no desktop shortcut (RF-5), and the .ogr association: the
   type's name, in the language Windows' interface asks for (RF-4), and its
   command, ``"<installed exe>" "%1"`` (RF-8);
3. runs ``--self-test`` on the installed program (RF-15);
4. opens a project as a double click does (the shell's association) and
   waits for the program's window titled with the project (RF-8, RF-9);
5. upgrade and downgrade: a newer .msi built from this one replaces it with
   one entry left (RF-11), and the real one then refuses to go back (RF-12);
   the .exe refuses to install over a newer version (RF-12);
6. uninstalls it and checks that nothing of it is left: folder, shortcut,
   association, entry, while the program's settings stay (RF-13).

macOS: ``installer -pkg`` to /Applications, the app's version, icon and
``.ogr`` type (Launch Services), ``--self-test``, then its ``uninstall.sh``.
Linux: ``apt-get install`` of the .deb (``dnf install`` of the .rpm when
``dnf`` is there), the files of RF-7, the ``.ogr`` MIME type and its default
application, ``--self-test`` without a screen, then removal.

The program's settings (HKCU\\Software\\OpenGeoRock Suite\\OGR Slip2D) are
restored at the end to what they were. It stops if OGR Slip2D is already
installed, so it never touches a real installation.
"""
from __future__ import annotations

import argparse
import importlib.util
import os
import plistlib
import shutil
import subprocess
import sys
import tempfile
import time
import uuid
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(HERE / "windows"))

if sys.platform == "win32":
    import ctypes
    import winreg
    from ctypes import wintypes

    import msi_tools  # noqa: E402

_spec = importlib.util.spec_from_file_location("ogr_slip2d_build", HERE / "build.py")
build = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(build)

APP = build.APP_NAME
PROGID = "OGRSlip2D.Project"
INNO_GUID = "{2CC28338-4599-4A5E-AABE-BF0A16077C25}"
UPGRADE_CODE = "{" + build.UPGRADE_CODE + "}"
PUBLISHER = build.PUBLISHER
SETTINGS_KEY = r"Software\OpenGeoRock Suite\OGR Slip2D"
UNINSTALL = r"Software\Microsoft\Windows\CurrentVersion\Uninstall"
FILE_TYPE_NAME = {"en": "OGR Slip2D project", "es": "Proyecto de OGR Slip2D"}


class CheckFailed(AssertionError):
    pass


def check(condition: bool, what: str) -> None:
    if not condition:
        raise CheckFailed(what)
    print(f"  ok   {what}")


# ------------------------------------------------------------------ registry


def _hive(scope: str) -> int:
    return winreg.HKEY_CURRENT_USER if scope == "user" else winreg.HKEY_LOCAL_MACHINE


def read_value(root: int, key: str, name: str = "") -> str | None:
    try:
        with winreg.OpenKey(root, key, 0, winreg.KEY_READ | winreg.KEY_WOW64_64KEY) as handle:
            return winreg.QueryValueEx(handle, name)[0]
    except OSError:
        return None


def key_exists(root: int, key: str) -> bool:
    try:
        winreg.OpenKey(root, key, 0, winreg.KEY_READ | winreg.KEY_WOW64_64KEY).Close()
        return True
    except OSError:
        return False


def uninstall_entries(scope: str) -> dict[str, dict]:
    """The "Apps" entries of OGR Slip2D in a scope: key or ProductCode -> values.

    The .exe and a per-machine .msi write the Uninstall key of their hive;
    a per-user .msi keeps its entry with Windows Installer, asked by UpgradeCode.
    """

    found = _registry_entries(scope)
    for product in msi_tools.related_products(UPGRADE_CODE):
        if (msi_tools.product_info(product, "AssignmentType") == "1") != (scope == "machine"):
            continue
        found.setdefault(product, {
            "DisplayName": msi_tools.product_info(product, "InstalledProductName"),
            "DisplayVersion": msi_tools.product_info(product, "VersionString"),
            "Publisher": msi_tools.product_info(product, "Publisher"),
            "UninstallString": None,
            "InstallLocation": msi_tools.product_info(product, "InstallLocation"),
        })
    return found


def _registry_entries(scope: str) -> dict[str, dict]:
    found = {}
    try:
        root = winreg.OpenKey(_hive(scope), UNINSTALL, 0, winreg.KEY_READ | winreg.KEY_WOW64_64KEY)
    except OSError:
        return found
    with root:
        for i in range(winreg.QueryInfoKey(root)[0]):
            name = winreg.EnumKey(root, i)
            values = {v: read_value(_hive(scope), f"{UNINSTALL}\\{name}", v)
                      for v in ("DisplayName", "DisplayVersion", "Publisher", "UninstallString", "InstallLocation")}
            # Windows Installer writes HKLM's key even for a per-user package: those come from its API
            msi = read_value(_hive(scope), f"{UNINSTALL}\\{name}", "WindowsInstaller") == 1
            if values["DisplayName"] == APP and not msi:
                found[name] = values
    return found


def snapshot(root: int, key: str) -> dict | None:
    """A key's values and subkeys, to put it back as it was."""

    try:
        handle = winreg.OpenKey(root, key, 0, winreg.KEY_READ)
    except OSError:
        return None
    with handle:
        subkeys, values, _ = winreg.QueryInfoKey(handle)
        return {"values": {winreg.EnumValue(handle, i)[0]: winreg.EnumValue(handle, i)[1:] for i in range(values)},
                "keys": {name: snapshot(root, f"{key}\\{name}")
                         for name in [winreg.EnumKey(handle, i) for i in range(subkeys)]}}


def _delete_tree(root: int, key: str) -> None:
    try:
        handle = winreg.OpenKey(root, key, 0, winreg.KEY_ALL_ACCESS)
    except OSError:
        return
    with handle:
        names = [winreg.EnumKey(handle, i) for i in range(winreg.QueryInfoKey(handle)[0])]
    for name in names:
        _delete_tree(root, f"{key}\\{name}")
    winreg.DeleteKey(root, key)


def restore(root: int, key: str, saved: dict | None) -> None:
    _delete_tree(root, key)
    if saved is None:
        return
    with winreg.CreateKey(root, key) as handle:
        for name, (data, kind) in saved["values"].items():
            winreg.SetValueEx(handle, name, 0, kind, data)
    for name, sub in saved["keys"].items():
        restore(root, f"{key}\\{name}", sub)


# ------------------------------------------------------------------ places


def expected_folder(scope: str) -> Path:
    if scope == "user":
        return Path(os.environ["LOCALAPPDATA"]) / "Programs" / APP
    return Path(os.environ["ProgramW6432"] if "ProgramW6432" in os.environ else os.environ["ProgramFiles"]) / APP


def start_menu(scope: str) -> Path:
    base = os.environ["APPDATA"] if scope == "user" else os.environ["ProgramData"]
    return Path(base) / "Microsoft" / "Windows" / "Start Menu" / "Programs" / f"{APP}.lnk"


def desktop(scope: str) -> Path:
    base = os.environ["USERPROFILE"] if scope == "user" else os.environ.get("PUBLIC", r"C:\Users\Public")
    return Path(base) / "Desktop" / f"{APP}.lnk"


def ui_language() -> str:
    """``es`` when Windows' interface language is a Spanish one, else ``en`` (RF-4)."""

    lcid = ctypes.windll.kernel32.GetUserDefaultUILanguage()
    return "es" if lcid & 0x3FF == msi_tools.LANG_SPANISH else "en"


# ------------------------------------------------------------------ the program's window


def _windows_titled() -> list[tuple[int, str]]:
    user32 = ctypes.windll.user32
    found = []

    @ctypes.WINFUNCTYPE(wintypes.BOOL, wintypes.HWND, wintypes.LPARAM)
    def visit(hwnd, _):
        if user32.IsWindowVisible(hwnd):
            length = user32.GetWindowTextLengthW(hwnd)
            buffer = ctypes.create_unicode_buffer(length + 1)
            user32.GetWindowTextW(hwnd, buffer, length + 1)
            found.append((hwnd, buffer.value))
        return True

    user32.EnumWindows(visit, 0)
    return found


def _process_image(hwnd: int) -> tuple[int, str]:
    pid = wintypes.DWORD()
    ctypes.windll.user32.GetWindowThreadProcessId(hwnd, ctypes.byref(pid))
    process = ctypes.windll.kernel32.OpenProcess(0x1000, False, pid.value)  # PROCESS_QUERY_LIMITED_INFORMATION
    size = wintypes.DWORD(1024)
    buffer = ctypes.create_unicode_buffer(size.value)
    try:
        ctypes.windll.kernel32.QueryFullProcessImageNameW(process, 0, buffer, ctypes.byref(size))
    finally:
        ctypes.windll.kernel32.CloseHandle(process)
    return pid.value, buffer.value


def open_like_a_double_click(project: Path, exe: Path, timeout: float = 90) -> None:
    """RF-8, RF-9: the shell opens the project with its association; the program's window shows its name."""

    os.startfile(str(project))  # what Explorer does on a double click: the registered "open" verb
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        for hwnd, title in _windows_titled():
            if title.startswith(f"{APP} v") and title.endswith(f"— {project.name}"):
                pid, image = _process_image(hwnd)
                check(Path(image).resolve() == exe.resolve(), f"the double click ran the installed program ({image})")
                check(True, f"its window opened the project: {title!r}")
                ctypes.windll.user32.PostMessageW(hwnd, 0x0010, 0, 0)  # WM_CLOSE: an unchanged project closes
                for _ in range(60):
                    if not any(h == hwnd for h, _ in _windows_titled()):
                        return
                    time.sleep(0.5)
                subprocess.run(["taskkill", "/PID", str(pid), "/F"], capture_output=True)
                return
        time.sleep(0.5)
    raise CheckFailed(f"no window titled {APP} v… — {project.name} within {timeout:.0f} s")


# ------------------------------------------------------------------ install / uninstall


def run(command: list[str], what: str, expect_ok: bool = True) -> int:
    done = subprocess.run(command, capture_output=True, text=True)
    if expect_ok and done.returncode not in (0, 3010):
        raise CheckFailed(f"{what}: exit code {done.returncode}\n{done.stdout}\n{done.stderr}")
    return done.returncode


def install_exe(setup: Path, scope: str, log: Path) -> int:
    return run([str(setup), "/VERYSILENT", "/SUPPRESSMSGBOXES", "/NORESTART",
                "/CURRENTUSER" if scope == "user" else "/ALLUSERS", f"/LOG={log}"], "setup .exe", expect_ok=False)


def install_msi(msi: Path, scope: str, log: Path) -> int:
    command = ["msiexec", "/i", str(msi), "/qn", "/norestart", "/l*v", str(log)]
    if scope == "user":
        command.append("MSIINSTALLPERUSER=1")
    return run(command, "msiexec /i", expect_ok=False)


def wait_until(condition, timeout: float, what: str) -> None:
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        if condition():
            return
        time.sleep(1)
    raise CheckFailed(f"{what} (waited {timeout:.0f} s)")


def check_installed(scope: str, version: str) -> Path:
    """RF-3, RF-5, RF-8: entry, shortcuts and association; returns the installed program."""

    hive = _hive(scope)
    entries = uninstall_entries(scope)
    check(len(entries) == 1, f"one uninstall entry named {APP} ({list(entries)})")
    entry = next(iter(entries.values()))
    check(entry["DisplayVersion"] == version, f"its version is {version}")
    check(entry["Publisher"] == PUBLISHER, f"its publisher is {PUBLISHER}")
    check(start_menu(scope).is_file(), f"Start menu shortcut {start_menu(scope)}")
    check(not desktop(scope).exists(), "no desktop shortcut unless asked for (RF-5)")
    check(read_value(hive, r"Software\Classes\.ogr") == PROGID, f".ogr -> {PROGID}")
    language = ui_language()
    name = read_value(hive, rf"Software\Classes\{PROGID}")
    check(name == FILE_TYPE_NAME[language], f"file type name {name!r}, in the language of Windows ({language})")
    command = read_value(hive, rf"Software\Classes\{PROGID}\shell\open\command")
    check(command is not None and command.startswith('"') and command.endswith('" "%1"'),
          f'open command {command!r} is "<exe>" "%1"')
    exe = Path(command[1:].split('"', 1)[0])
    check(exe.parent.resolve() == expected_folder(scope).resolve(), f"installed in {expected_folder(scope)}")
    check(exe.is_file(), f"{exe} exists")
    for document in ("LICENSE.txt", "THIRD-PARTY-NOTICES.md", "README.txt"):
        check((exe.parent / document).is_file(), f"{document} next to the program (RF-17)")
    return exe


def check_removed(scope: str, folder: Path) -> None:
    """RF-13: nothing of the program is left."""

    hive = _hive(scope)
    check(not uninstall_entries(scope), "no uninstall entry left")
    check(not key_exists(hive, rf"Software\Classes\{PROGID}"), f"{PROGID} removed")
    check(read_value(hive, r"Software\Classes\.ogr") != PROGID, ".ogr no longer points at it")
    check(not start_menu(scope).exists(), "Start menu shortcut removed")
    left = [p for p in folder.rglob("*")] if folder.exists() else []
    check(not left, f"no file left in {folder} ({left[:3]})")


def _derived_msi(msi: Path, folder: Path, version: str) -> Path:
    """A copy of the package as another version: a new ProductCode and PackageCode, same UpgradeCode."""

    out = folder / f"OGR-Slip2D-{version}.msi"
    shutil.copy(msi, out)
    msi_tools.set_version(out, version)
    msi_tools.set_property(out, "ProductCode", "{" + str(uuid.uuid4()).upper() + "}")
    msi_tools.set_package_code(out, "{" + str(uuid.uuid4()).upper() + "}")
    return out


def _newer(version: str) -> str:
    major, minor, patch = (int(p) for p in version.split("."))
    return f"{major}.{minor}.{patch + 1}"


def check_exe(setup: Path, scope: str, version: str, work: Path) -> None:
    print(f"\n{setup.name} ({scope})")
    check(install_exe(setup, scope, work / "exe-install.log") == 0, "silent install")
    exe = check_installed(scope, version)
    build.self_test(exe)
    check(True, "installed program passes --self-test")
    open_like_a_double_click(make_project(work), exe)
    # RF-11: the same AppId again is the same entry
    check(install_exe(setup, scope, work / "exe-again.log") == 0, "installed again over itself")
    check(len(uninstall_entries(scope)) == 1, "still one uninstall entry (RF-11)")
    # RF-12: pretend a newer version is installed; the installer must refuse
    key = f"{UNINSTALL}\\{INNO_GUID}_is1"
    access = winreg.KEY_SET_VALUE | winreg.KEY_WOW64_64KEY
    with winreg.OpenKey(_hive(scope), key, 0, access) as handle:
        winreg.SetValueEx(handle, "DisplayVersion", 0, winreg.REG_SZ, "99.0.0")
    try:
        code = install_exe(setup, scope, work / "exe-downgrade.log")
        check(code != 0, f"refuses to install {version} over 99.0.0 (exit code {code}) (RF-12)")
    finally:
        with winreg.OpenKey(_hive(scope), key, 0, access) as handle:
            winreg.SetValueEx(handle, "DisplayVersion", 0, winreg.REG_SZ, version)
    settings = snapshot(winreg.HKEY_CURRENT_USER, SETTINGS_KEY)
    uninstaller = next(iter(uninstall_entries(scope).values()))["UninstallString"].strip('"')
    run([uninstaller, "/VERYSILENT", "/SUPPRESSMSGBOXES", "/NORESTART"], "uninstall")
    wait_until(lambda: not uninstall_entries(scope) and not exe.parent.exists(), 180,
               "the uninstaller finished and removed its own copy")
    check_removed(scope, exe.parent)
    check(snapshot(winreg.HKEY_CURRENT_USER, SETTINGS_KEY) == settings, "the program's settings stay (RF-13)")


def check_msi(msi: Path, scope: str, version: str, work: Path) -> None:
    print(f"\n{msi.name} ({scope})")
    log = work / "msi-install.log"
    check(install_msi(msi, scope, log) in (0, 3010), "silent install")
    text = log.read_text(encoding="utf-16", errors="replace") if log.is_file() else ""
    language = next((line.rsplit("=", 1)[1].strip() for line in text.splitlines()
                     if "Property(S): ProductLanguage =" in line), "?")
    wanted = [str(lcid) for lcid in msi_tools.spanish_lcids()] if ui_language() == "es" else [str(msi_tools.ENGLISH)]
    check(language in wanted, f"Windows Installer applied the language of Windows: ProductLanguage = {language} (RF-4)")
    exe = check_installed(scope, version)
    build.self_test(exe)
    check(True, "installed program passes --self-test")
    open_like_a_double_click(make_project(work), exe)
    # RF-11: a newer package replaces this one
    newer = _derived_msi(msi, work, _newer(version))
    check(install_msi(newer, scope, work / "msi-upgrade.log") in (0, 3010), f"upgrade to {_newer(version)}")
    entries = uninstall_entries(scope)
    check(len(entries) == 1 and next(iter(entries.values()))["DisplayVersion"] == _newer(version),
          f"one uninstall entry, now {_newer(version)} (RF-11)")
    # RF-12: the real package must refuse to go back
    code = install_msi(msi, scope, work / "msi-downgrade.log")
    check(code not in (0, 3010), f"refuses to install {version} over {_newer(version)} (exit code {code}) (RF-12)")
    settings = snapshot(winreg.HKEY_CURRENT_USER, SETTINGS_KEY)
    product = next(iter(uninstall_entries(scope)))
    run(["msiexec", "/x", product, "/qn", "/norestart", "/l*v", str(work / "msi-uninstall.log")], "msiexec /x")
    check_removed(scope, exe.parent)
    check(snapshot(winreg.HKEY_CURRENT_USER, SETTINGS_KEY) == settings, "the program's settings stay (RF-13)")


def make_project(work: Path) -> Path:
    """A real project, ACADS 1(a), in a folder with spaces and an accent (spec 011, edge cases)."""
    from ogr_gui.selftest import acads_1a_project

    folder = work / "Proyectos de prueba ñ"
    folder.mkdir(exist_ok=True)
    path = folder / f"Talud {uuid.uuid4().hex[:6]}.ogr"
    acads_1a_project().save(path)
    return path


# ------------------------------------------------------------------ macOS and Linux


def _root(command: list[str]) -> list[str]:
    """The command as root: sudo unless this already is root (a Fedora container)."""
    return command if os.geteuid() == 0 else ["sudo", *command]


def _read(path: str) -> str:
    """A text file, or empty when it does not exist."""
    try:
        return Path(path).read_text(encoding="utf-8", errors="replace")
    except OSError:
        return ""


def _out(command: list[str]) -> str:
    return subprocess.run(command, capture_output=True, text=True).stdout.strip()


def newest_minimum(load_commands: str) -> str | None:
    """The newest «minimum macOS» in the output of ``otool -l``, of one Mach-O file or several."""
    found, command = [], ""
    for line in load_commands.splitlines():
        key, _, value = line.strip().partition(" ")
        if key == "cmd":
            command = value
        elif (command, key) in (("LC_BUILD_VERSION", "minos"), ("LC_VERSION_MIN_MACOSX", "version")):
            found.append(value)
    return max(found, key=_release, default=None)


def _release(version: str) -> tuple[int, ...]:
    parts = tuple(int(n) for n in version.split("."))
    return parts + (0,) * (3 - len(parts))


def is_qt_binding(path: str) -> bool:
    """Whether a file is PySide6's or shiboken6's own (not Qt's): their 6.12.1 wheels declare macOS 26.0, the
    system they were built on, and run on macOS 15 (this check's runner). What they need is what Qt declares."""
    folder, name = Path(path).parent.name, Path(path).name
    return (folder in ("PySide6", "shiboken6")
            and (name.endswith(".abi3.so") or name.startswith(("libpyside6", "libshiboken6"))))


def bundled_minimum(app: Path) -> str | None:
    """The oldest macOS that every executable and library of ``app`` accepts, but for ``is_qt_binding``."""
    machos = []
    for path in app.rglob("*"):
        if path.is_file() and not path.is_symlink() and not is_qt_binding(str(path)):
            with path.open("rb") as handle:
                if handle.read(4) in (b"\xcf\xfa\xed\xfe", b"\xca\xfe\xba\xbe"):  # 64-bit, universal
                    machos.append(str(path))
    if not machos:
        return None
    done = subprocess.run(["otool", "-arch", "arm64", "-l", *machos], capture_output=True, text=True)
    return newest_minimum(done.stdout)


def check_pkg(pkg: Path, version: str, work: Path) -> None:
    print(f"\n{pkg.name}")
    app = Path("/Applications") / f"{APP}.app"
    if app.exists():
        raise SystemExit(f"{app} is already there: remove it before checking")
    run(_root(["installer", "-pkg", str(pkg), "-target", "/"]), "installer -pkg")
    check(app.is_dir(), f"installed in {app} (RF-6)")
    with (app / "Contents" / "Info.plist").open("rb") as handle:
        info = plistlib.load(handle)
    check(info.get("CFBundleShortVersionString") == version, f"its version is {version}")
    check(info.get("CFBundleIdentifier") == build.BUNDLE_ID, f"its identifier is {build.BUNDLE_ID}")
    icon = app / "Contents" / "Resources" / info.get("CFBundleIconFile", "?")
    check(icon.with_suffix(".icns").is_file(), f"its icon {icon.name} (RF-3)")
    kinds = [t for d in info.get("CFBundleDocumentTypes", []) for t in d.get("LSItemContentTypes", [])]
    check(build.UTI in kinds, f"it opens {build.UTI} documents (RF-8)")
    exported = info.get("UTExportedTypeDeclarations", [{}])[0]
    check(exported.get("UTTypeTagSpecification", {}).get("public.filename-extension") == ["ogr"],
          "the type is the .ogr extension (RF-8)")
    check(info.get("LSMinimumSystemVersion") == build.MACOS_MINIMUM, f"it asks for macOS {build.MACOS_MINIMUM}")
    # a new Qt or NumPy may ask for more: the installer must not promise a macOS they do not run on
    needed = bundled_minimum(app)
    check(needed is not None and _release(needed) <= _release(build.MACOS_MINIMUM),
          f"every library accepts it (the newest asks for macOS {needed})")
    run(["codesign", "--verify", "--deep", "--strict", str(app)], "codesign --verify")
    check(True, "its (ad hoc) signature is whole")
    lsregister = ("/System/Library/Frameworks/CoreServices.framework/Frameworks/LaunchServices.framework"
                  "/Support/lsregister")
    # the Finder registers an app the first time it sees it; a CI runner has no user session, so
    # nothing has looked at /Applications yet: register it as the Finder would, and then Launch
    # Services must accept the type the app declares (a bad declaration is dropped here)
    run([lsregister, "-f", str(app)], "lsregister -f")
    check(build.UTI in _out([lsregister, "-dump"]), "Launch Services knows the .ogr type (RF-8)")
    for document in ("LICENSE.txt", "THIRD-PARTY-NOTICES.md", "README.txt", "uninstall.sh"):
        check((app / "Contents" / "Resources" / document).is_file(), f"{document} in the app (RF-13, RF-17)")
    check(build.BUNDLE_ID in _out(["pkgutil", "--pkgs"]), "the Installer has its receipt")
    build.self_test(app / "Contents" / "MacOS" / APP)
    check(True, "installed program passes --self-test (RF-15)")
    run(_root([str(app / "Contents" / "Resources" / "uninstall.sh")]), "uninstall.sh")
    check(not app.exists(), "uninstall.sh removed the app (RF-13)")
    check(build.BUNDLE_ID not in _out(["pkgutil", "--pkgs"]), "and the Installer's receipt")


LINUX_FILES = (
    "/opt/ogr-slip2d/ogr-slip2d", "/usr/bin/ogr-slip2d",
    "/usr/share/applications/org.opengeorock.slip2d.desktop", "/usr/share/mime/packages/ogr-slip2d.xml",
    "/usr/share/icons/hicolor/256x256/apps/ogr-slip2d.png",
    "/usr/share/icons/hicolor/48x48/mimetypes/application-x-ogr-slip2d.png",
    "/opt/ogr-slip2d/LICENSE.txt", "/opt/ogr-slip2d/THIRD-PARTY-NOTICES.md", "/opt/ogr-slip2d/README.txt",
)
#: the distributions' place for them, which an rpm install with tsflags=nodocs leaves out
LINUX_DOCS = tuple(f"/usr/share/doc/ogr-slip2d/{n}" for n in ("LICENSE.txt", "THIRD-PARTY-NOTICES.md", "README.txt"))


def check_linux(package: Path, version: str, work: Path) -> None:
    print(f"\n{package.name}")
    rpm = package.suffix == ".rpm"
    if Path("/opt/ogr-slip2d").exists():
        raise SystemExit("/opt/ogr-slip2d is already there: remove the package before checking")
    if rpm:
        run(_root(["dnf", "install", "-y", str(package.resolve())]), "dnf install")
        installed = _out(["rpm", "-q", "--qf", "%{VERSION}", "ogr-slip2d"])
    else:
        env_install = ["env", "DEBIAN_FRONTEND=noninteractive", "apt-get", "install", "-y", str(package.resolve())]
        run(_root(env_install), "apt-get install")
        installed = _out(["dpkg-query", "-W", "-f", "${Version}", "ogr-slip2d"])
    check(installed == version, f"the package manager has ogr-slip2d {version} ({installed})")
    for path in LINUX_FILES + (() if rpm else LINUX_DOCS):
        check(Path(path).exists(), f"{path} (RF-7, RF-17)")
    check(Path("/usr/bin/ogr-slip2d").resolve() == Path("/opt/ogr-slip2d/ogr-slip2d"),
          "/usr/bin/ogr-slip2d runs the program in /opt")
    # RF-8, read where every desktop reads it: the databases postinst rebuilds. xdg-mime is not
    # used here: with no desktop environment (a CI runner, a container) it asks `file`, which
    # names the content (JSON), not the *.ogr glob a file manager goes by
    globs = _read("/usr/share/mime/globs2")
    check(f"{build.MIME_TYPE}:*.ogr" in globs,
          f"shared-mime-info knows *.ogr as {build.MIME_TYPE} (update-mime-database ran) (RF-8)")
    cache = _read("/usr/share/applications/mimeinfo.cache")
    check(f"{build.MIME_TYPE}={build.BUNDLE_ID}.desktop" in cache,
          f"and the menu entry opens it (update-desktop-database ran) (RF-8)")
    build.self_test(Path("/usr/bin/ogr-slip2d"))
    check(True, "installed program passes --self-test (RF-15)")
    if rpm:
        run(_root(["dnf", "remove", "-y", "ogr-slip2d"]), "dnf remove")
    else:
        run(_root(["env", "DEBIAN_FRONTEND=noninteractive", "apt-get", "remove", "-y", "ogr-slip2d"]),
            "apt-get remove")
    left = [p for p in LINUX_FILES + LINUX_DOCS if Path(p).exists() or Path(p).is_symlink()]
    check(not left, f"nothing of it left ({left[:3]}) (RF-13)")
    check(not Path("/opt/ogr-slip2d").exists(), "/opt/ogr-slip2d removed (RF-13)")
    check(f"{build.MIME_TYPE}:" not in _read("/usr/share/mime/globs2"),
          "the .ogr type is gone from shared-mime-info (postrm ran) (RF-13)")


# ------------------------------------------------------------------ main


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    version = build.version()
    names = build.installer_names(version)
    if sys.platform == "win32":
        parser.add_argument("--scope", choices=("user", "machine"), required=True)
        parser.add_argument("--exe", type=Path, default=build.RELEASE / names[0])
        parser.add_argument("--msi", type=Path, default=build.RELEASE / names[1])
        parser.add_argument("--only", choices=("exe", "msi"), help="check only one of the two")
    else:
        parser.add_argument("--package", type=Path, help="the .pkg, .deb or .rpm (default: this system's)")
    options = parser.parse_args(argv)
    work = Path(tempfile.mkdtemp(prefix="ogr-slip2d-installers-"))
    if sys.platform != "win32":
        if options.package is None:
            pick = 1 if shutil.which("dnf") and not shutil.which("apt-get") else 0
            options.package = build.RELEASE / names[pick if sys.platform.startswith("linux") else 0]
        try:
            if sys.platform == "darwin":
                check_pkg(options.package, version, work)
            else:
                check_linux(options.package, version, work)
        except CheckFailed as failure:
            print(f"  FAIL {failure}")
            return 1
        print("\nall checks passed")
        return 0
    if uninstall_entries(options.scope):
        raise SystemExit(f"{APP} is already installed for {options.scope}: uninstall it before checking")
    saved_settings = snapshot(winreg.HKEY_CURRENT_USER, SETTINGS_KEY)
    if saved_settings is not None:  # a second copy, in the format reg import reads, in case of trouble
        subprocess.run(["reg", "export", rf"HKCU\{SETTINGS_KEY}", str(work / "settings-before.reg"), "/y"],
                       capture_output=True)
    print(f"Windows interface language: {ui_language()}; logs in {work}")
    try:
        if options.only in (None, "exe"):
            check_exe(options.exe, options.scope, version, work)
        if options.only in (None, "msi"):
            check_msi(options.msi, options.scope, version, work)
    except CheckFailed as failure:
        print(f"  FAIL {failure}")
        return 1
    finally:
        restore(winreg.HKEY_CURRENT_USER, SETTINGS_KEY, saved_settings)
    print("\nall checks passed")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
