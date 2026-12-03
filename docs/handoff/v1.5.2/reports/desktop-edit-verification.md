# Desktop bore edit, performed and verified

SolidCraft 0.52.0 (`4ae1032c`, format `solidcraft/75`), portable build on `the Windows test host`.
The edit was made in the running desktop application, not headlessly, and then checked from a cold start with the CLI.

## What was done in the app

1. Opened the design from the **Start** page's recent list (`plate5-edit-8mm.sc`).
2. **Model** tab → **Change Parameters**. The `Manage` tab was not needed; it also exists, but only while a design is open. With no design open the window shows a tab named `Start page`, which is why the MANAGE tab appeared to be missing.
3. The dialog listed four user parameters: `plate_w` 50 mm, `plate_d` 50 mm, `plate_h` 10 mm, `bore_d` 5 mm, plus the model parameter `d4 = bore_d`.
4. Set `bore_d` to `8 mm`, pressed OK (which issues `parameters.change`), then Save (`file.save`).

## Result

Saved file: `plate5-edit-8mm.sc`, 41,479 bytes.

Cold measurement (`solidcraft-cli eval`), after the app was closed:

| Field | Value |
|---|---|
| `bore_d` | 8 mm |
| model parameter `d4` | 8 mm (follows `bore_d`) |
| bodies | 1 |
| faces | 7 (6 plane, 1 cylinder) |
| volume | 24,497.3451754256 mm³ |
| closed form | 24,497.345175425635 mm³ |
| `open_bodies_skipped` | 0 |
| timeline | Plate / Bore / Bore Cut, no warnings |

The 5 mm original is preserved unmodified as `plate5-5mm-baseline.sc`
(SHA-256 prefix `B8F6C3A2A3ABBEE7`).

## How the GUI was driven without a mouse

Mouse clicks do not reach this app's widgets: with the window confirmed in the foreground, a synthetic click at the cell's exact screen rectangle produced no edit box. It was driven instead through the accessibility tree that the app publishes:

- **Change Parameters** and **Save** accept the invoke pattern.
- A parameter's **Expression** cell must be put into edit mode with the **selection item** pattern; only then does a real edit field appear.
- The **OK** button accepts only the **toggle** pattern; invoke is rejected.
- Typed text in the expression cell commits on **focus loss**, not on SetValue.

## Product findings worth reporting upstream

1. **OK silently discards an uncommitted field edit.** Typing `8` into `bore_d` and pressing OK closed the dialog with the model still at 5 mm, no warning, and a subsequent Save wrote the unchanged 5 mm document. The value only takes effect if the field loses focus first. This cost a save cycle and would look to a user like the edit worked.
2. **Synthetic mouse input does not register** while the app is on the software rasterizer (`Microsoft Basic Render Driver`, WARP). The window is unresponsive to clicks that the same code path delivers successfully to a hardware-rendered instance.
3. **The software rasterizer fallback is intermittent and costly.** Observed on five of nine launches, including launches started by the user directly, with the process burning roughly one core continuously. It is not predicted by launch method.
