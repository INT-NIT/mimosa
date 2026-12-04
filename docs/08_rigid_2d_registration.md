# Rigid 2D registration and volume reconstruction

To align corresponding sections, this step compares each histology mask slice
with the MRI brain mask slice at the same stack position. FLIRT `-2D` estimates
the in-plane translation and rotation, which are then applied to C0 and the
other requested channels before rebuilding their 3D volumes. Because the model
is rigid, it preserves each section's size and shape.

## Inputs

Use the matching numbered histology and mask slices from
[slice preparation](07_prepare_registration_slices.md). C0 must remain available
even when only another channel is requested, because its geometry is used as
the histology reference. The transformation is estimated from the two **masks**,
rather than from the MRI and fluorescence intensity values.

## Algorithm

```text
Histology mask slice -> fit to MRI mask slice -> one FLIRT matrix
                                                 |
                              apply to C0 and other channels
                                                 |
                         restore axis order -> merge into 3D
```

If either mask is empty, there is no outline to match, so the script keeps
the initial placement by saving an identity matrix. Otherwise, it estimates
one transformation and applies it to all channels sharing the C0 geometry.
Using the same transformation preserves the spatial correspondence between
channels.

After translation or rotation, an output voxel may correspond to a position
between input voxels. Trilinear interpolation therefore combines neighbouring
intensities to estimate the signal there. This is appropriate for intensity
images, whereas nearest neighbour is used when resampling binary masks to
preserve their discrete labels.

## Command

Run from the repository root:

```bash
python 3D/registration/mimosa_registration_2D.py \
  --bids-root /path/to/BIDS \
  --subject 02 \
  --session 01 \
  --channels C0 C1 \
  --resolution 8x \
  --swap=x,z,y
```

## Options

| Option | What it does | Default |
|--------|--------------|---------|
| `--bids-root` | Dataset root. **Required.** | — |
| `--subject` | Histology subject. **Required.** | — |
| `--session` | Session used during preparation; omit only for sessionless inputs. | None |
| `--channels` | Channels to reconstruct. | `C0` |
| `--resolution` | Prepared resolution label. | `8x` |
| `--swap` | Same permutation as slice preparation. **Required.** | — |
| `--desc` | Run/output name; does not select a registration method. | `rigid2D` |

## Output

Under `derivatives/3D/registration/sub-02/`, using the example and defaults:

```text
micr/sub-02_ses-01_stain-C0_space-native_res-8x_desc-rigid2D_FLUO.nii.gz
micr/sub-02_ses-01_stain-C1_space-native_res-8x_desc-rigid2D_FLUO.nii.gz
transfo/slice2d/ses-01/res-8x/rigid2D/slice_0000.mat  (one per slice)
work/ses-01/res-8x/rigid2D/registered/C0/            (also other channels)
work/ses-01/res-8x/rigid2D/restored/C0/              (also other channels)
```

The reconstructed volumes keep the original histology coordinate system and
voxel grid, identified here by `space-native`. Within that space, their tissue
has been moved to match the MRI sections. Matrices and working slices are also
retained to record each section's transformation and intermediate results;
no JSON sidecars are generated.

Existing run folders or final volumes cause an error. For another run, choose
a new alphanumeric `--desc`, such as `rigid2Dtest`, to keep the results separate.
Spelling and case affect the paths.

Details: [registration geometry](geometry.md#registration-spaces-and-grids).
