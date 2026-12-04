from pathlib import Path

import nibabel as nib
from fsl.wrappers import fslswapdim, fslsplit

def prepare_slices(volume_path, swapped_path, slices_dir, swap_axes):
    """Reorder a 3D volume using explicit axes, then split along Z."""
    volume_path = Path(volume_path).expanduser().resolve()
    swapped_path = Path(swapped_path).expanduser().resolve()
    slices_dir = Path(slices_dir).expanduser().resolve()

    # Each original axis must appear exactly once.
    axes = tuple(axis.strip().lower() for axis in swap_axes)
    allowed = {"x", "y", "z", "-x", "-y", "-z"}

    if len(axes) != 3 or any(axis not in allowed for axis in axes):
        raise ValueError("Provide three axes from x, y, z, -x, -y, -z.")

    original_axes = tuple(axis.lstrip("-") for axis in axes)

    if set(original_axes) != {"x", "y", "z"}:
        raise ValueError("Each axis must appear exactly once.")

    if volume_path == swapped_path:
        raise ValueError("Output must differ from the input volume.")

    if swapped_path.exists():
        raise FileExistsError(f"Output already exists: {swapped_path}")

    image = nib.load(volume_path)
    if len(image.shape) != 3:
        raise ValueError("Expected a 3D volume.")

    # The third supplied axis becomes the new Z axis.
    source_axis = "xyz".index(original_axes[2])
    expected_slices = image.shape[source_axis]

    slices_dir.mkdir(parents=True, exist_ok=False)
    swapped_path.parent.mkdir(parents=True, exist_ok=True)

    fslswapdim(
        str(volume_path),
        *axes,
        output=str(swapped_path),
    )

    fslsplit(
        str(swapped_path),
        out=str(slices_dir / "slice_"),
        dim="z",
    )

    slice_paths = sorted(slices_dir.glob("slice_*.nii*"))

    if len(slice_paths) != expected_slices:
        raise RuntimeError(
            f"Expected {expected_slices} slices, got {len(slice_paths)}."
        )

    # Remove the intermediate volume after successful splitting.
    swapped_path.unlink()

    return slice_paths