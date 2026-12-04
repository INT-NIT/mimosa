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

from core.registration.prepare_slices import prepare_slices

import argparse
from pathlib import Path

import nibabel as nib
import numpy as np

from core.bids.bids_manager import get_histology_volume_path
from core.registration.prepare_slices import prepare_slices
from tempfile import TemporaryDirectory

parser = argparse.ArgumentParser(description="Prepare slices for 2D registration.")
parser.add_argument("--bids-root", required=True)
parser.add_argument("--subject", required=True)
parser.add_argument("--resolution", default="8x")
parser.add_argument("--channels", nargs="+", default=["C0"])
parser.add_argument("--mri-on-histology", required=True)
parser.add_argument("--histology-mask", required=True)
parser.add_argument("--mri-mask-on-histology", required=True)
parser.add_argument("--swap", required=True, help="Example: --swap=x,z,y")


def main():
    args = parser.parse_args()
    subject = f"sub-{args.subject.removeprefix('sub-')}"


    root = (
        Path(args.bids_root).expanduser().resolve()
        / "derivatives" / "3D" / "registration" / subject
    )

    mri_path = Path(args.mri_on_histology).expanduser().resolve()
    session = next(
        (part for part in mri_path.name.split("_") if part.startswith("ses-")),
        None,
    )

    work = root / "work"
    if session:
        work = work / session
    work = work / f"res-{args.resolution}" / "split"

    # Each entry defines: input, output folder, filename prefix, suffix.
    volumes = {}

    for channel in dict.fromkeys(["C0", *args.channels]):
        path = get_histology_volume_path(
            args.bids_root, args.subject, channel, args.resolution
        )
        volumes[f"histology-{channel}"] = (
            path, "micr", f"{subject}_stain-{channel}", "FLUO"
        )

    mri_prefix = f"{subject}_{session}" if session else subject
    volumes["mri"] = (mri_path, "anat", mri_prefix, "T2w")
    volumes["histology-mask"] = (
        Path(args.histology_mask).expanduser().resolve(),
        "micr", f"{subject}_stain-C0", "mask",
    )
    volumes["mri-mask"] = (
        Path(args.mri_mask_on_histology).expanduser().resolve(),
        "anat", mri_prefix, "mask",
    )

    reference = nib.load(volumes["histology-C0"][0])
    jobs = []

    # Check all volumes before creating outputs.
    for name, (source, folder, prefix, suffix) in volumes.items():
        image = nib.load(source)
        if (
            len(image.shape) != 3
            or image.shape != reference.shape
            or not np.allclose(image.affine, reference.affine, rtol=0, atol=1e-5)
            or image.header.get_xyzt_units()[0] != "mm"
            or reference.header.get_xyzt_units()[0] != "mm"
        ):
            raise ValueError(f"{name} must share the original C0 grid in mm.")

        slices_dir = work / name

        if slices_dir.exists():
            raise FileExistsError(f"Outputs already exist for {name}.")

        jobs.append((source, slices_dir))

    for source, slices_dir in jobs:
        with TemporaryDirectory(prefix="mimosa_slices_") as temporary_dir:
            swapped_path = Path(temporary_dir) / "swapped.nii.gz"

            slices = prepare_slices(
                source,
                swapped_path,
                slices_dir,
                args.swap.split(","),
            )

        print(
            f"{source.name}: {len(slices)} slices saved to {slices_dir}"
        )

if __name__ == "__main__":
    main()