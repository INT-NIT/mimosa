from pathlib import Path

import nibabel as nib
import numpy as np
from fsl.data.image import Image
from fsl.transform.flirt import toFlirt, flirtMatrixToSform
from fsl.wrappers import applyxfm , flirt
from fsl.wrappers import fslswapdim, fslsplit


def compute_initial_transforms(
    histology_path,
    mri_path,
    histology_point_mm,
):
    """Compute forward and inverse FLIRT transforms from a manual point."""
    histology = Image(str(histology_path))
    mri = Image(str(mri_path))

    for image in (histology, mri):
        if len(image.shape) != 3:
            raise ValueError("Both images must be 3D volumes.")
        if image.header.get_xyzt_units()[0] != "mm":
            raise ValueError("Both images must use millimeters.")

    point = np.asarray(histology_point_mm, dtype=float)

    if point.shape != (3,) or not np.isfinite(point).all():
        raise ValueError("The point must contain three finite coordinates.")
    # world matrix = matrice de transformation en coordonnées physiques
    # Move the selected histology point to the MRI origin.
    world_matrix = np.eye(4)
    world_matrix[:3, 3] = -point

    # Express the same transformation in FLIRT coordinates.
    forward_matrix = toFlirt(
        world_matrix, histology, mri,
        from_="world", to="world",
    )

    inverse_matrix = np.linalg.inv(forward_matrix)

    return forward_matrix, inverse_matrix

def create_stereo_histology(
    histology_path,
    mri_path,
    forward_matrix_path,
    output_path,
):
    """Create a translated histology header from a saved FLIRT matrix."""
    output_path = Path(output_path)

    if output_path.resolve() == Path(histology_path).resolve():
        raise ValueError("Output must differ from the original image.")

    histology = Image(str(histology_path))
    mri = Image(str(mri_path))

    # Read the saved histology-to-MRI FLIRT matrix.
    forward_matrix = np.loadtxt(forward_matrix_path)

    # Convert the FLIRT transform into the new histology header affine.
    new_affine = flirtMatrixToSform(
        forward_matrix,
        histology,
        mri,
    )

    image = nib.load(histology_path)
    image.set_sform(new_affine, code=2)
    image.set_qform(new_affine, code=2, strip_shears=False)

    output_path.parent.mkdir(parents=True, exist_ok=True)
    nib.save(image, output_path)

    return output_path

def resample_image(
    source_path,
    reference_path,
    output_path,
    matrix_path=None,
    interp="trilinear",
    twod=False,
):
    """Resample an image using a FLIRT matrix or header coordinates."""
    output_path = Path(output_path).expanduser().resolve()

    for input_path in (source_path, reference_path):
        if output_path == Path(input_path).expanduser().resolve():
            raise ValueError("Output must differ from the input images.")

    output_path.parent.mkdir(parents=True, exist_ok=True)

    if matrix_path is None:
        transform_options = {"usesqform": True}
    else:
        transform_options = {"init": str(matrix_path)}

    if twod:
        transform_options["twod"] = True

    flirt(
        src=str(source_path), ref=str(reference_path), out=str(output_path),
        applyxfm=True, interp=interp, datatype="float",
        **transform_options,
    )
    return output_path
