<table>
  <tr>
    <td align="left" valign="middle">
      <img src="images/mimosa_logo.png" width="300" alt="The Mimosa Project logo">
    </td>
    <td align="left" valign="middle">
      <h1>The Mimosa Project</h1>
      A set of tools for <strong>M</strong>ultiscale <strong>I</strong>maging for mar<strong>MO</strong>set/<strong>MO</strong>use <strong>S</strong>oftware &amp; <strong>A</strong>nalysis.
    </td>
  </tr>
</table>

# Description

The MIMOSA project aims to provide a multiscale, automated, versatile, and user-friendly tool for 3D reconstruction and cell quantification in the brain of the marmoset (<i>Callithrix jacchus</I>) and mouse using histological sections. Designed to meet the need for precise and accurate quantification in viral tracing experiments, MIMOSA facilitates efficient analysis.

The tool utilizes DAPI staining to register histological sections to MRI atlases of the marmoset brain, while fluorescent protein labeling enables neuron quantification in targeted areas. MIMOSA integrates Cellpose, allowing users to develop custom-trained models for neuron quantification. Additionally, it includes CZI conversion tools that produce downsampled TIFF/NIfTI derivatives and whole-slide OME-TIF overview images. The current TIFF/NIfTI converter requests reduced-resolution data through the CZI reader `zoom` mechanism, while the spatial position of each NIfTI image is encoded in its SForm/QForm matrices.


# Installing for development

```bash
git clone https://github.com/INT-NIT/mimosa.git
cd mimosa
```

### Create the conda environment

**macOS** (tested on macOS Ventura 13.4.1):

```bash
conda env create -f install_env/Mac/environment_macosX_13.4.yml
conda activate mimosa_dev
pip install install_env/Mac/additionnal_package/pylibCZIrw-3.5.1-cp311-cp311-macosx_10_9_universal2.whl
```

**Linux** (tested on Debian 12 bookworm):

```bash
conda env create -f install_env/Linux/requirements_Debian12.yml
conda activate mimosa_dev
```


### Registration prerequisites

The registration scripts additionally require **FSL** (`flirt`, `fslswapdim`,
`fslsplit`, `fslmerge`) and the Python packages `fslpy`, `nibabel`, `numpy` and
`scikit-image`. FSL must be configured in the active environment, including
`FSLDIR` and `FSLOUTPUTTYPE=NIFTI_GZ`; installing `fslpy` alone does not install
FSL. The current rigid 2D workflow does not require ANTs.

# The output is a BIDS dataset

MIMOSA does not just produce image files: it builds an organized **BIDS**
dataset. BIDS (Brain Imaging Data Structure) is a widely used convention that
fixes *where each file goes* and *how it is named*, so that any tool or
collaborator can find and understand the data without asking.

A BIDS dataset has three layers, and MIMOSA fills all three:

- **`sourcedata/`** — stands for the original acquisition. Because the `.czi`
  files are very large, MIMOSA does **not** copy them here: it writes only a
  small marker (an empty placeholder named after the CZI). The real `.czi`
  stay in the acquisition folder referenced by the YAML.
- **raw** (`sub-<subject>/ses-<session>/micr/`) — the primary images in a BIDS
  format. MIMOSA writes the whole-slide **OME-TIF** mosaics here. OME-TIF is
  a valid BIDS microscopy format and provides a convenient overview of the
  acquisition.
- **`derivatives/`** — the downsampled images, the preprocessed slices, and the
  reconstructed 3D volumes.

### note on the BIDS layers

**We did not fully follow the BIDS convention, and we want to be clear about
it.** BIDS says that files in `derivatives/` must be produced from the `raw`
data. Here the `raw` data are the OME-TIF mosaics, but they are only there to
give an idea of the data — to see the whole set of scenes at a reasonable size.
The real inputs are the `.czi` files, not the OME-TIFs. So our downsampled
`derivatives/` are computed from the `.czi`, not from the OME-TIF `raw`.

