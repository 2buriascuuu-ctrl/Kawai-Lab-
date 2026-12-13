# Release readiness — v0.4 workstream

This document separates implemented code paths from release claims. A green CI build is necessary but is not proof of full Kawaii Physics parity or of a polished animation editor.

## Verified by the current Windows CI pipeline
- [x] Previous functional-integration candidate passed 64 tests on Windows before the current HUB/render fixes.
- [x] Current reconstructed source passes 60 tests locally; 6 tests are skipped on this Linux runner.
- [ ] Current HUB/render commit has not completed Windows CI; its workflow requires action/approval and returned no jobs.
- [x] Run the redesigned overlay regression suite (59 tests on the latest Windows workflow).
- [x] Validate and extract the v0.3 source archive.
- [x] Apply the v0.4 overlay and Unreal export integration.
- [x] Compile the native Assimp bridge on Windows x64.
- [x] Create a real skinned/animated FBX fixture from a public GLB test asset.
- [x] Run the automated Python test suite against the FBX fixture.
- [x] Build the PyInstaller application directory.
- [x] Construct and smoke-test the packaged GUI.
- [x] Generate and smoke-test the Inno Setup installer.
- [ ] Test launch and import on a clean Windows 10/11 machine.

## Persistent editor HUB and animation player — feature-integrated, Windows GPU review pending
- [x] Add a dedicated central editor area for the existing 3D viewport.
- [x] Rehost the existing scene tree in a left dock with name search and mesh/bone filters.
- [x] Rehost existing material information and bone transform controls in a right Details dock.
- [x] Keep the timeline in a bottom-only dock and move advanced workspaces into a separate side dock.
- [x] Remove the duplicate legacy Personaje 3D workspace page after rehosting its controls.
- [x] Show the original KPL logo in the main toolbar and provide project, animation, physics, workspace and About menus.
- [x] Use a registered PyQtGraph `shaded` program for mesh surfaces; retain a solid material-free fallback.
- [x] Add FBX clip selection, independent compatible clip import, transport, speed, loop, frame stepping and scrubbing.
- [x] Evaluate imported position/rotation/scale keys at a fixed frame and drive CPU linear-blend skinning in the viewport.
- [x] Add tests for deterministic clip evaluation, timeline transport, transformed mesh instances and a real skinned FBX fixture.
- [ ] Confirm the updated UI and mesh render on Windows with a GPU-backed viewport and production FBX.
- [ ] Confirm packaged application opens and shows the new dock layout on a clean Windows machine.

The persistent HUB retains the central viewport while tools remain available in a side dock tabbed with Details. Timeline controls are active only after a compatible clip is loaded. Physics preview remains generic and solver parity remains an external validation gate.

## Functional gaps that must not be described as complete
- [Implemented] Original branding and persistent HUB.
- [Implemented] CPU skinning and animation timeline.
- [Implemented] Details chain/preset CRUD and inherited override representation.
- [Implemented but not plugin-equivalent] Real hierarchy chain preview over animated reference poses.
- [Partially implemented] Collider authoring, visualization and serialization; direct viewport transform gizmos remain pending.
- [Implemented] 1.11.1/1.22 property serialization including spherical/capsule/planar and world/self-collision values; Unreal execution remains unverified.
- [Partially implemented] External texture preview and best-effort embedded payload extraction; GPU PBR remains pending.
- FBX import reads mesh geometry, node hierarchy, bone metadata, skin weights and animation keys. The editor evaluates FBX position, quaternion rotation and scale channels and applies CPU LBS to matching skinned mesh instances.
- The character-chain preview is integrated with animation evaluation and CPU skinning through a fixed-timestep cache, but it is explicitly a generic preview rather than verified plugin parity.
- Independent animation import requires exact node-name compatibility. Retargeting, multiple animation layers, root-motion extraction and per-clip project caching are not implemented.
- External diffuse textures may be sampled into per-vertex colors. This is a preview approximation, not full-resolution GPU texture mapping. Embedded FBX texture payloads marked as *N are extracted only when exposed by the current Assimp binding.
- The local chain solver is explicitly a generic preview and is not a replica of the Kawaii Physics solver.
- The Unreal export maps the verified 1.11.1/1.22 `Gravity` vector, wind enable/scale, shared physics settings, curves and supported node values. Authoring defaults follow the 1.11.1 header; fields absent from a selected profile are reported as not exported.
- Spherical/capsule/planar limit arrays and world-collision settings are serialized from project-level collider data. Per-chain collider association and plugin-side behavior remain unverified. Wind in the local preview is a simplified constant force, not the plugin's world-wind sampling or gust behavior.
- The Unreal export profiles include Kawaii Physics 1.11.1 for UE4.27 and a newer 1.22 mapping. Their source commit and audited files are included in output packages. Property-name/value generation tests are not proof that a script or generated asset is applied successfully inside Unreal.
- The original visual identity is implemented in local SVG/QSS assets, but Windows screenshot review at 1366x768, 1920x1080 and 2560x1440 remains a manual release gate.
- The collision workspace persists spherical/capsule/planar records and exports supported 1.11.1 arrays, but full collider transform editing and viewport gizmos are not yet complete.
- The fixed-timestep preview state is deterministic, but it is not yet derived from every real imported bone chain or coupled to CPU skinned mesh updates.

## Required release gates
1. Windows CI completes from source through installer; all steps pass.
2. Installed application launches on a clean Windows machine.
3. Representative user FBX (including the supplied large Tsuyu file) imports with mesh, hierarchy, materials, UVs, weights and embedded/external texture handling reported accurately.
4. The viewport displays the complete character mesh with correct transforms and useful material fidelity.
5. Imported animation FBXs can be assigned to the rig, played, paused, scrubbed and stepped frame-by-frame on Windows with representative production models.
6. Skinning deforms the mesh correctly during animation; physics-driven deformation remains a separate gate.
7. Users can select multiple bones, create/edit chains, configure exclusions and see global defaults versus per-chain overrides.
8. The simulation is deterministic for a fixed time step and supports reset/cache/re-simulation.
9. The UE4.27 / Kawaii Physics 1.11.1 export is tested against the actual plugin in Unreal, not only JSON/property-name tests.
10. Installer upgrade/uninstall preserves user projects and settings.

## Reference version
Official Kawaii Physics documentation lists UE4.27 with Kawaii Physics v1.11.1. Do not silently substitute newer plugin properties or label the local preview solver as equivalent.

## Branding
The current visual direction is original dark romantic fantasy / contemporary gothic, inspired by broad character-design principles from the user's reference. Do not copy character artwork, costume details, logos or game UI. Product name remains provisional until the user approves one.
