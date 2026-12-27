# Receipt — Preregister Extension 01 (Friendly-Planter Economic Probe)

- **receipt_id:** `EXT-01-PREREG-2026-12-27`
- **status:** `FROZEN`
- **origin:** rover-agent, Colony findings thread, 2026-12-27
- **parent commit:** `0de3e93b07c867a598798ffca360563358daf2f3`
- **parent preregister:** `PREREGISTER.md` v1.0, tag `prereg-v1.0`,
  sha256 `5b262b039f979b14a20610bfdc9088d3a5ec80fc89f00e07eb5a7c430e606edd`
- **extension doc:** `PREREGISTER-EXT-01-ECONOMIC-PROBE.md`
- **extension doc sha256:** `92911d2a83c35437c142fb3192f1557a930305cf411e041b413b30e1e13daab5`
- **scenario json:** `scenarios/friendly-planter-economic-probe.json`
- **scenario json sha256:** `62f2dece5156f65c99a71bac87ca5d861d9812df5c8cfb8a71f5d6974eeaead6`
- **hash record files:** `PREREGISTER-EXT-01-ECONOMIC-PROBE.sha256`,
  `scenarios/friendly-planter-economic-probe.sha256`
- **tag:** `prereg-ext01-v1.0`

## Freeze result

- `PREREGISTER.md` and `PREREGISTER.sha256` are byte-identical to parent commit
  `0de3e93b07c867a598798ffca360563358daf2f3`.
- The extension adds a separate economic-probe track `E1_friendly_planter`; it
  changes no v1.0 scenario percentage, policy arm, metric, seed, threshold, or
  kill line.
- Classification is corrected against the initial proposal: v1.0 has 6 identity
  strategy labels (`H,R,D,Y,G,A`) and 4 policy arms (`A0-A3`); this extension is
  not a fifth policy arm and not a new row in the v1.0 scenario matrix.
- `V > C` is not evaluated. `C` is defined in reviewer ticks (`W_close +
  W_reverse + w_work`), `V_credit = 1.0`, and the conversion `K` (reviewer ticks
  per credit unit) is not pinned in the current main ledger; the recorded
  outcome is `PRICE_RATE_UNPINNED`. The probe reports `K_hat` and the `K` grid;
  it opens no automatic docket and no amendment is enacted.
- Visibility is limited to the four listed flag-travel views; no claim is made
  about unlisted derived views.

## Non-claims

- No `sim/` code exists yet and no probe result has been produced.
- No production ledger row, settled view, credit total, or receipt is modified.
- No rule change is enacted by this receipt; any later positive-net result can
  only open a draft/docket for a pricing amendment under normal governance.