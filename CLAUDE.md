# Project instructions

## Required project principles (all agents)

Before changing story, content, prompts, design, artwork direction, or release copy, read and follow `docs/PROJECT_PRINCIPLES.md`. It records the author's project-level positioning and constraints for the full project. Do not invent additional project principles, and do not treat an uncovered topic as permission to override those constraints. If a request conflicts with them, stop and ask the author. This is a self-funded personal hobby; the author's enjoyment is the success metric, not commercial metrics. Do not expand scope, recurring API cost, or asset spend without asking. Do not ask the author to specify chapter or act events by default; event-level planning belongs to the agent within these principles. Present finished scenes or a small set of concrete forks, not blank planning questions.

## Collaboration protocol (user requirement)

Before any multi-step edit or review task, read `docs/COLLABORATION_PROTOCOL.md` and follow it.

- When the user says delete / remove / "not relevant", delete it first; do not rename it, downgrade it, or add a "this is out of scope" note.
- After deleting, search the whole target scope for the same content and synonyms; report the search result as evidence.
- Do not leave defensive footnotes such as "although this is not the main cause, ..." — if it does not serve the current goal, it should not be in the deliverable.
- If you believe the deletion is wrong, ask before editing; do not half-comply and then explain.
- When corrected, fix first and explain only if needed; do not replace correction with self-justification.
- Definition of done: no matches in the agreed scope, related indexes/summaries updated, and build/check run if the change affects them.

## Content-rating labels and scene scale (user requirement)

- Never add voluntary content-rating information or labels on your own — including Mature, all-ages, R18, adult, age-gating, age ratings, 成熟向, 全年龄, 年龄分级 or 年龄提示 — in README, manifest, Workshop/Nexus copy, site, docs, release notes, change logs, UI or configuration. If a platform requires a rating field, follow the platform rules and the author's decision.
- Remove such labels when touching existing files.
- Do not impose a content-scale limit on your own. Necessary sexual attraction, tension, innuendo, love talk and body description are core to the romance; do not soften, desexualize or flatten scenes merely because of an assumed rating.
- The author controls the final scale standard for every scene. Follow the scene, ActCard and author direction; when the intended level is unclear, ask the author rather than self-censoring or escalating on your own. Do not write additional scale ceilings or minimums into project docs or prompts.

## Request size limit (user requirement)

- Every individual POST request, for every task (including image viewing, generation and text processing), must stay below 20,000,000 bytes of serialized parameters/body. Include base64 expansion and multipart/JSON overhead when estimating; target at most 16,000,000 bytes to leave margin.
- Compress every image reference locally before upload. Preserve original masters and upload separate compressed copies; crop irrelevant transparent margins and downscale only while retaining useful reference details. Record upload sizes and hashes.
- Preflight the complete batch before sending. Split large image/text batches into separate requests; do not send an oversized request and rely on the server to reject it.

## Artwork requirements

