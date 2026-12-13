# Visual direction and editor redesign

## Reference-study method
The visual reference is the character design language of Femme Soule from *Drunken Goddess Reflux*. This is an inspiration study, not a request to reproduce the character, costume, logo, illustrations, or game UI.

Translate broad design principles into an original desktop-tool identity:
- dark romantic fantasy with contemporary gothic fashion cues;
- elegant, dramatic silhouettes and flowing forms;
- layered ornamental detail, fine filigree, lace-like linework and restrained metallic accents;
- high-contrast palette: plum-black, oxblood, warm ivory, antique gold, with occasional muted rose accents;
- a balance of alluring decorative framing and clean technical readability.

Do not use character likenesses, costume replicas, game logos, screenshots, or copied UI assets. The application should have its own name and symbol. The current visible product name remains provisional pending user approval.

## Interface design contract
The application is a persistent 3D editor, not a collection of disconnected wizard pages. Use Unreal Editor as a workflow/layout reference, not as a visual template.

- Top: original KPL logo, compact project actions and menus for project,
  animation, physics, tools, windows and help.
- Left dock: searchable Scene Outliner, hierarchy filters (All / Meshes / Bones), physics-chain groups.
- Center: persistent 3D viewport showing the complete character mesh, camera presets, material display, wireframe, skeleton overlay, selection and transform gizmos.
- Right dock: Details. With no chain selected, show General Physics Defaults including Damping. With a chain selected, show chain overrides and bone membership.
- Bottom: animation timeline and transport only.
- Advanced workspace tabs live in a separate dock tabbed with Details; switching
  tools does not replace the viewport.

## Visual application
- Apply the dark romantic / neo-gothic palette to the full application chrome, tabs, menus, docks, controls and status areas.
- Use ornamental geometry only in branding, section separators and panel edges. Never put decorative textures behind dense controls or viewport content.
- Use warm ivory for readable text, antique gold for focus/selection, and wine/oxblood for active states.
- Keep the viewport neutral enough to inspect character materials accurately. Provide clear selected-bone and selected-chain contrast.
- Use restrained typography: expressive display treatment for brand/section labels, clean sans-serif for technical values and numeric controls.
- The logo should communicate secondary motion: a flowing ribbon/strand combined with an articulated chain or linked motion nodes. Avoid a standalone lettermark or generic heraldic shield.

## Required interaction behavior
- Searchable, filterable skeleton tree; multi-select bones; create/rename/delete chains; include/exclude descendants.
- Persistent global Damping and other supported Kawaii Physics defaults in Details.
- Selection-specific values override defaults and clearly indicate inherited vs overridden values.
- Drag-and-drop FBX import, explicit mesh/material/armature status, fit-to-model.
- Viewport remains visible while switching workspace tools.

## Validation gates
1. App opens with the updated icon/theme on Windows.
2. Import a rigged FBX and see all mesh instances in the viewport.
3. Select a bone in the tree and viewport; multi-select and create a chain.
4. Edit general Damping without leaving the viewport workspace.
5. Select a chain and override Damping; reset to inherited default.
6. Timeline and simulation workspace preserve the same viewport and selection.

## Physics accuracy
The preview solver must be validated against the exact supplied Kawaii Physics plugin source and Unreal version. Matching property names alone is not proof of solver parity. Tests must compare deterministic reference trajectories and frame stepping against plugin behavior before the UI labels the solver compatible.


## Implementation status — persistent editor shell
The original project commands remain available from the `Inicio` menu, with the
most common actions on the compact toolbar. `Ayuda > Acerca de` states the
application scope and Unreal limitations. A Window menu exposes dock visibility
and layout reset.


The HUB runs as a startup layout layer over the existing v0.4 widgets:

- Central area: one persistent 3D viewport.
- Left dock: existing scene tree, searchable by node name and filterable to meshes or bones.
- Right dock: Details and the separate Herramientas dock are tabbed together;
  global physics defaults appear before per-chain controls.
- Bottom dock: timeline only; the obsolete duplicate Personaje 3D tab is removed.
- Dock widgets can be moved, floated and closed.

The Timeline imports embedded or external FBX clips compatible by node name, plays/pauses, loops, changes speed, steps and scrubs to an exact frame. Assimp translation/rotation/scale keys are evaluated with CPU LBS and update the viewport mesh. This is not retargeting, and physics playback and solver parity remain separate implementation gates.

The mesh viewport uses PyQtGraph's registered `shaded` program. The old
`default` shader name was not registered and could prevent geometry from
rendering while bones and mesh statistics were still visible. Material-free
meshes retain a solid-color fallback. Automated UI tests cover this rendering
configuration and the layout shell; a real Windows render of the production
character remains necessary before release.

## Implemented visual redesign

The chrome now uses the original Kawaii Physics Lab palette documented in
`BRAND_GUIDELINES.md`: near-black aubergine, plum panels, electric pink and
violet selection states. Decorative glow is limited to brand assets and active
hierarchy cues. Technical controls use flat surfaces and high-contrast text.

The toolbar, dock titles, timeline, scroll areas and inputs use the common
`theme.qss`. The original horizontal KPL SVG logo is displayed in the HUB
toolbar. The application icon and wordmark use original artwork with a flowing
strand and articulated nodes. The build script produces a multi-resolution
`.ico` and packaged runtime PNG.

## Implemented persistence and collision authoring

Qt saves/restores main-window geometry and dock state. `.kplab` projects also
carry layout, collider, preset, global-physics and simulation-state fields.
Legacy projects migrate to the current schema and retain unknown project fields
only when they are part of the migrated data model.

The bottom workspace includes a scrollable collision authoring page for
spherical, capsule and planar records. Records persist in the project and are
serialized into 1.11.1/compatible export profiles where the plugin properties
are present.
