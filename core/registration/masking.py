from pathlib import Path

import nibabel as nib
import numpy as np
from skimage.filters import threshold_otsu


def create_otsu_mask(volume_path, output_path):
    """Create a binary 3D mask using one global Otsu threshold."""
    volume_path = Path(volume_path).expanduser().resolve()
    output_path = Path(output_path).expanduser().resolve()

    if volume_path == output_path:
        raise ValueError("Output must differ from the input volume.")

    # Load the complete volume.
    image = nib.load(volume_path)
    data = image.get_fdata(dtype=np.float32)

    if data.ndim != 3:
        raise ValueError("Expected a 3D volume.")

    if not np.isfinite(data).all() or data.min() == data.max():
        raise ValueError("Expected finite, varying intensities.")

    # Compute one threshold for the entire volume.
    threshold = float(threshold_otsu(data, nbins=256))
    mask = (data > threshold).astype(np.uint8)

    # Keep the original grid and spatial information.
    header = image.header.copy()
    header.set_data_dtype(np.uint8)

    mask_image = image.__class__(mask, image.affine, header)
    mask_image.header.set_slope_inter(1, 0)
    mask_image.header["cal_min"] = 0
    mask_image.header["cal_max"] = 1

    output_path.parent.mkdir(parents=True, exist_ok=True)
    nib.save(mask_image, output_path)

    return output_path, threshold