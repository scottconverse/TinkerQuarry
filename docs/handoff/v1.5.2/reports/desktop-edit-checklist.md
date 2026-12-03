# Supervised desktop edit: 5 mm plate to 8 mm bore

**What this tests.** Whether the SolidCraft desktop app, on this machine and this build, can open a
cache-free plate document, expose the parameter that drives the bore, rebuild the model when that
parameter changes, persist the change, reopen the saved document showing its history, and export
STEP and STL. This is a product-experience check. It is **not** a geometry check: the exported
files are measured separately by the metrology harness. A pass proves only this machine and this
build (0.52.0, Windows x64 portable).

**Who runs it.** the project owner, or someone he hands the machine to. Follow the steps in order, do not
improvise, and write down what you see even when it differs from what this checklist expects. An
aborted run with honest notes is a valid result; a run that skips the close-and-reopen step is not.

**Time.** 15–25 minutes for a first run, including the one-time extraction of the portable app.

**Preparation basis.** This checklist was written from the archive listing and checksums of the
verified portable build, the README shipped inside it, and the document container of the plate
file. The desktop app was not launched while preparing it.

---

## 0. Do not do these

- Do **not** install the MSI or run any installer. Use the portable zip only.
- Do **not** sign in, create an account, or enter any credentials. If the app asks, dismiss or skip.
- Do **not** open any file other than the one named here. No example designs, no other artifacts.
- Do **not** modify, save over, or "Save As" onto the original file under `evidence\promoted\`.
  You will work on a copy.
- Do **not** change `plate_w`, `plate_d`, `plate_h`, any feature name, or any other parameter.
- Do **not** install plugins, enable cloud features, or let the app open a browser.
- Do **not** delete the app folder or the working folder until the evidence is copied out.

## 1. Verify and extract the app (one time)

Archive: `WORKSPACE/solidcraft-phase1\downloads\solidcraft-windows-x64-portable.zip`
Size: 253,142,818 bytes
SHA-256: `F994C8B452F05CFB56569765EF3074C953F01B21260301D7944C1CA995BA04DA`

Check the hash (PowerShell):

```powershell
Get-FileHash "WORKSPACE/solidcraft-phase1\downloads\solidcraft-windows-x64-portable.zip" -Algorithm SHA256
```

The hash must match exactly. If it does not, stop and report it; do not run the app.

Extract:

```powershell
Expand-Archive -Path "WORKSPACE/solidcraft-phase1\downloads\solidcraft-windows-x64-portable.zip" -DestinationPath "WORKSPACE/solidcraft-phase1\desktop-v0520"
```

This creates:

```
WORKSPACE/solidcraft-phase1\desktop-v0520\solidcraft-0.52.0-windows-x64-portable\
    solidcraft.exe          <- the desktop app (start this one)
    solidcraft-cli.exe      <- command-line build (do not start)
    README.md
    LICENSE-APACHE, LICENSE-MIT, THIRD-PARTY-LICENSES.txt
