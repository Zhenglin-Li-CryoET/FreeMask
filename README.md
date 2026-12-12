# FreeMask for ChimeraX

[中文教程](README.zh-CN.md) · [Download v0.3.0 wheel](wheels/chimerax_freemask-0.3.0-py3-none-any.whl)

Paint a three-dimensional region with a spherical brush, keep or exclude density inside it, sculpt the surface and export a floating-point MRC mask. The reference map stays unchanged. FreeMask works on the full orthogonal grid, including grids with unequal voxel spacing.

## Install or upgrade

Run commands in the **ChimeraX command line**. If upgrading from an earlier version, save your masks, follow [Uninstall](#uninstall), restart ChimeraX and install 0.3.0.

Download the wheel above. Replace the example path with your local file, keeping the quotes.

```text
toolshed install "/path/to/chimerax_freemask-0.3.0-py3-none-any.whl"
```

Alternatively, download **Code → Download ZIP**, extract it and point the following command to the folder containing `bundle_info.xml` and `src/`.

```text
devel install "/path/to/FreeMask-main"
```

On Windows use a path like `"C:/Users/YourName/Downloads/FreeMask-main"`. FreeMask uses the desktop ChimeraX toolbar, map, surface and UI components, NumPy and SciPy ≥ 1.6.

Restart ChimeraX. Click **FreeMask → Panel** on the top toolbar. You can also use **Tools → Volume Data → FreeMask** or run `ui tool show FreeMask`.

## First mask

1. Open an MRC map and adjust its contour in Volume Viewer. In **Panel**, click **Refresh**, select the reference map, then click **Load**. The initial threshold is the lowest displayed surface level, or zero if none is available.
2. Select **Move**. Right-drag inside the 3D viewport to move the orange sphere relative to its current position. Hold **Shift before pressing the right button** and drag vertically for depth. Release before switching axes. Check **Center (Å)** to see the coordinates change.
3. Set **Radius (Å)** and click **Stamp** once. Choose **Entire region** and adjust the controls under **Live preview and export**.
4. Watch the overlay on the reference map. Teal marks the 0.5 boundary. With Soft edge or Low pass enabled, translucent blue marks 0.1. Click **Save MRC…** and choose the folder and filename. The dialog defaults to `.mrc`.

## FreeMask toolbar

| Section | Buttons and behavior |
| --- | --- |
| Map | **Panel** opens the settings. **Load** starts a new painting on the selected map. Reloading discards edits after confirmation. |
| Brush | **Move** positions the sphere. **Paint** adds a stroke. **Erase** subtracts it. Switch back to Move between separate regions. |
| Brush | **Center** returns to the grid center. **Stamp** adds one sphere or removes one in Erase mode. **Undo** restores a stroke in the current stage, up to ten depending on memory. |
| Surface | **Build** applies the selection. **Mesh** toggles triangles. **Pull** deforms the voxel field locally. Place the sphere on the boundary and use short drags to push or pull. |
| Output | **Save** opens the file dialog and exports the current full-resolution preview. Cancel leaves the mask untouched. |

### Selection and editing

- **Entire region** uses the painted shape alone.
- **Keep density ≥ threshold** follows density inside a roughly painted region.
- **Exclude density ≥ threshold** selects values below the threshold inside the region. Enable **Clip to original selection** to keep excluded voxels at zero even after expansion and feathering.

**Build surface** always starts from the original painting. Rebuilding or selecting **Back to region** discards surface edits and clears undo history. Save any version you want to keep first. Before Build, density settings update the preview directly. Build is optional for saving. After Build, changing the selection requires rebuilding or returning to the region. Pull updates the 0.5 isosurface through local deformation and does not select individual mesh vertices.

To make complementary masks, build and save Keep, then repeat with Exclude at the same threshold. Leave both surfaces unedited and set all four processing values to zero. Nonfinite density values are omitted from both.

### Live preview

Each adjustment recalculates from the editable field. Filters never accumulate. During a stroke you may briefly see the raw brush shape. Processing runs after a short pause. Save waits for the latest settings. Only the preview changes, leaving the reference map intact.

| Setting | Default | Effect |
| --- | --- | --- |
| Smooth σ | 1 px | Gaussian smoothing followed by thresholding at 0.5. Large values may erase thin features. |
| Extend | 0 px | Positive values expand, negative values shrink. |
| Soft edge | 3 px | Half-cosine falloff outside the solid mask. Use zero for a hard edge. |
| Low pass | Off | Gaussian filter on the floating-point mask after feathering. Enter the half-amplitude resolution in Å. Larger values blur more. Zero disables it. |
| Clip to original selection | Off | Final clipping can truncate the soft edge or a pulled region. |

Smooth, Extend and Soft edge use voxels. Low pass accounts for each axis spacing. For a resolution R, the Gaussian has σ = 0.1874 × R Å and nominal half-amplitude at 1/R. At 2 Å per voxel, a 3 px edge spans 6 Å. On anisotropic grids the physical width varies by axis. The distance and cosine approach is inspired by RELION and has not been checked for numerical equivalence.

### Troubleshooting

- **Right drag does nothing** — load a map, select **Move**, check **Right drag · Shift for depth**, and drag inside the graphics view. Click **Center** if coordinates change but the sphere is offscreen. Uncheck Right drag to restore normal mouse handling. If needed, inspect **Tools → General → Log**.
- **Empty mask** — test Entire region first. Lower the threshold for Keep or raise it for Exclude. Try less smoothing or erosion.
- **Export** — Save writes the full float32 grid, even if you cropped the display. MRC stores grid data. Temporary scene transforms are not saved.
- **Slow processing** — full-resolution previews, undo copies and distance transforms can require several GB. Start with a small map.

## Uninstall

Save results and close FreeMask. Run the following command in ChimeraX, then restart it. This applies to both installation methods. Saved MRC files remain on disk.

```text
toolshed uninstall ChimeraX-FreeMask
```

## Tests

Run `python -m unittest discover -s tests -v` with NumPy and SciPy. Install PyQt6 to include the offscreen gesture tests. Those tests use a simulated camera. Full ChimeraX desktop interaction and MRC round-trip validation remain pending.
