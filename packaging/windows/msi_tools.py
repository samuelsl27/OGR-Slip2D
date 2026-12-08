# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2026 Samuel Sáez López — Universidad Politécnica de Cartagena
"""Language transform and fix-ups of the OGR Slip2D .msi (spec 011), with Windows' own msi.dll.

Taken unchanged from OGR Data (its spec 044), where it was written and checked.

WiX builds the package twice, in English and in Spanish. The difference
(dialog texts, the file type's name…) becomes a language transform, embedded
in the English package once per Spanish LCID, and the package's Template
summary property lists those languages. When the package is opened,
Windows Installer applies by itself the embedded transform named after the
LCID of Windows' interface language; with no match, the package stays in
English. Any Spanish variant matches because every Spanish LCID is embedded.

Only ``ctypes`` and msi.dll: the Windows Installer API (``MsiOpenDatabase``,
``MsiDatabaseGenerateTransform``, ``MsiCreateTransformSummaryInfo``, the
``_Storages`` table, ``MsiSummaryInfoSetProperty``), documented in the
Windows Installer SDK. Windows only.
"""

from __future__ import annotations

import ctypes
import sys
import tempfile
from ctypes import wintypes
from pathlib import Path

ENGLISH = 1033
LANG_SPANISH = 0x0A
# Every sublanguage of Spanish Windows knows, es-ES_tradnl (1034) to es-419 (22538).
SPANISH_SUBLANGUAGES = range(1, 23)

_OPEN_READONLY, _OPEN_TRANSACT, _OPEN_CREATE = 0, 1, 3
_PID_TEMPLATE = 7
_PID_REVNUMBER = 9  # the PackageCode
_VT_LPSTR = 30
_ERROR_SUCCESS = 0
_ERROR_MORE_DATA = 234
_ERROR_NO_MORE_ITEMS = 259


def spanish_lcids() -> list[int]:
    """The LCIDs whose primary language is Spanish (MAKELANGID(LANG_SPANISH, sublanguage))."""

    return [(sub << 10) | LANG_SPANISH for sub in SPANISH_SUBLANGUAGES]


class MsiError(RuntimeError):
    pass


def _dll():
    if sys.platform != "win32":
        raise MsiError("Windows Installer databases are handled on Windows only")
    dll = ctypes.WinDLL("msi")
    H = wintypes.DWORD
    signatures = {
        "MsiOpenDatabaseW": (wintypes.LPCWSTR, ctypes.c_void_p, ctypes.POINTER(H)),
        "MsiDatabaseCommit": (H,),
        "MsiCloseHandle": (H,),
        "MsiDatabaseOpenViewW": (H, wintypes.LPCWSTR, ctypes.POINTER(H)),
        "MsiViewExecute": (H, H),
        "MsiViewFetch": (H, ctypes.POINTER(H)),
        "MsiViewClose": (H,),
        "MsiCreateRecord": (wintypes.UINT,),
        "MsiRecordSetStringW": (H, wintypes.UINT, wintypes.LPCWSTR),
        "MsiRecordSetStreamW": (H, wintypes.UINT, wintypes.LPCWSTR),
        "MsiRecordGetStringW": (H, wintypes.UINT, wintypes.LPWSTR, ctypes.POINTER(wintypes.DWORD)),
        "MsiDatabaseGenerateTransformW": (H, H, wintypes.LPCWSTR, ctypes.c_int, ctypes.c_int),
        "MsiCreateTransformSummaryInfoW": (H, H, wintypes.LPCWSTR, ctypes.c_int, ctypes.c_int),
        "MsiGetSummaryInformationW": (H, wintypes.LPCWSTR, wintypes.UINT, ctypes.POINTER(H)),
        "MsiSummaryInfoSetPropertyW": (H, wintypes.UINT, wintypes.UINT, ctypes.c_int, ctypes.c_void_p,
                                       wintypes.LPCWSTR),
        "MsiSummaryInfoGetPropertyW": (H, wintypes.UINT, ctypes.POINTER(wintypes.UINT), ctypes.POINTER(ctypes.c_int),
                                       ctypes.c_void_p, wintypes.LPWSTR, ctypes.POINTER(wintypes.DWORD)),
        "MsiSummaryInfoPersist": (H,),
    }
    for name, argtypes in signatures.items():
        function = getattr(dll, name)
        function.argtypes = argtypes
        function.restype = H if name == "MsiCreateRecord" else wintypes.UINT
    return dll


def _check(code: int, what: str) -> None:
    if code != _ERROR_SUCCESS:
        raise MsiError(f"{what} failed with Windows Installer error {code}")