File names follow the BIDS entities, for example:

```text
sub-Una_ses-01_sample-slide1_chunk-67_stain-C0_res-8x_desc-downsampled_FLUO.nii.gz
   │       │        │            │          │        │         │          │
subject  session   sample      slice      stain  resolution  method    modality
```

You do not build this layout by hand. The conversion workflow uses a YAML
file to describe the acquisitions. The registration scripts take their inputs
from command-line arguments and create their output folders and filenames;
they currently do not write JSON sidecars.





### Registration output layout

Registration extends the existing `derivatives/3D/` folder alongside stacking.
The example below uses `sub-02`, `ses-01`, C0/C1 and the default descriptions.
This is the layout implemented by MIMOSA, including its project-specific folders.

```text
derivatives/3D/
├── stacking/
│   └── sub-02/micr/res-8x/          # original stacked C0 and C1 volumes
└── registration/
    └── sub-02/
        ├── anat/                   # MRI and MRI brain masks
        │   ├── sub-02_ses-01_space-native_res-8x_T2w.nii.gz
        │   ├── sub-02_ses-01_space-stereo_desc-T2wBrain_mask.nii.gz
        │   └── sub-02_ses-01_space-native_res-8x_desc-T2wBrain_mask.nii.gz
        ├── micr/                   # histology volumes and histology mask
        │   ├── sub-02_stain-C0_space-stereo_res-8x_FLUO.nii.gz
        │   ├── sub-02_stain-C0_space-native_res-8x_desc-otsu_mask.nii.gz
        │   └── sub-02_ses-01_stain-C0_space-native_res-8x_desc-rigid2D_FLUO.nii.gz
        ├── transfo/                # saved FLIRT matrices
        │   ├── initial/
        │   │   ├── sub-02_histo2mriStereo.mat
        │   │   └── sub-02_mriStereo2histo.mat
        │   └── slice2d/ses-01/res-8x/rigid2D/
        │       └── slice_0000.mat   # one matrix for each section
        └── work/ses-01/res-8x/      # intermediate slice images
            ├── split/
            │   ├── histology-C0/
            │   ├── histology-C1/
            │   ├── histology-mask/
            │   ├── mri/
            │   └── mri-mask/
            └── rigid2D/
                ├── registered/    # C0/ and C1/: transformed slices
                └── restored/      # C0/ and C1/: original axis order restored
```

