# Recovery of the dedicated 1017 research stack

## Scope and pre-retirement evidence, 19 December 2026

No weights have been retired at this stage. Keep the entire original IQ2
installation, its `IQ4_NL` Engram and its sixth-shard symlink. Preserve
all shared runtimes, libraries, toolchains, templates and research records.
Retirement is limited to the nine regular files in `models/deepseek-q8-dfcee0e`
identified by `static/inventory.json` (416,214,021,421 bytes). Shard 8
there is the separately stamped copy of the original lookup. Its SHA-256
is `f92b976bc90eec722114b946d844125c6f7daae01b1d184997528bc0fec43555`.
The original lookup remains at
`models/deepseek/DeepSeek-V4.1-Flash-Engram-IQ4_NL.gguf` with SHA-256
`3dac4c54893ad7aa89103c0028500eadc78e74112cef3a2930a97e67dc9fb4f3`.

The research workstation's `reviewer-v8/1017-recovery-dfcee0e` and the
local `qualification-receipts/q8-1017-recovery-dfcee0e` hold the metadata.
`static-sha256.json` hashes to
`e597b098cbed5890c55df3433ae2d1a39861cf1286cbb2540ed6d90f91214857`.
All 26 files verified after transfer. The original model manifests, both
templates, assembly, source scripts, Tandem build parameters, source archive,
loaded library hashes and post-maintenance weight validation are included.
The publisher still listed the exact pinned backbone. The 25 earlier
local Q8 studies have a 2,500-file index, `earlier-local-receipts-sha256.json`,
SHA-256 `09925208a01a866f33fd5a0b4d495994ef6a195bc448a9141a67cdfbff415a22`.
Five local offline replay files were mirrored to `local-replays/`.

## Restore procedure

1. Verify the recovery index itself and all paths relative to `static/`.
   Use the clean research revision `0b171f4c6ecccabc7b2e7ea305d7e22e938649eb`
   with the pinned writer Python environment (`jsonschema==4.25.1`).
   Keep the workstation qualification and GPU leases while changing
   installations. Use a new empty directory on the model filesystem
   with at least 505,618,730,605 free bytes before the download.
2. `python -B -m scripts.fetch_deepseek_q8_backbone --out "$STAGE"`
   fetches the eight original `UD-Q8_K_XL` backbone files, revision
   `dfcee0ec8d6b874c6663eca0fc55d90ab32534c8`. Verify the manifest
   against `static/q8/backbone-verified.json`. Leave out the publisher's
   MXFP8 lookup. Check the IQ2 source pin and original template against
   `static/iq2/pinned-files.json` and `static/q8/original-iq2-template.jinja`.
3. `python -B -m scripts.assemble_deepseek_q8 --iq2 "$ROOT/models/deepseek" --out "$STAGE"`
   checks the original lookup hash while copying it and changes only
   the GGUF split number and count. The result must match the archived
   `assembly.json` and template. Compare the exact file set, lengths
   and full SHA-256 values to `static/inventory.json` before publishing
   the nine weights. Refuse existing targets or any link. Preserve the
   archived metadata at the original model location.
4. Use Tandem `8d077f9fac33cc5f5646c56115d956fb260e4090`, based on
   llama.cpp `f5222f25c`, CUDA architecture 89, Release. Compare the
   server, loaded dependencies, options, and actual render/token IDs
   to `static/postboot/runtime.json` and `q8-postboot-622f6b0/panel/`.
   Restore the original IQ2-derived template, 40 GPU layers, 4096 MiB
   MoE cache and automatic sharing. A rebuilt binary with different
   hashes requires a new control. The historical research profile is
   local only; this procedure grants no production approval.

## Release conditions

Before removing any weights, verify two clean complete 1214 passes,
repeatable fresh starts, the independent comparison and selected
configuration, all receipt copies (including the post-reboot study)
and the current upstream recovery path. Check both leases, active
file mappings, device/inode, link counts and SHA-256 again. A mismatch
or missing prerequisite blocks retirement. Preserve the inventory,
reclamation figures and verification of the surviving IQ2 and 1214
installations alongside the original records.
