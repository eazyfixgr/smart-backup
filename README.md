# Smart Backup

A simple, reliable backup tool for Windows — copy your important folders to an external drive or USB with one click.

> **Download:** grab the latest `SmartBackup.exe` from the [Releases](https://github.com/eazyfixgr/smart-backup/releases) page. No installation required.

## Features

- New simple, elderly-friendly interface with large buttons and clear status
- Copy PC → USB **and** USB → PC
- Choose multiple source folders
- Copy with or without the parent folder
- Detect connected USB drives and review them in Settings
- Skip files that already exist (same size + date)
- Progress bar with remaining time, cancel button and a detailed log
- Safer copying with retries, USB-disconnect and disk-full handling — files are never deleted
- Choose one or two action buttons in Settings
- Portable single EXE, no installation required

## Getting started (run from source)

```bash
python easy_backup.py
```

## Build a standalone EXE

Double-click **`build_exe.bat`**. It installs PyInstaller and the requirements if needed, builds with `SmartBackup.spec` and writes:

```
release/SmartBackup-<version>-windows.exe
```

Change the version in `build_version.json` before a release. The same one-click script is used across the EazyFix Python apps.

Manual alternative:

```bash
python -m pip install pyinstaller
python -m PyInstaller --onefile --windowed --name SmartBackup easy_backup.py
```

The executable is created in `dist/SmartBackup.exe`.

## License

Released under the [MIT License](LICENSE).

---

# Smart Backup (Ελληνικά)

Απλό και αξιόπιστο εργαλείο δημιουργίας αντιγράφων ασφαλείας για Windows. Αντιγράφει επιλεγμένους φακέλους σε USB ή εξωτερικό δίσκο με ένα κλικ.

> **Λήψη:** κατεβάστε το `SmartBackup.exe` από τη σελίδα [Releases](https://github.com/eazyfixgr/smart-backup/releases).

## Δυνατότητες

- Νέα απλή εμφάνιση με μεγάλα κουμπιά και καθαρή ένδειξη κατάστασης
- Αντιγραφή Υπολογιστής → USB **και** USB → Υπολογιστής
- Επιλογή πολλών φακέλων
- Αντιγραφή με ή χωρίς τον γονικό φάκελο
- Ανίχνευση συνδεδεμένων USB και προβολή τους στις Ρυθμίσεις
- Παράλειψη αρχείων που υπάρχουν ήδη (μέγεθος + ημερομηνία)
- Πρόοδος με εκτίμηση χρόνου, ακύρωση και λεπτομερές log
- Ασφαλέστερη αντιγραφή με επαναλήψεις και χειρισμό αποσύνδεσης USB / γεμάτου δίσκου — δεν διαγράφονται αρχεία
- Επιλογή ενός ή δύο κουμπιών στις Ρυθμίσεις
- Φορητό EXE χωρίς εγκατάσταση
