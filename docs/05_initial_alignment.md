# Initial alignment (histology and subject MRI)

To compare histology with the same animal's MRI, this step first establishes
a shared anatomical position. The user identifies the histology point matching
the stereotaxic MRI origin; the code then calculates the translation between
the two coordinate systems. Rotation, scale and local shape are not adjusted.

## Inputs

- Original stacked C0 and requested channels, sharing the same 3D grid in mm:
  `derivatives/3D/stacking/sub-02/micr/res-8x/sub-02_C0_res-8x_volume.nii.gz`.
- A stereotaxic T2 MRI and an existing brain mask in the same physical MRI space.
- The histology point corresponding to MRI coordinate `(0, 0, 0)`, expressed
  in **physical millimeters**, not voxel indices. Identifying only the matching
  section does not determine the point's two in-plane coordinates.

## Algorithm

```text
Selected histology point -> translation to MRI origin -> two FLIRT matrices :
  forward -> update histology SForm/QForm; keep the voxel array
  inverse -> resample MRI and its brain mask onto the ORIGINAL histology grid
```

The MRI mask may cover the same brain but have different voxel dimensions or
image boundaries from the MRI. The code therefore first represents the mask
on the MRI's voxel grid (the arrangement of its voxels). Because the saved
inverse FLIRT matrix was calculated for that MRI geometry, it can then be
applied to both the MRI and this matching mask.

Moving an image onto a new grid requires assigning values to new voxel
positions. For MRI intensities, trilinear interpolation combines neighbouring
values to estimate the signal at those positions. For a binary mask, nearest
neighbour instead copies an existing value, keeping labels at 0 or 1.

The following steps use the original histology and the MRI/mask brought into
its coordinate system and voxel grid. This lets corresponding sections be
compared directly. The stereo histology copies provide the other representation:
histology positioned in the MRI coordinate system.

## Command

Run from the repository root. This is a Sully example: replace paths and the
manually identified point for another animal.

```bash
python 3D/registration/mimosa_initial_alignment.py \
  --bids-root /path/to/BIDS \
  --subject 02 \
  --channels C0 C1 \
  --resolution 8x \
  --mri /path/to/MRI/sub-Sully_ses-01_space-stereo_desc-pad_T2w.nii.gz \
  --mri-mask /path/to/MRI/sub-Sully_ses-01_space-stereo_brainmask_so.nii.gz \
  --histology-point-mm 0 -5.137463 -7.646446
```

## Options

| Option | What it does | Default |
|--------|--------------|---------|
| `--bids-root` | Dataset root. **Required.** | — |
| `--subject` | Histology subject, with or without `sub-`. **Required.** | — |
| `--channels` | Channels to export; C0 is always needed as reference. | `C0` |
| `--resolution` | Stacked volume resolution label. | `8x` |
| `--mri` | Stereotaxic T2 MRI. **Required.** | — |
| `--mri-mask` | Existing MRI brain mask. **Required.** | — |
| `--histology-point-mm X Y Z` | Histology point to move to MRI zero. **Required.** | — |
| `--desc` | Description entity for the two output masks only. | `T2wBrain` |

## Output

Under `derivatives/3D/registration/sub-02/`, using the example and defaults:

```text
transfo/initial/sub-02_histo2mriStereo.mat
transfo/initial/sub-02_mriStereo2histo.mat
micr/sub-02_stain-C0_space-stereo_res-8x_FLUO.nii.gz  (also C1)
anat/sub-02_ses-01_space-native_res-8x_T2w.nii.gz
anat/sub-02_ses-01_space-stereo_desc-T2wBrain_mask.nii.gz
anat/sub-02_ses-01_space-native_res-8x_desc-T2wBrain_mask.nii.gz
```

The session is taken from the MRI filename when present. Here `space-native`
identifies the **original histology coordinate system**. The MRI and mask are
also sampled on its voxel grid, so their voxel positions correspond to those
of the original histology. By contrast, `space-stereo` identifies the MRI's
stereotaxic coordinate system.

The script saves these NIfTI images and transformation matrices without JSON
sidecars. Running it again with the same output names replaces existing files.

Details: [registration geometry](geometry.md#registration-spaces-and-grids).
Next: [histology masking](06_histology_masking.md).
