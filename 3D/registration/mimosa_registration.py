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

import nibabel as nib
import numpy as np
from fsl.wrappers import fslswapdim, fslmerge

from core.registration.register_slice import register_slice
from core.registration.alignement_mri_micr import resample_image


def main():
    """Register slices once from C0 and transform the requested channels."""
    parser = argparse.ArgumentParser(
        description="Register histology channels."
    )
    parser.add_argument("--bids-root", required=True)
    parser.add_argument("--subject", required=True)
    parser.add_argument("--session")
    parser.add_argument("--channels", nargs="+", default=["C0"])
    parser.add_argument("--resolution", default="8x")
    parser.add_argument("--swap", required=True)
    parser.add_argument("--desc", required=True,default="rigid2D")
    args = parser.parse_args()

    channels = list(dict.fromkeys(args.channels))
    subject = f"sub-{args.subject.removeprefix('sub-')}"
    session = (
        f"ses-{args.session.removeprefix('ses-')}"
        if args.session else None
    )
    prefix = f"{subject}_{session}" if session else subject

    if not args.desc.isascii() or not args.desc.isalnum():
        raise ValueError("--desc must contain only ASCII letters and digits.")

    # Compute the return swap from the preparation swap.
    axes = tuple(axis.strip().lower() for axis in args.swap.split(","))
    allowed = {"x", "y", "z", "-x", "-y", "-z"}

    if len(axes) != 3 or any(axis not in allowed for axis in axes):
        raise ValueError("--swap must contain three valid axes.")

    originals = [axis.lstrip("-") for axis in axes]
    if set(originals) != {"x", "y", "z"}:
        raise ValueError("Each axis must appear once.")

    inverse_axes = []
    for axis in "xyz":
        index = originals.index(axis)
        sign = "-" if axes[index].startswith("-") else ""
        inverse_axes.append(sign + "xyz"[index])

    # Locate inputs and define outputs.
    root = (
        Path(args.bids_root).expanduser().resolve()
        / "derivatives" / "3D" / "registration" / subject
    )

    scope = (
        (Path(session) if session else Path())
        / f"res-{args.resolution}"
    )
    split_dir = root / "work" / scope / "split"
    run_dir = root / "work" / scope / args.desc
    matrix_dir = root / "transfo" / "slice2d" / scope / args.desc

    outputs = {
        channel: root / "micr" / (
            f"{prefix}_stain-{channel}_space-native_res-{args.resolution}"
            f"_desc-{args.desc}_FLUO.nii.gz"
        )
        for channel in channels
    }

    # Match the slice numbers across channels and masks.
    names = sorted(
        (
            path.name
            for path in (split_dir / "histology-C0").glob("slice_*.nii.gz")
        ),
        key=lambda name: int(name[6:-7]),
    )

    if not names:
        raise FileNotFoundError(f"No C0 slices found in {split_dir}")

    if [int(name[6:-7]) for name in names] != list(range(len(names))):
        raise ValueError("Slice numbering must start at zero without gaps.")

    folders = [
        f"histology-{channel}"
        for channel in dict.fromkeys(["C0", *channels])
    ]
    folders += ["histology-mask", "mri-mask"]

    for folder in folders:
        found = {
            path.name
            for path in (split_dir / folder).glob("slice_*.nii.gz")
        }
        if found != set(names):
            raise ValueError(
                f"Prepare all matching slices for {folder} first."
            )

    # Reusing a FLIRT matrix requires matching input grids.
    for name in names:
        reference = nib.load(split_dir / "histology-C0" / name)

        for folder in folders:
            image = nib.load(split_dir / folder / name)

            if (
                image.shape != reference.shape
                or not np.allclose(
                    image.affine, reference.affine, rtol=0, atol=1e-5
                )
                or image.header.get_xyzt_units()[0] != "mm"
            ):
                raise ValueError(f"Grid mismatch: {folder}/{name}")

    # Do not overwrite an existing run.
    for path in (run_dir, matrix_dir, *outputs.values()):
        if path.exists():
            raise FileExistsError(f"Output already exists: {path}")

    registered_dir = run_dir / "registered"
    restored_dir = run_dir / "restored"

    (registered_dir / "C0").mkdir(parents=True)
    matrix_dir.mkdir(parents=True)
    (root / "micr").mkdir(parents=True, exist_ok=True)

    for channel in channels:
        (restored_dir / channel).mkdir(parents=True)

    restored_paths = {channel: [] for channel in channels}

    for number, name in enumerate(names, start=1):
        reference_mask = split_dir / "mri-mask" / name
        matrix = matrix_dir / name.replace(".nii.gz", ".mat")

        # Calculate one matrix and apply it to C0.
        # This function also handles empty masks.
        register_slice(
            histology_path=split_dir / "histology-C0" / name,
            histology_mask_path=split_dir / "histology-mask" / name,
            mri_mask_path=reference_mask,
            matrix_path=matrix,
            output_path=registered_dir / "C0" / name,
        )

        # Apply the same matrix to the other requested channels.
        for channel in channels:
            registered = registered_dir / channel / name

            if channel != "C0":
                resample_image(
                    source_path=split_dir / f"histology-{channel}" / name,
                    reference_path=reference_mask,
                    output_path=registered,
                    matrix_path=matrix,
                    interp="trilinear",
                    twod=True,
                )

            # Restore the original dimension order.
            restored = restored_dir / channel / name

            fslswapdim(
                str(registered),
                *inverse_axes,
                output=str(restored),
            )

            restored_paths[channel].append(str(restored))

        print(f"{number}/{len(names)}: {name}")

    # Rebuild one volume per requested channel.
    for channel in channels:
        paths = restored_paths[channel]

        if axes[2].startswith("-"):
            paths = paths[::-1]

        fslmerge(
            originals[2],
            str(outputs[channel]),
            *paths,
        )

        print(f"Registered {channel} volume: {outputs[channel]}")


if __name__ == "__main__":
    main()