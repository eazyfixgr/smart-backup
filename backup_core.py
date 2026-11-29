#!/usr/bin/env python3
# -*- coding: utf-8 -*-

"""backup_core.py - Πυρήνας λογικής του Easy Backup (χωρίς γραφικό περιβάλλον)."""

import ctypes
import errno
import json
import os
import shutil
import string
import sys
import time
from ctypes import wintypes, byref, create_string_buffer, sizeof

DEFAULT_SETTINGS = {
    "source_folders": [],
    "copy_mode": "with_folder",
    "direction": "to_usb",
    "show_two_buttons": True,
}


def get_app_dir():
    """Ο φάκελος όπου βρίσκεται το πρόγραμμα (και το settings.json)."""
    if getattr(sys, "frozen", False):
        return os.path.dirname(sys.executable)
    return os.path.dirname(os.path.abspath(__file__))


CONFIG_FILE = os.path.join(get_app_dir(), "settings.json")

EXCLUDED_FOLDERS = {
    "System Volume Information",
    "$Recycle.Bin",
    "RECYCLER",
    "RECYCLED",
    "Windows",
    "Program Files",
    "Program Files (x86)",
    "boot",
    "EFI",
    "$SysReset",
    "System32",
    "SysWOW64",
    "Config.Msi",
    "Cache",
    "Temp",
    "Temporary Internet Files",
    "MSOCache",
    "PerfLogs",
    "Recovery",
    "System",
    "AppData",
}

EXCLUDED_FOLDERS_LOWER = {name.lower() for name in EXCLUDED_FOLDERS}

EXCLUDED_FILE_NAMES = {
    "thumbs.db",
    "thumbs.db:encryptable",
    "ehthumbs.db",
    "ehthumbs_vista.db",
    "desktop.ini",
    "folder.ini",
    "icon\r",
    ".ds_store",
    "autorun.inf",
    "msdownld.tmp",
}

EXCLUDED_FILE_SUFFIXES = (".tmp", ".temp", ".part", ".crdownload")
EXCLUDED_FILE_PREFIXES = ("~$",)

FILE_ATTRIBUTE_SYSTEM = 0x4
FILE_ATTRIBUTE_DIRECTORY = 0x10

SEM_FAILCRITICALERRORS = 0x0001
SEM_NOGPFAULTERRORBOX = 0x0002
SEM_NOALIGNMENTFAULTEXCEPT = 0x0004
SEM_NOOPENFILEERRORBOX = 0x8000

kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)

SetErrorMode = kernel32.SetErrorMode
SetErrorMode.argtypes = [wintypes.UINT]
SetErrorMode.restype = wintypes.UINT

IOCTL_STORAGE_QUERY_PROPERTY = 0x2D1400
STORAGE_DEVICE_PROPERTY = 0
PROPERTY_STANDARD_QUERY = 0
BUS_TYPE_USB = 7


class STORAGE_PROPERTY_QUERY(ctypes.Structure):
    _fields_ = [
        ("PropertyId", ctypes.c_ulong),
        ("QueryType", ctypes.c_ulong),
        ("AdditionalParameters", ctypes.c_byte * 1),
    ]


class STORAGE_DEVICE_DESCRIPTOR(ctypes.Structure):
    _fields_ = [
        ("Version", ctypes.c_ulong),
        ("Size", ctypes.c_ulong),
        ("DeviceType", ctypes.c_byte),
        ("DeviceTypeModifier", ctypes.c_byte),
        ("RemovableMedia", ctypes.c_byte),
        ("CommandQueueing", ctypes.c_byte),
        ("VendorIdOffset", ctypes.c_ulong),
        ("ProductIdOffset", ctypes.c_ulong),
        ("ProductRevisionOffset", ctypes.c_ulong),
        ("SerialNumberOffset", ctypes.c_ulong),
        ("BusType", ctypes.c_ulong),
        ("RawPropertiesLength", ctypes.c_ulong),
        ("RawDeviceProperties", ctypes.c_byte * 1),
    ]


def disable_drive_error_dialogs():
    return SetErrorMode(SEM_FAILCRITICALERRORS | SEM_NOOPENFILEERRORBOX)


def restore_error_mode(old_mode):
    SetErrorMode(old_mode)


