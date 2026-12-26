# CG Runtime Export Standard — 2026-11-23

Status: active
Contract: `cg_pixel_contract_v5`

## Geometry

- Native generation / approval master:
  - OpenAI `gpt-image-2.6-flare`: **1536 × 864** (request `aspect_ratio=16:9` only, no `size`)
  - Seedream 5.5 `bytedance-seed/seedream-5-5`, **1536 × 864** (1.5K 16:9)
  - Grok `x-ai/grok-imagine-image-2.0`: **1280 × 720** (1K 16:9)
  - Hunyuan `tencent/hy-image-v3.5-preview`: **1024 × 576** (1K 16:9)
- Runtime export: **960 × 540**
- Scale: **62.5%** for OpenAI and Seedream (5/8); **75%** for Grok (3/4); **93.75%** for Hunyuan (15/16)
- Resample: **Lanczos** by default (`box`/`bicubic` available for testing only)
- Output: **PNG, lossless**
- Display reference: 1920 × 1080 (2× nearest), not the runtime file
- The game displays event and ending CGs with nearest-neighbor sampling (`FilterMode.Point`).

## Rationale

OpenAI 16:9 currently defaults to **1536×864** when only `aspect_ratio=16:9` is sent; sending `size=1280x720` causes a fallback to 1672×941, so OpenAI must not send `size`.
Grok 1K 16:9 is **1280×720**.
The three standard canvases map to 960×540 by exact uniform factors of 5/8, 3/4 and 15/16 respectively.

## Built-in ImageGen

The built-in tool has also returned **1672×941** and **1671×941**. These observed sizes have a separate, verified export path. Record the actual dimensions, retain the native master and use the final approved image for export, even if an earlier draft came from Grok.

1. Inspect the native image and check the crop at 960×540. The full-frame illustration must fill the 16:9 viewport without stretching. Preserve intentional framing, ear tips, fingertips and the space for the game's caption.
2. Apply one centered Lanczos fit directly from the approved opaque master. The equivalent Pillow operation is `ImageOps.fit(master.convert("RGB"), (960, 540), method=Image.Resampling.LANCZOS, centering=(0.5, 0.5))`. Save lossless PNG. Avoid intermediate resize passes, padding and forced aspect changes.
3. Reopen the PNG, verify resolution, compare at 1× and 2× nearest and record both hashes. The 1671×941 source for 《莉迪亚邀请》 V5 reproduces [the shipped PNG](../Textures/Items/er_event_harem_bath_cg.png) pixel for pixel. The local approval record is `Art/lydia-invitation-cg-2026-11-25/APPROVED.json`.

`tools/export_cg_runtime_960.py` selects `centered_fit` automatically for these two sizes. Its report records the original dimensions, geometry, scale and both file hashes. Use the opaque original directly.

## Rules

- Approve and QC at the provider-specific native master: OpenAI or Seedream **1536×864**, Grok **1280×720**, Hunyuan **1024×576**.
- Use `tools/export_cg_runtime_960.py` for all five supported sizes. The three exact 16:9 sizes use `uniform_resize`.
- Do not use generative re-grid or style pass for the runtime export.
- Install only the reviewed 960×540 export of the approved master. Check the runtime asset key and compare the file hash against the approved export.
- Existing 1664×936 CGs are frozen; do not mix them into this standard.
- `release-files.json` must be updated after any runtime replacement.

## Tool

```powershell
python tools/export_cg_runtime_960.py <native_master.png> <runtime960x540.png> --filter lanczos
```

The tool accepts 1536×864 (OpenAI or Seedream), 1672×941 and 1671×941 (OpenAI), 1280×720 (Grok) or 1024×576 (Hunyuan). The v2.9.2 ledger identifies the provider for 1536×864 masters. For an unmanaged Seedream master use `--provider seedream`. Keep trial exports in the art working directory, separate from installed textures.