class _Database:
    """An open .msi; ``commit()`` writes it, closing without it discards the changes."""

    def __init__(self, path: Path, mode: int):
        self.dll = _dll()
        self.handle = wintypes.DWORD()
        _check(self.dll.MsiOpenDatabaseW(str(path), ctypes.c_void_p(mode), ctypes.byref(self.handle)),
               f"opening {path}")

    def __enter__(self) -> "_Database":
        return self

    def __exit__(self, *exc) -> None:
        self.dll.MsiCloseHandle(self.handle)

    def commit(self) -> None:
        _check(self.dll.MsiDatabaseCommit(self.handle), "commit")

    def execute(self, query: str, *values: str, stream: Path | None = None) -> None:
        """Run a query; ``values`` fill its ``?`` in order, and ``stream`` the next one, from a file."""

        view = wintypes.DWORD()
        _check(self.dll.MsiDatabaseOpenViewW(self.handle, query, ctypes.byref(view)), query)
        record = self.dll.MsiCreateRecord(len(values) + (stream is not None)) if values or stream else 0
        try:
            for i, value in enumerate(values, start=1):
                _check(self.dll.MsiRecordSetStringW(record, i, value), "record")
            if stream is not None:
                _check(self.dll.MsiRecordSetStreamW(record, len(values) + 1, str(stream)), "stream")
            _check(self.dll.MsiViewExecute(view, record), query)
        finally:
            if record:
                self.dll.MsiCloseHandle(record)
            self.dll.MsiViewClose(view)
            self.dll.MsiCloseHandle(view)

    def column(self, query: str) -> list[str]:
        """The first column of every row of a SELECT."""

        view = wintypes.DWORD()
        _check(self.dll.MsiDatabaseOpenViewW(self.handle, query, ctypes.byref(view)), query)
        rows = []
        try:
            _check(self.dll.MsiViewExecute(view, 0), query)
            while True:
                record = wintypes.DWORD()
                code = self.dll.MsiViewFetch(view, ctypes.byref(record))
                if code == _ERROR_NO_MORE_ITEMS:
                    break
                _check(code, query)
                size = wintypes.DWORD(1024)
                buffer = ctypes.create_unicode_buffer(size.value)
                _check(self.dll.MsiRecordGetStringW(record, 1, buffer, ctypes.byref(size)), "field")
                rows.append(buffer.value)
                self.dll.MsiCloseHandle(record)
        finally:
            self.dll.MsiViewClose(view)
            self.dll.MsiCloseHandle(view)
        return rows

    def _summary(self, updates: int) -> wintypes.DWORD:
        summary = wintypes.DWORD()
        _check(self.dll.MsiGetSummaryInformationW(self.handle, None, updates, ctypes.byref(summary)), "summary")
        return summary

    def template(self) -> str:
        """The Template summary property: platform;languages."""

        summary = self._summary(0)
        try:
            kind, number = wintypes.UINT(), ctypes.c_int()
            size = wintypes.DWORD(1024)
            buffer = ctypes.create_unicode_buffer(size.value)
            _check(self.dll.MsiSummaryInfoGetPropertyW(summary, _PID_TEMPLATE, ctypes.byref(kind),
                                                       ctypes.byref(number), None, buffer, ctypes.byref(size)),
                   "Template")
            return buffer.value
        finally:
            self.dll.MsiCloseHandle(summary)

    def set_template(self, value: str) -> None:
        self.set_summary(_PID_TEMPLATE, value)

    def set_summary(self, pid: int, value: str) -> None:
        summary = self._summary(1)
        try:
            _check(self.dll.MsiSummaryInfoSetPropertyW(summary, pid, _VT_LPSTR, 0, None, value), f"summary {pid}")
            _check(self.dll.MsiSummaryInfoPersist(summary), "summary")
        finally:
            self.dll.MsiCloseHandle(summary)


def template(msi: Path) -> str:
    with _Database(msi, _OPEN_READONLY) as db:
        return db.template()


def storages(msi: Path) -> list[str]:
    """Names of the sub-storages of a package: its embedded transforms."""

    with _Database(msi, _OPEN_READONLY) as db:
        return db.column("SELECT `Name` FROM `_Storages`")


def property_value(msi: Path, name: str) -> str | None:
    with _Database(msi, _OPEN_READONLY) as db:
        rows = db.column(f"SELECT `Value` FROM `Property` WHERE `Property`='{name}'")
    return rows[0] if rows else None


def related_products(upgrade_code: str) -> list[str]:
    """ProductCodes installed with this UpgradeCode, in any scope (MsiEnumRelatedProducts).

    A per-user package keeps its "Apps" entry with Windows Installer, not
    under HKCU's Uninstall key, so the installed products are asked here.
    """

    dll = _dll()
    dll.MsiEnumRelatedProductsW.argtypes = (wintypes.LPCWSTR, wintypes.DWORD, wintypes.DWORD, wintypes.LPWSTR)
    dll.MsiEnumRelatedProductsW.restype = wintypes.UINT
    found = []
    while True:
        buffer = ctypes.create_unicode_buffer(39)
        code = dll.MsiEnumRelatedProductsW(upgrade_code, 0, len(found), buffer)
        if code == _ERROR_NO_MORE_ITEMS:
            return found
        _check(code, "MsiEnumRelatedProducts")
        found.append(buffer.value)