def is_usb_drive(drive_letter):
    """True αν η μονάδα (π.χ. 'D:') είναι συνδεδεμένη μέσω USB."""
    old_mode = disable_drive_error_dialogs()
    handle = None
    try:
        drive_path = f"\\\\.\\{drive_letter[0]}:"
        handle = kernel32.CreateFileW(
            drive_path,
            0x80000000,
            0x00000003,
            None,
            3,
            0,
            None,
        )
        if handle == -1 or handle is None:
            return False

        query = STORAGE_PROPERTY_QUERY()
        query.PropertyId = STORAGE_DEVICE_PROPERTY
        query.QueryType = PROPERTY_STANDARD_QUERY

        buffer_size = 1024
        buffer = create_string_buffer(buffer_size)
        bytes_returned = wintypes.DWORD(0)

        success = kernel32.DeviceIoControl(
            handle,
            IOCTL_STORAGE_QUERY_PROPERTY,
            byref(query),
            sizeof(query),
            buffer,
            buffer_size,
            byref(bytes_returned),
            None,
        )
        if not success:
            return False

        desc_ptr = ctypes.cast(buffer, ctypes.POINTER(STORAGE_DEVICE_DESCRIPTOR))
        desc = desc_ptr.contents
        if desc.Size < sizeof(STORAGE_DEVICE_DESCRIPTOR):
            return False
        return desc.BusType == BUS_TYPE_USB
    except Exception:
        return False
    finally:
        if handle is not None and handle != -1:
            kernel32.CloseHandle(handle)
        restore_error_mode(old_mode)


def load_settings():
    settings = dict(DEFAULT_SETTINGS)
    settings["source_folders"] = []
    if os.path.exists(CONFIG_FILE):
        try:
            with open(CONFIG_FILE, "r", encoding="utf-8") as f:
                loaded = json.load(f)
            if isinstance(loaded, dict):
                settings.update(loaded)
        except (OSError, ValueError):
            pass
    if not isinstance(settings.get("source_folders"), list):
        settings["source_folders"] = []
    if settings.get("copy_mode") not in ("with_folder", "without_folder"):
        settings["copy_mode"] = "with_folder"
    if settings.get("direction") not in ("to_usb", "to_pc"):
        settings["direction"] = "to_usb"
    settings["show_two_buttons"] = bool(settings.get("show_two_buttons", True))
    return settings


def save_settings(settings):
    tmp_path = CONFIG_FILE + ".tmp"
    with open(tmp_path, "w", encoding="utf-8") as f:
        json.dump(settings, f, ensure_ascii=False, indent=4)
    os.replace(tmp_path, CONFIG_FILE)


def is_drive_ready(drive):
    old_mode = disable_drive_error_dialogs()
    try:
        if os.path.exists(drive):
            with os.scandir(drive) as it:
                next(it, None)
            return True
        return False
    except (OSError, PermissionError, FileNotFoundError):
        return False
    finally:
        restore_error_mode(old_mode)


def find_usb_drives():
    """Λίστα με έτοιμες μονάδες USB (π.χ. ['D:\\', 'E:\\'])."""
    old_mode = disable_drive_error_dialogs()
    drives = []
    system_drive = os.environ.get("SystemDrive", "C:") + "\\"
    try:
        for letter in string.ascii_uppercase:
            drive = f"{letter}:\\"
            if not os.path.exists(drive):
                continue
            if drive == system_drive:
                continue
            if not is_drive_ready(drive):
                continue
            drive_type = ctypes.windll.kernel32.GetDriveTypeW(drive)
            if drive_type == 2:
                drives.append(drive)
            elif drive_type == 3 and is_usb_drive(drive):
                drives.append(drive)
    except Exception:
        pass
    finally:
        restore_error_mode(old_mode)
    return drives


def format_time(seconds):
    seconds = max(0, int(seconds))
    if seconds < 60:
        return f"{seconds} δευτερόλεπτα"
    if seconds < 3600:
        return f"{seconds // 60} λεπτά και {seconds % 60} δευτερόλεπτα"
    return f"{seconds // 3600} ώρες και {(seconds % 3600) // 60} λεπτά"


def get_file_size(size_bytes):
    if size_bytes < 1024:
        return f"{size_bytes} B"
    if size_bytes < 1024 * 1024:
        return f"{size_bytes / 1024:.1f} KB"
    if size_bytes < 1024 * 1024 * 1024:
        return f"{size_bytes / (1024 * 1024):.1f} MB"
    return f"{size_bytes / (1024 * 1024 * 1024):.2f} GB"


def is_excluded_file(name, full_path=None):
    """True για προσωρινά/συστημικά αρχεία που δεν πρέπει να αντιγράφονται."""
    lower = name.lower().strip()
    if not lower:
        return True
    if lower in EXCLUDED_FILE_NAMES:
        return True
    if lower.startswith(EXCLUDED_FILE_PREFIXES):
        return True
    if lower.endswith(EXCLUDED_FILE_SUFFIXES):
        return True
    if full_path is not None:
        try:
            attrs = getattr(os.stat(full_path), "st_file_attributes", 0)
            if attrs & FILE_ATTRIBUTE_SYSTEM and not attrs & FILE_ATTRIBUTE_DIRECTORY:
                return True
        except OSError:
            pass
    return False


