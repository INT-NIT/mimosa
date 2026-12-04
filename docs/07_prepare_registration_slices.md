# Prepare slices for 2D registration

The next step works on one histological section at a time. To prepare matching
sections, this script first reorders the axes of every input volume in the same
way, placing the stack direction along Z. It then splits along Z to produce
one file per section for histology, MRI and their masks. This prepares the
images without calculating an alignment.

## Inputs

- Original stacked C0 and requested histology channels.
- MRI and MRI brain mask in the original histology coordinate system and on
  its voxel grid, from [initial alignment](05_initial_alignment.md).
- The [histology mask](06_histology_masking.md), usually from C0.

All inputs must share C0's dimensions and voxel-to-physical-coordinate matrix
(affine), with coordinates in millimeters. This ensures that splitting at the
same index selects the same physical plane in every volume.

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

For a volume stacked along Y, `--swap=x,z,y` places that stack direction along
the new Z axis. As a result, each extracted section contains the original X/Z
plane. Choose the permutation for your own stack direction, then pass the
**same value** to registration so it can restore the original axis order when
rebuilding the volume. The session folder comes from the resampled MRI filename.

## Output

```text
derivatives/3D/registration/sub-02/work/ses-01/res-8x/split/
  histology-C0/   histology-C1/   histology-mask/   mri/   mri-mask/
```

Each folder contains `slice_0000.nii.gz`, `slice_0001.nii.gz`, etc., allowing
the next step to pair files by their number. These numbers represent positions
in the volume, not original CZI chunk identifiers. Once splitting is complete,
the temporary reordered volumes are deleted because only the slice files are
needed for registration. Existing slice folders cause an error to avoid mixing
two preparations.

Details: [registration geometry](geometry.md#registration-spaces-and-grids).
Next: [rigid 2D registration](08_rigid_2d_registration.md).
