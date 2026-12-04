# Histology masking (global Otsu threshold)

To register the outline of each histological section to the MRI brain mask,
we first need to separate foreground tissue from background. This step uses
**Otsu's algorithm** to choose an intensity threshold automatically from the
volume's intensity distribution, by separating it into two classes with low
intensity variation within each class.

Voxels above this threshold become `1` (foreground), while the others become
`0` (background). The same threshold is used throughout the volume. Only voxel
values change: the mask keeps the original dimensions, voxel grid and coordinate
system, so it remains aligned with the histology. This step does not fill holes
or remove small components.

## Inputs

Use the original stacked C0 volume under
`derivatives/3D/stacking/sub-02/micr/res-8x/`. Its mask will be compared with the
MRI brain mask to calculate transformations that can also be applied to C1.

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

The threshold is printed in the terminal, while the binary mask is saved as
the NIfTI file above. No JSON sidecar is generated. Running the command again
with the same output name replaces the previous mask.

Next: [prepare registration slices](07_prepare_registration_slices.md).
