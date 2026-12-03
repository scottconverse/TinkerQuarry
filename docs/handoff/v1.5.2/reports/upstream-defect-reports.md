# Upstream defect reports filed for SolidCraft 0.52.0

Filed 2026-12-02 against `tangency-labs/solidcraft` from the project owner's GitHub identity (`scottconverse`). One issue per defect. No comments were added to existing issues, and no pull requests were opened.

## 1. Intermittent software-renderer (WARP) startup

- URL: https://github.com/tangency-labs/solidcraft/issues/25550
- Title: Windows Dx12: intermittent WARP (software) startup on a healthy AMD Radeon 8060S, where the window stops responding to mouse input
- Summary: On 0.52.0 (`4ae1032c`), five of nine launches on 2026-12-02 started on the Microsoft Basic Render Driver instead of the AMD Radeon 8060S. Under WARP the window stops responding to mouse input and the process burns CPU, which looks like a hang. Launches that got the hardware GPU are recorded for contrast.
- Related, not duplicates: #25341 (software renderer stays selected after a startup crash, 0.53.0); #24548 and #25344 (WARP on an Intel HD 4600 with no D3D12 driver).

## 2. Parameters dialog discards an uncommitted Expression edit

- URL: https://github.com/tangency-labs/solidcraft/issues/25551
- Title: Change Parameters: pressing OK discards an uncommitted Expression edit without warning
- Summary: Typing a new value into a parameter's Expression cell and pressing OK before the cell loses focus closes the dialog without applying the edit. The model keeps the old value, and a following Save writes the unchanged document. The value only commits on focus loss.

## Evidence used

- `%LOCALAPPDATA%\SolidCraft\logs\solidcraft.log` and `solidcraft.previous*.log`: the `[warn egui_wgpu] Software rasterizer detected ... "Microsoft Basic Render Driver"` lines at 14:06:17, 14:07:43, 14:15:56 and 14:27:28 on 2026-12-02.
- `%LOCALAPPDATA%\SolidCraft\crashes\20261202-135958-9984e0818631c021\report.json`: `system.environment` records `Renderer: Dx12 AMD Radeon(TM) 8060S Graphics (IntegratedGpu, driver 32.0.31041.1004 ), MSAA 4x`.
- `plate-experiment/desktop-session-log.md`: the six-launch timeline, the CPU observation, and the display/session checks.
- `plate-experiment/desktop-edit-verification.md`, section "Product findings": the OK/focus-loss reproduction and the accessibility-tree method.

## Notes

- The repository is public and its issue tracker accepts new issues. Both issues were created by the authenticated GitHub CLI and are open.
- The version under test was 0.52.0; neither defect was retested on a newer nightly.