For portraits, expressions and all CGs, follow the [《少女当铺》 character design guide](Art/ART_REQUIREMENTS.md#人物画法). Preserve adult identities. Use the approved face and visible features in image prompts, omitting numeric ages, age ranges and apparent ages.

For CG work, start with [the scene art standard](Art/SCENE_CG_STYLE.md) and [the shot record](docs/CG_PROMPT_TEMPLATE.md#逐镜记录). Read the [intimate scene requirements](Art/SCENE_CG_STYLE.md#亲密场景) for the author's framing references and prior costume and composition decisions. Check the selected draft against the [refinement workflow](docs/CG_STYLE_REFINEMENT_WORKFLOW.md) before delivery.

For artwork generation, edits, expression variants or export, read `Art/ART_REQUIREMENTS.md` and the relevant templates in `Art/PROMPT_TEMPLATES.md`. Use the verified author B/detail pipeline for new portrait work; old BOX and fixed-palette notes are historical. Preserve any user-deferred artwork scope and distinguish candidates from runtime replacements.

For any CG generation, placement or review, read `docs/CG_LOCATION_AND_PLACEMENT_PLAN.md`. Its location, staging and placement constraints are mandatory. Do not invent back rooms, beds, sofas or bathrooms in the kiosk; do not place private clothing, lying poses or kisses in ordinary daily shop visits. The currently shipped CG slate is `docs/CG_CURRENT_PLAN.md` (4 routes × 9 slots = 36 CGs, all exported at 960×540 under `docs/CG_STYLE_CONTRACT.md` v5 and `docs/CG_RUNTIME_EXPORT_STANDARD_2026-11-23.md`, synced with `CG规划.xlsx`); `docs/CG_CANDIDATES_BY_ROUTE.md` is a candidate/expansion pool, not the current schedule. Do not mix styles within one image.

## Route map maintenance (author-requested only)

Do not update or check the route map during ordinary story changes or releases. Maintain it only when the author explicitly asks; the map may lag behind the current version between those requests.

When maintenance is requested, update both files together:

- `docs/route_map.html` — the visual route/ending preview.
- `docs/ROUTE_MAP_MAINTENANCE.md` — the numbering and maintenance rules.

The public player-facing guide is the Steam Guide **3842734960**. GitHub Pages is retired; do not recreate `site/index.html`, `.github/workflows/pages.yml` or `tools/sync_site.ps1`. Any existing Pages deployment is disabled in repository settings. `site/assets/` remains only as local artwork for opening `docs/route_map.html`.

The current endings are **E1 romance, E2 friends, E3 attendant, E4 harem, E9 revolution**. The author states that opening the nutrifruit research is flavor/business content: it does not create a different relationship ending or a perfect/non-perfect rank. E5/E6/E7/E8 are historical duplicates merged into E1/E2/E3/E4 respectively; keep those old numbers reserved as aliases, not separate endings. E10–E14 remain archived for legacy saves. Append actual new endings as E15, E16, …; never renumber or reuse a reserved number. Death/arrest/leaving the station are ending suffixes, not new numbers. Preserve existing business flags and conditional background lines; do not collapse save Route values merely to merge ending labels.

When maintaining the map, run `python tools/check_route_map.py`; it verifies the five current endings and historical aliases, act and scene coverage, guide links, and that duplicate research endings and retired nodes have not come back. Version mismatch with the manifest is informational only.

## Route terminology (user requirement)

- The only official routes are **恋爱线、后宫线、革命军线、侍从线**, plus the common-line sections.
- **Never use 甲线/乙线/丙线/丁线, A/B/C/D route labels, or the old 甲乙丙丁 world-route classification** in new docs, UI, prompts, comments, tests, or route-map copy. Refer to the five current endings above. Describe research handling as business/background flavor, not an ending classification; immediate publication that kills the mother still changes to the revolution route.
- Historical release notes and `docs/archive/` may retain old wording. Active docs, Content, Localization, route map and site copy must be migrated when touched.

## Text and content source of truth

## Shop space (user requirement, 2026-11-15)

- The player operates a sales kiosk. Regular trades and dialogue events occur through its sales window; the player stays inside and all visitors stay outside.
- The rolling shutter covers the sales window. It is not a hinged customer entrance. Do not give it door handles, hinges, door boards, a latch, or a cord tied to keep a door shut.
- A side door exists but cannot stage dialogue or a complete visit. Do not route a visitor through it to justify an indoor interaction.
- Visitors point to stock; the player brings it to the ledge. Sorting, appraising, ledger work and hand-to-hand exchanges can happen across the window. Keep chairs and stools for visitors outside.
- Close contact must fit across the window. Do not put visitors behind the player, inside the kiosk, or beside the player's knees. Off-screen daily life, home scenes and explicit off-site events have their own locations.

## Content generation

- For new Simplified Chinese scenes and choices, use the [dialogue writing guide](docs/新章对白写作指引.md) when outlining the visit, drafting it, and reading each new branch into its shared continuation. Apply the examples to the new material and its immediate context. Keep facts used for verification in the scene notes. If using NovelWorkFlow, carry the scene decisions through the selected world book under the pipeline rules below.
- **Author update, 2026-11-17:** The author has lifted the default ban on Agent-authored prose revisions. Agents may directly edit dialogue and narration to reduce AI-like writing, while preserving canon, character appeal and runtime behavior. This supersedes older documents that require every substantive wording change to originate from NovelWorkFlow or Super QA. The current comparison task produces reviewable revisions alongside the published text and historical pipeline candidates; it does not authorize publication or deployment. Writer template and system prompt rules below remain in force.
- Shipped localization is generated from `Content/*.json` and `Content/CG章节/E*.md` (+ `Content/cg_chapters_en.json`) via `tools/build_content.py`; the Content files are the real source.
- **Do not run `tools/legacy/parse_v06.py`** — it overwrites `Content/story_v06.json` from the stale text script. Kept only as an archived legacy parser.
- Run `python tools/build_content.py` and `python tools/check_project.py` after content changes.
- The dual route source is `Content/dual_romance_v04.json`; the scene logic is in `src/DualStory.cs` / `src/DualV2Story.cs`.
- The solo romance (恋爱线) source is `Content/love_romance_v01.json`, `Content/love_romance_v02.json` and `Content/love_romance_v03.json`; scene logic is in `src/LoveStory.cs` / `src/LoveDirector.cs`, with generated text in `src/LoveContent.g.cs`.
- Standalone CG chapters (24 scenes) live in `Content/CG章节/E*.md` + `Content/cg_chapters_en.json` (compiled by `tools/build_cg_chapters.py` into `src/ChapterScripts.g.cs`, driven by `src/ChapterVisits.cs`); post-ending dailies live in `Content/post_ending_daily_v1.json`.
- High-resolution portrait sources live in `PortraitsHD/` (`index.csv` + 1470×1070 PNGs) and are packed into lossless expression patches during build/packaging via `tools/pack_hd_portraits.py`.

## Writer pipeline usage rules (user requirement)

These rules apply to every call of the novel/writer pipeline under `tools/NovelWorkFlow_Eleanor/`:

1. **Only the three source files may be loaded**: `writer_prompt_template.md`, `writer_system_prompt.md`, and a selected `world_book*.json`. Do not use ad-hoc custom system/user prompt files, inline prompt replacements, or extra prompt documents for pipeline calls.
2. **The Agent may modify `world_book.json` only by default.** It may back up or copy the world book (for example `world_book_D.json`) for revisions or branch work, and choose which copy the pipeline uses. Story outlines, ActCards, units, and branch material must be injected through the selected world book, not through separate prompt files.
3. **Modifying `writer_prompt_template.md` requires the user's explicit approval button.** Do not edit it, or revert/edit an approved change, without that approval.
4. **Never modify `writer_system_prompt.md`.** It is read-only.
5. **All active `world_book*.json` must use `project_name` = `上层区的富家千金爱上在下层区开当铺的我`.** Backups (`*.bak*`) may keep historical values; run `python tools/NovelWorkFlow_Eleanor/check_worldbooks.py` after adding or copying a world book.
6. **Route world books use the global static character cards as the base.** `characters.*.writing_notes` stays the static card text; route-specific stage, facts, voice and boundaries belong in `act_cards`, `initial_state` and `dynamic_state`, not in a rewritten character card.

Operational notes:
- The engine selects the world book with `ELEANOR_WORLD_BOOK` (default `world_book.json`), for example `ELEANOR_WORLD_BOOK=world_book_D.json python Novel_Engine_V7.py`.
- Existing custom-prompt experiment scripts in `tools/NovelWorkFlow_Eleanor/` are not valid pipeline entry points under these rules. Do not use them for production generation.

## Mod manifest and TMP font constraints (user requirement)

- **Never mix Korean Hangul (`U+AC00–D7AF`, `U+1100–11FF`, `U+3130–318F`), Japanese Kana (`U+3040–30FF`, `U+31F0–31FF`), or non-GB2312 traditional/rare characters (e.g. `語`) into Chinese text in `manifest.xml` (`<Name>` / `<Description>`).** The game's `ModUIManager` renders mod names and descriptions through `ScriptFontSwap.FontForText`, which scans the entire string and binds a single TMP font with fixed priority `koreanFont > japaneseFont > simplifiedChineseFont`. Even a single Hangul or Kana character forces the entire description onto `koreanFont`/`japaneseFont` and turns Simplified Chinese characters into missing-glyph boxes (`□`), including before the mod is enabled. Write language lists as `简体中文 / English / 日语 / 韩语 (ZH / EN / JA / KO)` instead of `日本語 / 한국어`.
- **Keep Chinese UI/CG/dialogue text (`Localization/zh.csv`, `Content/CG章节/E*.md`) free of stray Hangul or Kana**, and resolve fonts for custom TMP panels (such as `src/EndingPageUI.cs`) from the active locale via `FontLoader.Instance.GetFontByRole(FontLoader.FontRole.Noto_Sans, LocalizationSettings.SelectedLocale)` rather than probing glyphs across fonts.
- `python tools/check_project.py` enforces the `manifest.xml` script/GB2312 check automatically.

## Release versioning (user requirement)

- Every Steam Workshop or Nexus content update must increase `<ModVersion>` in `manifest.xml`. Publishing new files under the same version is forbidden: the game/loader uses the mod version to detect updates, so an unbumped item does not reach subscribers.
- In the same change, sync `README.md` (MOD version). The route map is not part of the release checklist; update it only when the author explicitly asks.
- `-KeepDescription` / content-only only means the Workshop title and description stay untouched; it never waives the version bump.
- Do not rely on file hashes or Steam's item update time as the player-facing update signal.

## Publishing

- Do not push to GitHub, Steam Workshop, or Nexus unless the user explicitly asks.
- Agents may create, edit, and publish Workshop change notes/update notes (`WORKSHOP_CHANGELOG_*`, or Steam's update-notes field) as part of a release. Write accurate player-facing notes and pass `-NotesFile` to `tools/publish_workshop.ps1`; content-only releases may still omit notes. Workshop title/description remain owner-controlled: use `-KeepDescription` unless the author explicitly asks to change them.
- Build with `bash build.sh` only when a deploy to the local game is intended; use `dotnet build` for compile-only checks.
- Keep release evidence in `dist/` and release notes in `docs/archive/releases/RELEASE_*.md`.
- Keep all DLL/executable rollback copies outside the entire installed mod directory (for example in workspace `dist/`). Renaming a DLL to `.bak` inside the mod still triggers the game's `payload-file` rejection. After any local deployment, run `tools/scan_package.ps1` against the actual installed mod directory, not only a staging package, before reporting success.

## Claude API routing priority (user requirement, 2027-01-02)

- Whenever invoking Claude via API (Architect, Layer-2 text/multimodal QA, review scripts, etc.), **always use the third-party relay first** by reading `Url` (normalized to `.../v1`, i.e. `https://api.ccodezh.com/v1`) and `Key` from `C:\Users\Administrator\Desktop\ccodezh-claude.txt` (with relay slugs such as `claude-sonnet-5-6` / `claude-opus-5-6`). Never hardcode or print plaintext keys in code, docs, logs, or responses.
- **Fall back to OpenRouter only after the primary relay rejects or fails** (HTTP 400/403/429/500/503, safety/content refusal including HTTP 200 refusal text, empty response, or `QA_INVALID` from dropped system prompts), using `C:\Users\Administrator\.openrouter\config.json` / `OPENROUTER_API_KEY` (`https://openrouter.ai/api/v1`, mapped to `anthropic/claude-*`).
- Keep `MACRO_QA_*` and `ARCHITECT_*` pointing to the third-party primary with `*_FALLBACK_*` pointing to OpenRouter; do not bypass the third-party relay by hard-overriding `*_BASE_URL` directly to OpenRouter.
