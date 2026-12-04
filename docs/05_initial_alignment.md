# Initial alignment (histology and subject MRI)

Places a stacked histology volume relative to the same animal's stereotaxic
MRI using one manually identified point. This estimates a translation, not
an automatic rotation, scaling or deformable registration.

## Inputs

- Original stacked C0 and requested channels, sharing the same 3D grid in mm:
  `derivatives/3D/stacking/sub-02/micr/res-8x/sub-02_C0_res-8x_volume.nii.gz`.
- A stereotaxic T2 MRI and an existing brain mask in the same physical MRI space.
- The histology point corresponding to MRI coordinate `(0, 0, 0)`, expressed
  in **physical millimeters**, not voxel indices. Identifying only the matching
  section does not determine the point's two in-plane coordinates.

## Algorithm

```text
Selected histology point -> translation to MRI origin -> two FLIRT matrices
  forward -> update histology SForm/QForm; keep the voxel array
  inverse -> resample MRI and its brain mask onto the ORIGINAL histology grid
```

The mask is first resampled onto the input MRI grid so the same inverse FLIRT
matrix can be used. Intensities use trilinear interpolation; masks use nearest
neighbour. The stereo histology copies are not inputs to the following steps.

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
means the **original histology grid**. Existing outputs can be overwritten;
this step does not create JSON sidecars.

## Quality control

In FSLeyes, compare original C0 with the MRI on its grid. Check corresponding
sections and left/right orientation, then inspect the resampled brain mask.
Check the stereo histology copy against the original stereotaxic MRI separately.

Details: [registration geometry](geometry.md#registration-spaces-and-grids).
Next: [histology masking](06_histology_masking.md).