```

Start `solidcraft.exe` from that folder. The Windows build is unsigned, so SmartScreen may show
"Windows protected your PC": choose **More info**, then **Run anyway**. That warning is expected
and is not a failure; note the exact wording if it appears.

If the app shows a start screen or a project browser, use **File > Open** (or Ctrl+O).

## 2. Stage a working copy of the plate document

Source (cache-free, no stored mesh or rebuild cache):

```
WORKSPACE/solidcraft-phase1\evidence\promoted\plate-5mm-rep1\plate5-cachefree.sc
```

Size 1,010 bytes, SHA-256 `B8F6C3A2A3ABBEE77D054344721C25D03211CF7A618743C9BDF9F3A8F8EBAE36`.
The three 5 mm repeats and `plate-8mm-01\plate5-source.sc` are byte-identical to this file, so any
of them is the same document; use the path above.

Create the working folder and copy the document:

```powershell
New-Item -ItemType Directory -Path "WORKSPACE/solidcraft-phase1\desktop-edit\exports" -Force
New-Item -ItemType Directory -Path "WORKSPACE/solidcraft-phase1\desktop-edit\evidence" -Force
Copy-Item "WORKSPACE/solidcraft-phase1\evidence\promoted\plate-5mm-rep1\plate5-cachefree.sc" "WORKSPACE/solidcraft-phase1\desktop-edit\plate5-edit-8mm.sc"
Get-FileHash "WORKSPACE/solidcraft-phase1\desktop-edit\plate5-edit-8mm.sc" -Algorithm SHA256
```

The copy's hash must still be `B8F6C3A2...EBAE36`. Work only on `plate5-edit-8mm.sc`.

The document you are about to open is expected to contain exactly these three features and these
parameters. This is what the GUI should show; it is the thing you are checking.

| Timeline feature | Type | What it carries |
|---|---|---|
| `Plate` | box | 50 mm × 50 mm × 10 mm from `plate_w`, `plate_d`, `plate_h` |
| `Bore` | sketch | one circle, radius 2.5 mm, diameter constrained by `d4` |
| `Bore Cut` | extrude cut | through the full plate height |

| Parameter | Expression | Role |
|---|---|---|
| `plate_w` | `50 mm` | plate width |
| `plate_d` | `50 mm` | plate depth |
| `plate_h` | `10 mm` | plate height |
| `bore_d` | `5 mm` | driving bore diameter; comment reads "driving bore diameter" |
| `d4` | `bore_d` | model parameter bound to the sketch diameter constraint |

## 3. Open the document and capture the starting state

1. **File > Open**, select
   `WORKSPACE/solidcraft-phase1\desktop-edit\plate5-edit-8mm.sc`.
2. Wait for the model to appear. There must be no "recover", "restore", "cache missing" or
   "rebuild failed" dialog. If one appears, capture its full text before dismissing it.
3. Open the **Parameters** panel (if it is not already visible, look under the View or panel menu).
4. Open the feature **timeline** or history list.

Capture evidence `01-open-before.png`: the whole window, showing the timeline and the Parameters
panel.

Record:

- Timeline entries, in order, exactly as labelled: ______________________
- `bore_d` expression as shown: ______________________
- `d4` (or the sketch diameter dimension label) as shown: ______________________
- Any dialog or warning text, verbatim: ______________________
- Approximate on-screen bore size relative to the 50 mm plate: ______________________

## 4. Make the edit

1. In the **Parameters** panel, select `bore_d`.
2. Change its expression from `5 mm` to `8 mm` and commit (Enter, or the panel's apply/check
   control).
3. Watch the model: the bore should visibly enlarge and the timeline should not grow new features.
4. If the app exposes the sketch dimension, open `Bore` (double-click it in the timeline) and
   confirm the diameter dimension now reads 8.000 mm and still points at `d4` / `bore_d`. Close the
   sketch editor without editing the dimension by hand.

Capture evidence `02-params-after.png`: Parameters panel showing `bore_d = 8 mm` and the rebuilt
model. If the sketch editor is open, also capture `03-sketch-dimension.png`.

Record:

- `bore_d` after the edit: ______________________
- `d4` / sketch diameter after the edit: ______________________
- Did the model rebuild without a separate "rebuild" command? yes / no
- Did any warning, error or solver message appear? Verbatim: ______________________

**If `bore_d` is not present or not editable**, stop. Do not edit the sketch's numeric dimension
directly: that can break the `d4 = bore_d` binding and would invalidate the test. Capture the
Parameters panel and report what is there.

## 5. Save, close completely, reopen

1. **File > Save** (Ctrl+S). Keep the same path and the `.sc` extension. If a format dialog appears,
   keep the native design format.
2. Note the saved file's size and hash:

```powershell
Get-Item "WORKSPACE/solidcraft-phase1\desktop-edit\plate5-edit-8mm.sc" | Select-Object Length,LastWriteTime
Get-FileHash "WORKSPACE/solidcraft-phase1\desktop-edit\plate5-edit-8mm.sc" -Algorithm SHA256
```

3. **File > Exit** (or close the window). Confirm the process is gone: open Task Manager, Details
   tab, and check that no `solidcraft.exe` remains. If it does, end it and note that you had to.
4. Start `solidcraft.exe` again from the same folder.
5. **File > Open** the saved `plate5-edit-8mm.sc`.
6. This cold reopen is the point of the test: the document must rebuild from its history, not from
   a cache.

Capture evidence `04-reopen-history.png`: the reopened window with the timeline and Parameters
visible.

Record:

- Reopen time, approximately: ______ seconds
- Timeline entries after reopen, exactly: ______________________
- `bore_d` after reopen: ______________________
- `d4` / sketch diameter after reopen: ______________________
- Bore size on screen, relative to the plate: ______________________
- Any "rebuild", "recovered", "cache", "missing reference" or "upgrade" dialog, verbatim:
  ______________________

## 6. Export STEP and STL

Export from the **reopened** document, not from the pre-close session. If you already exported
before closing, do it again now and mark the earlier files as superseded.

1. **File > Export** (or the export entry in the File menu).
2. Choose STEP, save as
   `WORKSPACE/solidcraft-phase1\desktop-edit\exports\plate5-8mm.step`.
3. Repeat for STL, save as
   `WORKSPACE/solidcraft-phase1\desktop-edit\exports\plate5-8mm.stl`.
4. If the export dialog offers tessellation or unit options, leave the defaults and note what they
   were.
5. Confirm both files exist and are non-zero:

```powershell
Get-ChildItem "WORKSPACE/solidcraft-phase1\desktop-edit\exports" | Select-Object Name,Length
Get-FileHash "WORKSPACE/solidcraft-phase1\desktop-edit\exports\plate5-8mm.step","WORKSPACE/solidcraft-phase1\desktop-edit\exports\plate5-8mm.stl" -Algorithm SHA256
```

Capture evidence `05-export-result.png` if any dialog, warning or summary is shown after export.

Record:

- STEP path, size, hash: ______________________
- STL path, size, hash: ______________________
- Export options used: ______________________
- Any warning or error, verbatim: ______________________

## 7. Evidence to hand back

Put everything in `WORKSPACE/solidcraft-phase1\desktop-edit\evidence\`:

- `01-open-before.png`, `02-params-after.png`, `03-sketch-dimension.png` (if captured),
  `04-reopen-history.png`, `05-export-result.png` (if captured).
- `plate5-edit-8mm.sc`, `plate5-8mm.step`, `plate5-8mm.stl` (copies; keep the originals in place).
- `record.md` with every blank above filled in, plus the app version shown in the app (Help > About
  or equivalent), the Windows version, and start/end times.
- `hashes.txt` with the SHA-256 of the saved document and both exports.

**Minimum evidence for a pass:** a before screenshot showing `bore_d = 5 mm` and the three-feature
timeline; an after screenshot showing `bore_d = 8 mm` with a visibly larger bore; a screenshot
after a full application restart showing the same three features, `bore_d = 8 mm`, and no cache or
recovery prompt; a saved `.sc`; a STEP and an STL exported from the reopened document; hashes and
sizes for all three; and a verbatim note of every dialog. Fewer than that, or a run that never
closed the app, is not a pass.

## 8. How to judge the result

- **Pass (product experience):** the app opened the cache-free document without a cache, exposed
  `bore_d` as an editable parameter, rebuilt the 5 mm bore to 8 mm in place, saved it, and after a
  full restart reopened it with the timeline `Plate` / `Bore` / `Bore Cut`, `bore_d = 8 mm`, the
  enlarged bore, and successful STEP and STL exports. No crash, no data-loss warning, no manual
  repair.
- **Fail:** the document will not open; the driving parameter is absent or read-only; the model
  does not rebuild; the save does not persist; the reopened document loses features, reverts to
  5 mm, or requires a cache; either export fails; or the app crashes.
- **Inconclusive:** the run stopped early, a step could not be completed as written, or the UI
  labels differ enough that the operator could not tell what was changed. Record what happened;
  do not force a verdict.

Geometry is not judged here. The STEP and STL are measured afterwards against the 8 mm analytic
values by the metrology harness, independently of anything the app reports.

## 9. If something goes wrong

| Symptom | Do this |
|---|---|
| SmartScreen "Windows protected your PC" | More info > Run anyway. Note it. Expected for this unsigned build. |
| App opens to a start screen or project list | File > Open, then the working copy path. |
| No Parameters panel visible | Check the View or panel menu. If still absent, capture the window and stop. |
| `bore_d` missing, read-only, or shows an expression other than `5 mm` | Capture the Parameters panel and stop. Do not edit the sketch dimension by hand. |
| Model does not change after editing `bore_d` | Capture the panel and the model, note the exact state, stop. Do not try other parameters. |
| Warning about a missing reference or a failed rebuild | Capture the full text, save nothing over the original, stop. |
| Export produces an empty or zero-byte file | Note it, try once more, then stop. Do not substitute another format. |
| App crashes | Note the step and time. Relaunch once and check whether the save persisted. Do not reinstall or install the MSI. |