def scan_root(root, cancel_check=None):
    """Επιστρέφει όλα τα αρχεία ενός φακέλου, παρακάμπτοντας αποκλεισμένους φακέλους."""
    found = []
    errors = []

    def onerror(err):
        errors.append(err)

    for root_dir, dirs, names in os.walk(root, onerror=onerror):
        dirs[:] = [d for d in dirs if d.lower() not in EXCLUDED_FOLDERS_LOWER]
        if cancel_check and cancel_check():
            break
        for name in names:
            found.append(os.path.join(root_dir, name))
    for err in errors:
        if is_usb_error(err):
            raise UsbUnavailable(str(err))
    return found


def collect_files(folders, direction, target_drive, copy_mode, cancel_check=None, log=None):
    """Συλλέγει τα αρχεία προς αντιγραφή. Επιστρέφει (λίστα, πλήθος junk)."""
    files = []
    junk = 0
    for folder in folders:
        if cancel_check and cancel_check():
            break
        folder = os.path.normpath(folder)
        if direction == "to_usb":
            source_root = folder
            file_type = "pc_to_usb"
        else:
            folder_name = os.path.basename(folder)
            if copy_mode == "with_folder":
                source_root = os.path.join(target_drive, folder_name)
            else:
                source_root = target_drive
            file_type = "usb_to_pc"

        if not os.path.isdir(source_root):
            if log:
                if direction == "to_usb":
                    log(f"⚠ Ο φάκελος {folder} δεν βρέθηκε ή δεν είναι προσβάσιμος.")
                else:
                    log(f"⚠ Δεν βρέθηκε ο φάκελος {os.path.basename(folder)} στο USB.")
            continue

        try:
            paths = scan_root(source_root, cancel_check)
        except UsbUnavailable:
            raise
        for path in paths:
            name = os.path.basename(path)
            if is_excluded_file(name, path):
                junk += 1
                continue
            files.append((path, folder, file_type))
    return files, junk


def compute_destination(src_path, folder, file_type, target_drive, copy_mode):
    folder = os.path.normpath(folder)
    if file_type == "pc_to_usb":
        base = os.path.dirname(folder) if copy_mode == "with_folder" else folder
        rel = os.path.relpath(src_path, base)
        return os.path.join(target_drive, rel)
    if copy_mode == "with_folder":
        usb_source = os.path.join(target_drive, os.path.basename(folder))
        rel = os.path.relpath(src_path, usb_source)
    else:
        rel = os.path.relpath(src_path, target_drive)
    return os.path.join(folder, rel)


def is_same_file(src, dest, direction):
    try:
        src_size = os.path.getsize(src)
        dest_size = os.path.getsize(dest)
        if src_size != dest_size:
            return False
        src_mtime = os.path.getmtime(src)
        dest_mtime = os.path.getmtime(dest)
    except (OSError, PermissionError):
        return False
    tolerance = 2.0 if direction == "to_usb" else 1.0
    return abs(src_mtime - dest_mtime) <= tolerance


USB_ERROR_WINERRORS = {21, 22, 53, 55, 64, 433, 1117, 1167}
DISK_FULL_WINERRORS = {39, 112}
USB_LOST_HINTS = (
    "no disk",
    "device not ready",
    "not ready",
    "media is not present",
    "device is not connected",
    "cannot find the device",
)


class UsbUnavailable(Exception):
    pass


class DiskFull(Exception):
    pass


class FileSkipped(Exception):
    pass


def is_usb_error(exc):
    winerror = getattr(exc, "winerror", None)
    if winerror in USB_ERROR_WINERRORS:
        return True
    text = str(exc).lower()
    return any(hint in text for hint in USB_LOST_HINTS)


def is_disk_full_error(exc):
    return getattr(exc, "winerror", None) in DISK_FULL_WINERRORS or getattr(exc, "errno", None) == errno.ENOSPC


def copy_file(src, dest, retries=2, delay=0.4):
    """Αντιγράφει ένα αρχείο με λίγες επαναλήψεις σε προσωρινά σφάλματα."""
    last_error = None
    for attempt in range(retries + 1):
        try:
            parent = os.path.dirname(dest)
            if parent:
                os.makedirs(parent, exist_ok=True)
            shutil.copy2(src, dest)
            return
        except (FileNotFoundError, NotADirectoryError) as exc:
            if not os.path.exists(src):
                raise FileSkipped(src) from exc
            last_error = exc
        except PermissionError as exc:
            last_error = exc
        except OSError as exc:
            if is_usb_error(exc):
                raise UsbUnavailable(str(exc)) from exc
            if is_disk_full_error(exc):
                raise DiskFull(str(exc)) from exc
            if exc.errno == errno.ENOENT and not os.path.exists(src):
                raise FileSkipped(src) from exc
            last_error = exc
        if attempt < retries:
            time.sleep(delay)
    if last_error is not None:
        raise last_error
    raise OSError(f"Αδυναμία αντιγραφής: {src}")


