from pathlib import Path

import nibabel as nib
import numpy as np
from fsl.wrappers import flirt

from core.registration.alignement_mri_micr import resample_image


def register_slice(
    histology_path,
    histology_mask_path,
    mri_mask_path,
    matrix_path,
    output_path,
):
    """Estimate a 2D transform from masks and apply it to histology."""
    matrix_path = Path(matrix_path)

    # Empty masks cannot provide a reliable registration.
        # Detect empty masks before estimating a transform.
    empty_mask = False

    for path in (histology_mask_path, mri_mask_path):
        data = nib.load(path).get_fdata()

        if not np.isfinite(data).all():
            raise ValueError(f"Mask contains non-finite values: {path}")

        if not np.any(data > 0):
            empty_mask = True
    matrix_path.parent.mkdir(parents=True, exist_ok=True)

    # Estimate the histology-to-MRI transform from the masks.
    if empty_mask:
        # Keep the initial placement when registration is undefined.
        np.savetxt(matrix_path, np.eye(4), fmt="%.12f")
        print(
            f"{Path(histology_path).name}: empty mask; "
            "keeping initial placement."
        )
    else:
        # Estimate the histology-to-MRI transform from the masks.
        flirt(
            src=str(histology_mask_path),
            ref=str(mri_mask_path),
            omat=str(matrix_path),
            twod=True,
        )

    # Apply the transform to the original histology intensities.
    output_path = resample_image(
        source_path=histology_path,
        reference_path=mri_mask_path,
        output_path=output_path,
        matrix_path=matrix_path,
        interp="trilinear",
        twod=True,
    )

    return matrix_path, output_path