import os
import sys

# Find the repository root containing core/.
_ROOT = os.path.abspath(os.path.dirname(__file__))
while (
    _ROOT != os.path.dirname(_ROOT)
    and not os.path.isdir(os.path.join(_ROOT, "core"))
):
    _ROOT = os.path.dirname(_ROOT)
sys.path.insert(0, _ROOT)

import argparse
from pathlib import Path
import numpy as np
from fsl.data.image import Image
from core.bids.bids_manager import (
    get_histology_volume_path,
    save_initial_transforms,
)
from core.registration.alignement_mri_micr import (
    compute_initial_transforms,
    create_stereo_histology,
    resample_image,
)
def parse_arguments():
    """Read the initial alignment inputs from the command line."""
    parser = argparse.ArgumentParser(
        description="Prepare the initial histology-to-MRI alignment."
    )
    parser.add_argument("--bids-root", required=True)
    parser.add_argument("--subject", required=True)
    parser.add_argument(
    "--channels",
    nargs="+",
    default=["C0"],
    help="Histology channels to transform, using C0 as the reference.",
)
    parser.add_argument("--resolution", default="8x")
    parser.add_argument("--mri", required=True)
    parser.add_argument(
        "--mri-mask",
        required=True,
        help="Mask MRI ",
    )
    parser.add_argument(
        "--histology-point-mm",
        nargs=3,
        type=float,
        metavar=("X", "Y", "Z"),
        required=True,
    )
    parser.add_argument("--desc", required=True , default="T2wBrain")
    return parser.parse_args()

if __name__ == "__main__":
    args = parse_arguments()
        # Find all requested channels and the C0 reference.
    channel_paths = {}

    for channel in dict.fromkeys(["C0", *args.channels]):
        channel_paths[channel] = get_histology_volume_path(
            bids_root=args.bids_root,
            subject=args.subject,
            channel=channel,
            resolution=args.resolution,
        )

    histology_path = channel_paths["C0"]

    # Check that the same FLIRT matrix can be reused across channels.
    reference = Image(str(histology_path))

    for channel, path in channel_paths.items():
        image = Image(str(path))

        same_grid = (
            image.shape == reference.shape
            and np.allclose(
                image.pixdim, reference.pixdim,
                rtol=0, atol=1e-5,
            )
            and np.allclose(
                image.voxToWorldMat, reference.voxToWorldMat,
                rtol=0, atol=1e-5,
            )
            and image.header.get_xyzt_units()[0]
            == reference.header.get_xyzt_units()[0]
        )

        if not same_grid:
            raise ValueError(
                f"Channel {channel} does not share the C0 grid."
            )
   

    # Compute the physical translation and both FLIRT matrices.
    forward_matrix, inverse_matrix = compute_initial_transforms(
        histology_path=histology_path,
        mri_path=args.mri,
        histology_point_mm=args.histology_point_mm,
    )

    # Save the FLIRT matrices.
    forward_path, inverse_path = save_initial_transforms(
        bids_root=args.bids_root,
        subject=args.subject,
        forward_matrix=forward_matrix,
        inverse_matrix=inverse_matrix,
    )

    # Build the output path for the translated histology.
    subject_label = f"sub-{args.subject.removeprefix('sub-')}"

    registration_dir = (
        Path(args.bids_root).expanduser().resolve()
        / "derivatives" / "3D" / "registration"
        / subject_label
    )


        # Apply the saved forward matrix to each requested channel.
    for channel in dict.fromkeys(args.channels):
        stereo_path = registration_dir / "micr" / (
            f"{subject_label}_stain-{channel}_space-stereo"
            f"_res-{args.resolution}_FLUO.nii.gz"
        )

        create_stereo_histology(
            histology_path=channel_paths[channel],
            mri_path=args.mri,
            forward_matrix_path=forward_path,
            output_path=stereo_path,
        )

        print(f"Stereo histology ({channel}): {stereo_path}")
    # Resample the MRI onto the original histology grid.
    # Preserve the session entity from the source MRI filename.
    mri_session = next(
        (part for part in Path(args.mri).name.split("_")
         if part.startswith("ses-")),
        None,
    )
    mri_prefix = f"{subject_label}_{mri_session}" if mri_session else subject_label
    mri_output_path = registration_dir / "anat" / (
        f"{mri_prefix}_space-native_res-{args.resolution}_T2w.nii.gz"
    )

    resample_image(
        source_path=args.mri,
        reference_path=histology_path,
        output_path=mri_output_path,
        matrix_path=inverse_path,
    )

    print(f"Histology to MRI matrix: {forward_path}")
    print(f"MRI to histology matrix: {inverse_path}")
    print(f"MRI on histology grid: {mri_output_path}")
        
    # Resample the existing brain mask onto the input MRI grid.
    mask_on_mri_path = registration_dir / "anat" / (
        f"{mri_prefix}_space-stereo_desc-{args.desc}_mask.nii.gz"
    )

    resample_image(
        source_path=args.mri_mask,
        reference_path=args.mri,
        output_path=mask_on_mri_path,
        interp="nearestneighbour",
    )

    # Apply the inverse transform onto the original histology grid.
    mask_on_histology_path = registration_dir / "anat" / (
        f"{mri_prefix}_space-native_res-{args.resolution}"
        f"_desc-{args.desc}_mask.nii.gz"
    )

    resample_image(
        source_path=mask_on_mri_path,
        reference_path=histology_path,
        output_path=mask_on_histology_path,
        matrix_path=inverse_path,
        interp="nearestneighbour",
        twod=False,
    )

    print(f"Brain mask on MRI grid: {mask_on_mri_path}")
    print(f"Brain mask on histology grid: {mask_on_histology_path}")