# Unreal Engine Export

## Principal target

- Engine: Unreal Engine 4.27.
- Plugin profile: Kawaii Physics 1.11.1.
- Alternative: Kawaii Physics 1.22.0 only when explicitly selected.

## Package

The exporter writes:

- Versioned JSON configuration.
- Human-readable integration report.
- Source commit and audited header/implementation metadata.
- A Python editor script for profiles with verified editor scripting support.
- Lists of exported, unsupported and not-exported fields.

## Scripting boundaries

The 1.11.1 package is manual/instruction-oriented. The 1.22.0 package may
generate an editor script for the KawaiiPhysicsEditorLibrary. Neither package
generates a `.uasset`, Animation Blueprint asset or MHUR mod by itself.

## Validation status

Property-name, JSON, Python syntax and overlay tests are automated. Execution
inside Unreal Engine 4.27 is a separate release gate and is not claimed until
the package is run in a real Unreal editor environment.
