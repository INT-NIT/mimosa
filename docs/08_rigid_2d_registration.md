# Rigid 2D registration and volume reconstruction

Registers each histology mask slice to the corresponding MRI mask slice with
FLIRT `-2D` (in-plane translation and rotation). Applies that transformation to
C0 and the requested channels, then reconstructs their 3D volumes.
This step does not estimate scaling, shearing or nonlinear deformation.

## Inputs

Matching numbered histology and mask slices from
[slice preparation](07_prepare_registration_slices.md). C0 must be available
even when only another channel is requested. MRI intensity slices are useful
for visual checks, but the fitting itself uses the two **masks**.

## Algorithm

```text
Histology mask slice -> fit to MRI mask slice -> one FLIRT matrix
                                                 |
                              apply to C0 and other channels
                                                 |
                         restore axis order -> merge into 3D
```

If either mask is empty, the matrix is identity and the initial placement is
kept. Other channels reuse the C0 geometry and the same matrix; they are not
registered independently. Image intensities are resampled with trilinear
interpolation.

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

`space-native` refers to the original histology grid. Matrices and working
slices are retained; no JSON sidecars are generated. Existing run folders or
final volumes cause an error. To compare runs, choose a new alphanumeric
`--desc`, for example `rigid2Dtest`; spelling and case affect the paths.

## Quality control

Overlay registered C0 with the MRI on the histology grid. Inspect several
sections, internal landmarks and continuity in orthogonal views. Display the
MRI mask transparently; contour agreement alone does not establish accuracy.
Do not treat the original, untransformed Otsu mask as a registered mask.

Details: [registration geometry](geometry.md#registration-spaces-and-grids).
