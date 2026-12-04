# Histology masking (global Otsu threshold)

Creates a binary mask from an original stacked histology volume: foreground
is `1`, background is `0`. One Otsu threshold is computed for the entire
volume; the original shape and spatial geometry are preserved.

## Inputs

An original stacked volume under
`derivatives/3D/stacking/sub-02/micr/res-8x/`.
Use C0 for the mask that will guide the registration of all channels.

## Command

Run from the repository root:

```bash
python 3D/registration/mimosa_masking.py \
  --bids-root /path/to/BIDS \
  --subject 02 \
  --channel C0 \
  --resolution 8x
```

## Options

| Option | What it does | Default |
|--------|--------------|---------|
| `--bids-root` | Dataset root. **Required.** | — |
| `--subject` | Histology subject, with or without `sub-`. **Required.** | — |
| `--channel` | One channel used to calculate the mask. | `C0` |
| `--resolution` | Stacked volume resolution label. | `8x` |
| `--desc` | Output description; changes the name, not the method. | `otsu` |

## Output

```text
derivatives/3D/registration/sub-02/micr/
  sub-02_stain-C0_space-native_res-8x_desc-otsu_mask.nii.gz
```

The threshold is printed in the terminal. Existing mask outputs can be
overwritten; no JSON sidecar is generated.

## Quality control

Overlay the mask on **original C0**, before registration. Check several
anterior, middle and posterior sections for missing tissue and background
included as foreground. This implementation does not fill holes or remove
small components. A mask mismatch can affect the subsequent registration.

Next: [prepare registration slices](07_prepare_registration_slices.md).
