# CG Style Contract v5

Status: active  
Scope: all in-game CG assets  

## Reference selection · 2026-12-16

- **Event CGs, including intimate scenes**, use the single 1280×720 《一起醒来》 master at `Art/cg_style_master.png`. The [shipped scene](../Textures/Items/er_event_love_wakeup_cg.png) is its 960×540 rendering. Other approved scenes help check continuity.
- **Intimate scenes** follow [亲密场景](../Art/SCENE_CG_STYLE.md#亲密场景). 《棕色尘埃2》 informs the intended level of attraction, framing and gesture. The project controls character design, costume, location and pixel rendering. Follow the author's direction for each scene.
- **Ending pages** for E1, E3, E4 and E9 use the original game's `Art/场景参考/CG参考1.png` for cool violet shadows, broad value groups and localized warm light. Compare [《第二下》](../Textures/Items/er_ending_revolution_knock_cg.png). Runtime geometry is shared with events.
- Select identity and costume from the relevant `PortraitsHD/` assets, current character sheets and approved costume designs. Select a matching location from `Art/场景参考/` and check [staging](CG_LOCATION_AND_PLACEMENT_PLAN.md).
- The two source images above live in the local art archive. Verify them against `style_sources` in [the machine-readable contract](cg_style_contract.json). A fresh checkout can use the shipped scenes for visual checks while locating the originals.

## 1. Canonical geometry

Provider-specific master canvas (approval artifact):

| Provider | Native master | Export to 960×540 |
|---|---:|---:|
| OpenAI `openai/gpt-image-2.6-flare` | **1536 × 864** | **62.5%** (5/8) |
| Grok `x-ai/grok-imagine-image-2.0` | **1280 × 720** | **75%** (3/4) |
| Hunyuan `tencent/hy-image-v3.5-preview` | **1024 × 576** | **93.75%** (15/16) |

- OpenAI calls must use `aspect_ratio=16:9` only; do **not** send a `size` parameter. `1536×864` is the supported/default 16:9 output.
- Grok calls use 1K 16:9; explicit `size=1280x720` is supported.
- Hunyuan calls use 1K 16:9; current OpenRouter route returns 1024×576. Do not request 1280×720 or 4K for Hunyuan: they fall back to 1024×576 / 2048×1152.
- Runtime export: **960 × 540**, default **Lanczos**, output **lossless PNG**.
- Display reference: **1920 × 1080** (2× nearest display only).
- Native master pixel grid: **1× at the provider-specific master**, not forced 2×2 or 4×4 blocks.
- All CG layers (background, character, props) share the same provider-specific master grid.
- Built-in ImageGen has also returned 1672×941 and 1671×941. Keep the actual master and follow the [documented centered export](CG_RUNTIME_EXPORT_STANDARD_2026-11-23.md#built-in-imagegen). Record the tool and actual dimensions at every stage, including Grok drafts refined in ImageGen.

Rationale: OpenAI 16:9 defaults to 1536×864 and Grok 1K 16:9 is 1280×720. All scale to 960×540 with exact uniform factors: OpenAI 5/8, Grok 3/4, Hunyuan 15/16; no axis distortion. 960×540 is export-only; 1664×936 legacy CGs are frozen.

## 1a. Detail and grain

- The official scene language is **fine 1× pixel detail**, with 1–2 px structural lines.
- 2× is display magnification only; do not force 2×2 or 4×4 blocks as a drawing style.
- No granular noise, stippling or per-pixel random color variation.
- Large color fields must stay clean and readable at the native provider-specific master; 960×540 is only the runtime export.
- Dithering is sparse and intentional only; no full-screen checkerboard or noise texture.
- A noisy, grainy or prematurely enlarged look is a FAIL, even if the palette is limited.

## 2. Scene grammar

Location references: `场景参考/*` and `Art/game-scene-reference-2026-11-23/*`. Apply the rendering of the sole CG style master to the selected location.

- Closed lower-district space-station spaces; no unobstructed open horizon (enclosed glass atrium with structural mullions is allowed when the source content requires it)
- Roof, upper deck, beams, cable trays or low ceiling at the top of every exterior view
- Patched gray-green metal, oxidized mauve, steel blue, worn concrete, exposed conduits
- Practical light only: fluorescent strips, CRT screens, work lamps, neon signs, doorway light
- Foreground occlusion / open midground staging area / structured background
- 1–2 px structural lines; sparse dithering only
- 64–192 colors is a typical guidance range, not a hard cap; complex interiors may exceed it
- No anti-aliasing, no smooth gradients, no photographic texture, no bloom

Scene type references:
- `场景参考1.png`: pawnshop / sales-booth interior
- `场景参考2.png`: roofed lower-district commercial alley
- `场景参考3.png`: ration store / grocery interior
- `场景参考4.png`: scrapyard / industrial lower deck
- `CG参考1.png`: underground hideout atmosphere; not a general architecture template

## 3. Character grammar

Use the [《少女当铺》 character design guide](../Art/ART_REQUIREMENTS.md#人物画法) for facial construction across the project. Match the character's own approved portrait and costume. Keep adult identities and omit specific ages, age ranges and apparent ages from art prompts. Distinguish facial design from the pixel rendering reference for each shot type.

For Eleanor, compare eye shape and spacing, cheek contour, midface length and jawline with the closest portrait angle. If the design drifts toward a longer, more angular face or heavy makeup, correct the face while preserving the approved pose, framing and proportions.

- Draw on the native master grid. Reserve nearest-neighbor enlargement for display and inspection.
- 3–5 hard cel-shading steps per material
- Warm dark-brown/near-black outline, 1–2 logical px
- Hair in broad ribbon-like locks with 1–2 wide highlight bands; no fine wispy strands
- Large clear eyes with dark upper-lash blocks, layered iris and square/round catchlights
- Readable accessories at 1× logical size
- Identity comes from the specific character portrait; style comes from the pixel rendering grammar
- Do not copy the reference character's hair color, face, outfit or background into another character

## 4. Content lock

For a new shot, settle the camera, anatomy and costume before style conversion. Lock the selected draft of that shot. For an existing shot, retain the intentional crop, off-screen action and omissions. Carry forward the author's corrections even if a later reference or an older script line conflicts with them. Record the conflict separately.

Preserve from the source CG:

- composition and camera
- number and identity of characters
- pose and hand placement
- clothing silhouette and key props
- scene layout and key objects

Allowed to change:

- edge treatment
- palette behavior
- shading steps
- anti-aliasing / dithering / texture treatment

Not allowed:

- crop or recenter the scene
- replace or add characters
- change pose, outfit identity or key props
- use a different scene layout

## 5. Production recipe

Start every new intimate shot with built-in OpenAI ImageGen. Only an explicit block on that draft triggers the [optional Grok fallback](CG_STYLE_REFINEMENT_WORKFLOW.md#亲密镜头分阶段制作). Refine selected Grok drafts in built-in ImageGen. A successful built-in draft can go straight to QA and export.

Draft new intimate scenes with the [five-image template](CG_PROMPT_TEMPLATE.md#亲密镜头起稿). Select one composition from the author's collection or an active search of official Brown Dust 2 material. Use approved project references for images 2–5. Check the appeal of the framing, character fidelity and rendering separately. Once the shots are selected, [write the chapter around their sequence](../Art/SCENE_CG_STYLE.md#文案配合-cg) when scripting is in scope.

For style conversion, use the selected content master and the following references and settings.

- the style reference for the shot type above
- a location reference (`Art/场景参考/`) and the applicable character identity references (`PortraitsHD/`)
- one source CG for the event
- one fixed prompt template
- a fixed provider, model, size, quality and reference order **per stage**. Record the handoff between drafting and refinement.

The prompt template is in `docs/CG_PROMPT_TEMPLATE.md`.

## 6. QA

QA is independent from generation and checks content first, style second.

Output states:

- `PASS`: content preserved and style belongs to the target family
- `FAIL`: content altered or style clearly outside the target family
- `UNCERTAIN`: not enough evidence; do not install

Hard checks:

- no anti-aliasing or smooth gradients
- no checkerboard dithering
- no photographic texture or real lens blur
- no granular noise or stippling
- line width and pixel block consistent with the provider-specific native master (1–2 px structural lines); 960×540 is the runtime export
- content lock intact (composition, characters, pose, outfit, props)
- enclosed-sky / no-open-horizon rule intact

Soft checks:

- location and character identity match their supporting references
- outline weight, pixel steps, highlight clusters and shading match the selected event or ending reference
- palette and shading-step consistency

Use `python tools/check_pixel_style.py --compare-current <runtime.png>` on 960×540 exports. This mode reports the minimum, median and maximum for each metric across the [current event slate](CG_CURRENT_PLAN.md). Placement determines whether a scene is an ending. The story event 《门外（重逢）》 remains in the comparison despite its filename. Review any deviation visually against the same scene and the 《一起醒来》 runtime reference. A value inside the observed range cannot establish artistic quality.

The default command retains the [archived v1 profile](archive/art/PIXEL_STYLE_PROFILE_2026-11-20.json) for historical comparisons. Its edge-density range excludes even the current 《一起醒来》 reference.

## 7. Acceptance order

1. Select the shot type, references and previously approved details.
2. Review content and anatomy, then [calibrate the whole image, face and environment](CG_STYLE_REFINEMENT_WORKFLOW.md).
3. Review the result at native size, 960×540 and 2× nearest. Check anatomy, expression, costume, intentional omissions and branch continuity after every edit.
4. Before **batch production with a new recipe**, verify repeatability across three different scenes. Reuse relevant existing tests. A single-shot task does not request three generations.
5. Record evidence and approval. Install only the authorized assets. Publication is a separate decision.


## Hair Colour QA gate (2026-11-23)

For new Grok CGs depicting Eleanor or Sophia, run the copper-orange diagnostic:

```powershell
python tools\check_hair_color.py --json <generated-image>
```

Record the result. PASS ≤6 ΔE, WARN >6 to 12 ΔE, FAIL >12 ΔE. Check that the sample actually selected the intended hair. A confirmed mismatch requires a corrected drawing with the approved hair reference. Avoid global recolouring.

This tool detects copper-orange pixels. For Lydia, compare cool light brown hair, grouped highlights and amber eyes against her approved appearance. In group scenes check each character separately.
