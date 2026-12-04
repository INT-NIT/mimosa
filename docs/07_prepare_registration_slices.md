# Prepare slices for 2D registration

Reorders each input volume with the same axis permutation, then splits it
along its new Z axis. This produces matching single-slice files for histology,
MRI and their masks; no registration is calculated here.

## Inputs

- Original stacked C0 and requested histology channels.
- MRI and MRI brain mask on the original histology grid, from
  [initial alignment](05_initial_alignment.md).
- The [histology mask](06_histology_masking.md), usually from C0.

All inputs must share C0's shape and affine and use millimeters.

## Command

Run from the repository root. These paths follow the previous pages' examples:

```bash
python 3D/registration/mimosa_prepare_slices.py \
  --bids-root /path/to/BIDS \
  --subject 02 \
  --channels C0 C1 \
  --resolution 8x \
  --mri-on-histology /path/to/BIDS/derivatives/3D/registration/sub-02/anat/sub-02_ses-01_space-native_res-8x_T2w.nii.gz \
  --histology-mask /path/to/BIDS/derivatives/3D/registration/sub-02/micr/sub-02_stain-C0_space-native_res-8x_desc-otsu_mask.nii.gz \
  --mri-mask-on-histology /path/to/BIDS/derivatives/3D/registration/sub-02/anat/sub-02_ses-01_space-native_res-8x_desc-T2wBrain_mask.nii.gz \
  --swap=x,z,y
```

## Options

| Option | What it does | Default |
|--------|--------------|---------|
| `--bids-root` | Dataset root. **Required.** | — |
| `--subject` | Histology subject. **Required.** | — |
| `--channels` | Channels to prepare; C0 is always included. | `C0` |
| `--resolution` | Stacked volume resolution label. | `8x` |
| `--mri-on-histology` | Resampled MRI. **Required.** | — |
| `--histology-mask` | Mask of the original histology. **Required.** | — |
| `--mri-mask-on-histology` | Resampled MRI brain mask. **Required.** | — |
| `--swap` | Axis order/signs, each of x/y/z used once. **Required.** | — |

## Understanding the options

`--swap=x,z,y` makes original Y the new Z axis, so each output slice contains
the original X/Z plane. Use it when the histology is stacked along Y; it is
not a universal orientation setting. Use the **same value** in the next step.
The session folder is inferred from the resampled MRI filename.

## Output

```text
derivatives/3D/registration/sub-02/work/ses-01/res-8x/split/
  histology-C0/   histology-C1/   histology-mask/   mri/   mri-mask/
```

Each folder contains `slice_0000.nii.gz`, `slice_0001.nii.gz`, etc. These
indices refer to volume positions, not original CZI chunk identifiers.
Reordered 3D volumes are temporary and deleted; the slice files are retained.
Existing output slice folders cause an error rather than being overwritten.

## Quality control

Inspect matching slice numbers across histology, MRI and masks. Confirm the
section plane and anatomical correspondence before estimating transformations.

Details: [registration geometry](geometry.md#registration-spaces-and-grids).
Next: [rigid 2D registration](08_rigid_2d_registration.md).