In `micr/`, the stereo and registered volumes shown for C0 also exist for C1
when requested. The Otsu mask is generated from C0. In filenames,
`space-native` refers to the original histology coordinate system; images
resampled for registration also use its voxel grid. `space-stereo` refers to
the MRI stereotaxic coordinate system. The distinction between a coordinate
system and a voxel grid is explained in [Geometry](docs/geometry.md#registration-spaces-and-grids).

## How to use ?

This repository processes original `.czi` microscopy slides into 3D volumes
and supports their initial alignment and rigid slice-wise registration to a
subject MRI. Follow these stages:

1. **Configuration** — describe your subjects and slices in `metadata.yml`
2. **Conversion** — convert the original `.czi` slides, either to a global
   overview image or to individual per-scene images
3. **Padding** — align every 2D slice of a subject to a common shape
4. **Stacking** — stack the padded 2D slices into a 3D reconstruction
5. **Registration** — prepare the MRI and masks, register corresponding slices
   and reconstruct the corrected histology volumes

Follow the stages in order. Each one below links to a detailed page with the
exact command, arguments and expected inputs/outputs.


### 1. Configuration

[**Configuration: `metadata.yml`**](docs/00_configuration.md) — declare your
subjects, selected metadata, their `.czi` folders and their slices. Fill this
before conversion. Registration uses command-line arguments rather than this YAML.

---

### 2. Conversion

Two converters are provided. They serve different purposes, not just different
formats:

[**PART 1: CZI → OME-TIF**](docs/01_czi_to_ometif.md) — produces a single
OME-TIF per slide, a global overview image that gives an idea of the whole
scanned `.czi` slide, with its JSON sidecar (for microscopy viewers).

[**PART 2: CZI → NIfTI / TIF**](docs/02_czi_to_nifti-tif.md) — extracts every
scene from each slide as an individual, downsampled NIfTI and/or TIF image (with
the correct physical depth in the brain), so each scene can be worked on
separately. This is the output used by the rest of the pipeline.

---

### 3. Padding

[**Slice padding**](docs/03_padding.md) — applies an adapted common size to each 2D slice of a subject by searching the series for the largest slice (using zero-filling) 

---

### 4. Stacking

[**2D → 3D stacking**](docs/04_stacking.md) — stack the padded 2D slices into a single 3D volume so that all sections are stacked according to their cutting thickness and their relative positions along an axis (to be defined by the user)

---

### 5. Registration to subject MRI

Run these steps after stacking. Examples use `sub-02`, channels C0/C1 and
`res-8x`; adapt the MRI paths and manually identified point to your animal.

1. [**Initial alignment**](docs/05_initial_alignment.md) — position histology
   relative to the stereotaxic MRI and resample MRI/mask onto the histology grid.
2. [**Histology masking**](docs/06_histology_masking.md) — separate foreground
   from background in C0 using an automatically selected intensity threshold.
3. [**Prepare slices**](docs/07_prepare_registration_slices.md) — reorder and
   split matching volumes and masks.
4. [**Rigid 2D registration**](docs/08_rigid_2d_registration.md) — estimate
   one transform per mask pair, apply it to the channels and rebuild volumes.

The current implementation uses an existing MRI brain mask. Atlas-to-MRI
registration and affine/nonlinear histology refinement are not included here.
Outputs follow MIMOSA's layout under `derivatives/3D/registration/`.

---

### Utilities & geometry

Extra scripts (creation of 2D slice / 3D positions table of correspondances, slice finder) and the explanation of the
coordinate system (SForm, `reorient`, physical Z) are documented separately:

[**Utilities**](docs/utilities.md) · [**Geometry**](docs/geometry.md)


# Pipeline overview

Each brain is a stack of histological sections. The pipeline converts them,
places each one in physical space, rebuilds a 3D volume and can register its
sections to the same animal's MRI.

**note: we did not fully follow the BIDS convention.** BIDS says the
`derivatives` must be produced from the `raw` data. In our dataset the `raw`
data are the OME-TIF mosaics, but these are only there to **give an idea of
the data** a way to see the whole set of scenes at a reasonable size. The
real inputs of the pipeline are the `.czi` files, **not** the OME-TIFs. So
the downsampled derivatives are computed from the `.czi`, not from the
OME-TIF `raw`.

```text
                    ┌─── mimosa_czi2ometif_converter.py ──►  OME-TIF mosaic
                    │                                         (filed under: raw, micr/)
   .czi  ───────────┤
 (the only          │
  real source)      └─── mimosa_czi2nii-tif_converter.py ──►  downsampled NIfTI/TIFF
                                                              (filed under: derivatives)
                                                                     │
                                                                     │  mimosa_slice_padding.py
                                                                     ▼
                                                              padded 2D slices
                                                              (derivatives)
                                                                     │
                                                                     │  mimosa_stacking_2D_2_3D.py
                                                                     ▼
                                                              3D volume
                                                              (derivatives)
                                                                     │
                                   subject MRI + brain mask ──────────┤
                                                                     ▼
                                                            initial alignment
                                                                     │
                                                          Otsu mask + splitting
                                                                     │
                                                         rigid 2D registration
                                                                     ▼
                                                        corrected histology volumes
                                                        (derivatives/3D/registration)
```

In the diagram, the OME-TIF `raw` is only an overview of the data. The actual
processing pipeline starts from the original `.czi` files.

### Illustration of the pipeline (WIP) for connectivity in the superior colliculus of the marmoset
<img src="images/marmo_pipeline.png" width="1313" alt="Marmoset Connectivity pipeline">





















































































































