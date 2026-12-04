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

from core.bids.bids_manager import get_histology_volume_path
from core.registration.masking import create_otsu_mask


def main():
    """Create a histology mask from a stacked BIDS volume."""
    parser = argparse.ArgumentParser(description="Create an Otsu histology mask.")
    parser.add_argument("--bids-root", required=True)
    parser.add_argument("--subject", required=True)
    parser.add_argument("--channel", default="C0")
    parser.add_argument("--resolution", default="8x")
    parser.add_argument("--desc", required=True, default="otsu")
    args = parser.parse_args()

    volume_path = get_histology_volume_path(
        bids_root=args.bids_root,
        subject=args.subject,
        channel=args.channel,
        resolution=args.resolution,
    )

    subject = f"sub-{args.subject.removeprefix('sub-')}"
    output_path = (
        Path(args.bids_root).expanduser().resolve()
        / "derivatives" / "3D" / "registration"
        / subject / "micr"
        / (
            f"{subject}_stain-{args.channel}_space-native"
            f"_res-{args.resolution}_desc-{args.desc}_mask.nii.gz"
        )
    )

    mask_path, threshold = create_otsu_mask(volume_path, output_path)

    print(f"Otsu threshold: {threshold:.4f}")
    print(f"Histology mask: {mask_path}")


if __name__ == "__main__":
    main()