def product_info(product: str, name: str) -> str | None:
    """An installed product's property (MsiGetProductInfo): VersionString, InstalledProductName,
    Publisher, AssignmentType (0 per-user, 1 per-machine), InstallLocation…"""

    dll = _dll()
    dll.MsiGetProductInfoW.argtypes = (wintypes.LPCWSTR, wintypes.LPCWSTR, wintypes.LPWSTR,
                                       ctypes.POINTER(wintypes.DWORD))
    dll.MsiGetProductInfoW.restype = wintypes.UINT
    size = wintypes.DWORD(1024)
    buffer = ctypes.create_unicode_buffer(size.value)
    code = dll.MsiGetProductInfoW(product, name, buffer, ctypes.byref(size))
    return buffer.value if code == _ERROR_SUCCESS else None


def set_property(msi: Path, name: str, value: str) -> None:
    with _Database(msi, _OPEN_TRANSACT) as db:
        db.execute("UPDATE `Property` SET `Value`=? WHERE `Property`=?", value, name)
        db.commit()


def set_version(msi: Path, version: str) -> None:
    """Make a copy of the package another version: ProductVersion and the version bounds of its Upgrade rows.

    For the upgrade and downgrade checks (check_installers.py, spec 044 RF-9,
    RF-10). The Upgrade table's versions are part of its primary key, so its
    rows are written again.
    """

    with _Database(msi, _OPEN_TRANSACT) as db:
        old = db.column("SELECT `Value` FROM `Property` WHERE `Property`='ProductVersion'")[0]
        columns = ("UpgradeCode", "VersionMin", "VersionMax", "Language", "Attributes", "Remove", "ActionProperty")
        rows = list(zip(*(db.column(f"SELECT `{c}` FROM `Upgrade`") for c in columns)))
        db.execute("DELETE FROM `Upgrade`")
        for code, low, high, language, attributes, remove, action in rows:
            low, high = (version if v == old else v for v in (low, high))
            values = ", ".join(f"'{v}'" for v in (code, low, high, language))
            db.execute(f"INSERT INTO `Upgrade` ({', '.join(f'`{c}`' for c in columns)}) "
                       f"VALUES ({values}, {int(attributes)}, '{remove}', '{action}')")
        db.execute("UPDATE `Property` SET `Value`=? WHERE `Property`='ProductVersion'", version)
        db.commit()


def set_package_code(msi: Path, code: str) -> None:
    """A new PackageCode: Windows Installer then treats the file as a different package."""

    with _Database(msi, _OPEN_TRANSACT) as db:
        db.set_summary(_PID_REVNUMBER, code)
        db.commit()


def remove_property(msi: Path, name: str) -> None:
    """Delete a row of the Property table, so the property starts empty."""

    with _Database(msi, _OPEN_TRANSACT) as db:
        db.execute("DELETE FROM `Property` WHERE `Property`=?", name)
        db.commit()


def embed_language(base: Path, localized: Path, lcids: list[int]) -> None:
    """Embed in ``base`` the transform from it to ``localized``, once per LCID, and list them in the Template.

    The two packages must come from the same source with the same ProductCode:
    the transform then holds only the translated texts.
    """

    with tempfile.TemporaryDirectory(prefix="ogr-data-mst-") as folder:
        transform = Path(folder) / "language.mst"
        with _Database(base, _OPEN_READONLY) as reference, _Database(localized, _OPEN_READONLY) as target:
            dll = reference.dll
            _check(dll.MsiDatabaseGenerateTransformW(target.handle, reference.handle, str(transform), 0, 0),
                   "transform")
            # no error suppressed and no validation: Windows Installer picks it by its name, the LCID
            _check(dll.MsiCreateTransformSummaryInfoW(target.handle, reference.handle, str(transform), 0, 0),
                   "transform summary")
        with _Database(base, _OPEN_TRANSACT) as db:
            for lcid in lcids:
                db.execute("INSERT INTO `_Storages` (`Name`, `Data`) VALUES (?, ?)", str(lcid), stream=transform)
            platform, _, languages = db.template().partition(";")
            listed = [lang for lang in languages.split(",") if lang] or [str(ENGLISH)]
            listed += [str(lcid) for lcid in lcids if str(lcid) not in listed]
            db.set_template(f"{platform};{','.join(listed)}")
            db.commit()


def create_minimal(path: Path, product_language: int, title: str) -> None:
    """A tiny package with a Property table and a Template, for the tests (no WiX needed)."""

    with _Database(path, _OPEN_CREATE) as db:
        db.execute("CREATE TABLE `Property` (`Property` CHAR(72) NOT NULL, `Value` LONGCHAR NOT NULL "
                   "PRIMARY KEY `Property`)")
        # the transform summary reads ProductCode, ProductVersion and UpgradeCode
        for name, value in (("ProductLanguage", str(product_language)), ("ProductName", title),
                            ("ProductCode", "{3C7E1C6A-6F1B-4B44-9C1F-2D1B044A0001}"), ("ProductVersion", "1.0.0"),
                            ("UpgradeCode", "{3C7E1C6A-6F1B-4B44-9C1F-2D1B044A0002}")):
            db.execute("INSERT INTO `Property` (`Property`, `Value`) VALUES (?, ?)", name, value)
        db.set_template(f"x64;{product_language}")
        db.commit()