STATUS_DONE = "done"
STATUS_DONE_WITH_ERRORS = "done_with_errors"
STATUS_CANCELLED = "cancelled"
STATUS_USB_ERROR = "usb_error"
STATUS_DISK_FULL = "disk_full"
STATUS_EMPTY = "empty"
STATUS_ERROR = "error"


class BackupTask:
    """Εκτελεί το backup. Μπορεί να τρέξει σε ξεχωριστό thread."""

    MAX_LOGGED_ERRORS = 20

    def __init__(self, folders, direction, target_drive, copy_mode,
                 log=None, progress=None):
        self.folders = list(folders)
        self.direction = direction
        self.target_drive = target_drive
        self.copy_mode = copy_mode
        self.log_cb = log
        self.progress_cb = progress
        self.cancel_flag = False

    def cancel(self):
        self.cancel_flag = True

    def _log(self, message):
        if self.log_cb:
            self.log_cb(message)

    def _progress(self, start_time, current, total):
        if not self.progress_cb:
            return
        pct = int(current / total * 100) if total else 0
        elapsed = time.time() - start_time
        remaining = (elapsed / current) * (total - current) if current > 0 else 0
        self.progress_cb(pct, current, total, remaining)

    def _result(self, **overrides):
        result = {
            "status": STATUS_DONE,
            "copied": 0,
            "skipped": 0,
            "failed": 0,
            "junk": 0,
            "bytes_copied": 0,
            "duration": 0.0,
            "target_drive": self.target_drive,
            "direction": self.direction,
        }
        result.update(overrides)
        return result

    def run(self):
        start_time = time.time()
        result = self._result()
        logged_errors = 0
        try:
            self._log(
                f"Έναρξη αντιγραφής {'προς' if self.direction == 'to_usb' else 'από'} USB: "
                f"{self.target_drive}"
            )
            try:
                files, junk = collect_files(
                    self.folders,
                    self.direction,
                    self.target_drive,
                    self.copy_mode,
                    cancel_check=lambda: self.cancel_flag,
                    log=self._log,
                )
            except UsbUnavailable:
                result["status"] = STATUS_USB_ERROR
                return result
            result["junk"] = junk
            if junk:
                self._log(f"Παραλείφθηκαν {junk} προσωρινά/συστημικά αρχεία (π.χ. thumbs.db).")

            total = len(files)
            if total == 0:
                result["status"] = STATUS_CANCELLED if self.cancel_flag else STATUS_EMPTY
                return result

            copied = skipped = failed = bytes_copied = 0
            for current, (src, folder, file_type) in enumerate(files, start=1):
                if self.cancel_flag:
                    break
                dest = compute_destination(
                    src, folder, file_type, self.target_drive, self.copy_mode
                )
                if os.path.exists(dest) and is_same_file(src, dest, self.direction):
                    skipped += 1
                    self._progress(start_time, current, total)
                    continue
                try:
                    copy_file(src, dest)
                    copied += 1
                    try:
                        bytes_copied += os.path.getsize(src)
                    except OSError:
                        pass
                except FileSkipped:
                    skipped += 1
                except UsbUnavailable:
                    result.update(
                        status=STATUS_USB_ERROR,
                        copied=copied,
                        skipped=skipped,
                        failed=failed,
                        bytes_copied=bytes_copied,
                    )
                    return self._finish(result, start_time)
                except DiskFull:
                    result.update(
                        status=STATUS_DISK_FULL,
                        copied=copied,
                        skipped=skipped,
                        failed=failed,
                        bytes_copied=bytes_copied,
                    )
                    return self._finish(result, start_time)
                except OSError as exc:
                    failed += 1
                    if logged_errors < self.MAX_LOGGED_ERRORS:
                        self._log(
                            f"⚠ Δεν αντιγράφηκε: {os.path.basename(src)} ({exc})"
                        )
                        logged_errors += 1
                        if logged_errors == self.MAX_LOGGED_ERRORS:
                            self._log("⚠ Περισσότερα σφάλματα δεν θα εμφανιστούν εδώ.")
                self._progress(start_time, current, total)

            result.update(
                copied=copied,
                skipped=skipped,
                failed=failed,
                bytes_copied=bytes_copied,
            )
            if self.cancel_flag:
                result["status"] = STATUS_CANCELLED
            elif failed and copied == 0 and skipped == 0:
                result["status"] = STATUS_ERROR
            elif failed:
                result["status"] = STATUS_DONE_WITH_ERRORS
            else:
                result["status"] = STATUS_DONE
            return self._finish(result, start_time)
        except Exception as exc:
            self._log(f"❌ Απρόσμενο σφάλμα: {exc}")
            result["status"] = STATUS_ERROR
            return self._finish(result, start_time)

    def _finish(self, result, start_time):
        result["duration"] = time.time() - start_time
        return result
