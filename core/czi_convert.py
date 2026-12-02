from __future__ import annotations

import os
import sys

import nibabel as nib
import numpy as np
import tifffile as tf
from alive_progress import alive_bar
from pylibCZIrw import czi as pyczi
from pathlib import Path
from core.bids import bids_manager as bm
from core.bids import bids_metadata as bmeta
from core.bids.czi_reader import MimosaReader

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from core.downsample import downsample_scene_zoom  # noqa: E402

DESC = "downsampled"


def _as_exponents(value):
    """Normalise one exponent or a collection of them into a sorted list."""
    if isinstance(value, (list, tuple, set)):
        return sorted({int(e) for e in value})
    return [int(value)]


def _as_res_labels(res_label, exponents):
    """Normalise res_label into {exponent: label}, defaulting to '<e>x'."""
    if res_label is None:
        return {e: f"{e}x" for e in exponents}
    if isinstance(res_label, dict):
        return {int(k): v for k, v in res_label.items()}
    if len(exponents) != 1:
        raise ValueError("a single res_label cannot cover several exponents")
    return {exponents[0]: res_label}


def _bids_basename(bids_info, stain, res_label, desc):
    """Build the BIDS basename, inserting res- and desc- when absent."""
    base = bm.build_bids_basename(
        bids_info=bids_info, stain=stain, suffix="FLUO"
    )
    if "_res-" in base:
        return base
    return base.replace("_FLUO", f"_res-{res_label}_desc-{desc}_FLUO")


def _normalize_image(image, norm, datatype):
    """Percentile affine normalization followed by datatype conversion.

    norm = (input_low_pct, input_high_pct, output_low_pct, output_high_pct).
    Output percentages refer to the full representable range of the target type.
    Integer output is clipped and rounded to its valid range.
    float32 output uses a 0..1 range for output percentages.
    """
    arr = np.asarray(image)
    if norm is not None:
        in_low, in_high, out_low, out_high = norm
        valid = np.isfinite(arr)
        if not np.any(valid):
            raise ValueError("Cannot normalize an image with no finite pixels")
        p_low, p_high = np.percentile(arr[valid], [in_low, in_high])
        if not np.isfinite(p_low) or not np.isfinite(p_high) or p_high <= p_low:
            # A constant/degenerate image cannot support an affine mapping.
            # Set finite pixels to the midpoint of the requested output range.
            if datatype == "float32":
                midpoint = (out_low + out_high) / 200.0
            else:
                maximum = 255 if datatype == "int8" else 65535
                midpoint = maximum * (out_low + out_high) / 200.0
            arr = np.where(valid, midpoint, 0)
        else:
            if datatype == "float32":
                scale = 1.0
                target_low, target_high = out_low / 100.0, out_high / 100.0
            else:
                scale = 255 if datatype == "int8" else 65535
                target_low = scale * out_low / 100.0
                target_high = scale * out_high / 100.0
            arr = (arr.astype(np.float64) - p_low) * (
                (target_high - target_low) / (p_high - p_low)
            ) + target_low
            arr = np.where(valid, arr, 0)

    if datatype is None:
        return arr

    if datatype == "int8":
        return np.clip(np.rint(arr), 0, 255).astype(np.uint8)
    if datatype in ("int16", "uint16"):
        # 16-bit microscopy grayscale is represented as unsigned [0, 65535].
        return np.clip(np.rint(arr), 0, 65535).astype(np.uint16)
    if datatype == "float32":
        return np.asarray(arr, dtype=np.float32)
    raise ValueError(f"Unsupported datatype: {datatype}")


def _sidecar(
    reader, rect, stain, factor, scene_idx, shape, is_nifti,
    slice_position_map, thickness, reorient="none", output_format="nii",
    delete_content=False, norm=None, datatype=None,
):
    """Build the JSON sidecar for one exported image, including its sform."""
    meta = reader.get_converted_file_metadata(
        rect=rect,
        stain=stain,
        downsampling_factor=factor,
        is_nifti=is_nifti,
        scene_idx=scene_idx,
        exported_shape=(int(shape[0]), int(shape[1])),
    )
    meta["DownsamplingSource"] = "CZI zoom (ZEN pyramid)"
    if norm is not None:
        meta["IntensityNormalization"] = {
            "Method": "affine percentile",
            "InputPercentiles": [norm[0], norm[1]],
            "OutputPercentages": [norm[2], norm[3]],
        }
    if datatype is not None:
        meta["OutputDatatype"] = datatype

    if output_format == "both":
        meta["ConvertedTo"] = "NIfTI and TIF"

    if slice_position_map is not None:
        meta = bmeta.add_sform_to_json_metadata(
            meta=meta,
            slice_position_map=slice_position_map,
            original_thickness=thickness,
            reorient=reorient,
        )

    if delete_content:
        meta["DeleteContent"] = True
        meta["DeleteContentMethod"] = "zero_fill"

    return meta


def _save_nifti(path, image, sform, datatype=None):
    """Write a 2D NIfTI image with requested dtype and affine."""
    if datatype == "int8":
        dtype = np.uint8
    elif datatype in ("int16", "uint16"):
        dtype = np.uint16
    elif datatype == "float32" or datatype is None:
        dtype = np.float32
    else:
        raise ValueError(f"Unsupported datatype: {datatype}")
    img = nib.Nifti1Image(np.asarray(image, dtype=dtype), sform)
    img.set_sform(sform, code=1)
    img.set_qform(sform, code=1)
    img.header.set_xyzt_units("mm")
    nib.save(img, path)


def czi2bitmapHPC(
    pathin: str,
    czifilename: str,
    bids_root_path: str,
    bids_info: dict,
    downsampling_factor,
    output_format: str,
    res_label=None,
    reader=None,
    slice_position_map=None,
    original_thickness: float = 100,
    reorient: str = "none",
    only_slices=None,
    delete_content: bool = False,
    norm=None,
    datatype=None,
    desc: str = DESC,
):
    """Export CZI scenes at requested resolutions, optionally normalized.

    Percentile normalization is applied separately per scene, channel and
    downsampling resolution. With -norm, default output datatype is uint8.
    """
    # Resolve the BIDS root before asking bids_manager to construct derivative
    # paths. Prefer the explicit BIDS_ROOT environment variable when available:
    # it is the canonical absolute path in this workflow and avoids accidentally
    # resolving a path such as "DATA/Projects/..." relative to the current cwd.
    env_bids_root = os.environ.get("BIDS_ROOT")
    if env_bids_root:
        bids_root_path = env_bids_root
    bids_root_path = os.path.expanduser(os.fspath(bids_root_path))
    if not os.path.isabs(bids_root_path):
        raise ValueError(
            f"BIDS_ROOT must be an absolute path, got {bids_root_path!r}. "
            "Export it as e.g. export BIDS_ROOT=/DATA/Projects/MIMOSA/BIDS-MarMiCo-v5"
        )
    bids_root_path = os.path.normpath(bids_root_path)
    if not os.path.isdir(bids_root_path):
        raise FileNotFoundError(f"BIDS root does not exist: {bids_root_path}")

    output_format = output_format.lower().strip()
    if output_format not in ("tif", "nii", "both"):
        raise ValueError("output_format must be 'tif', 'nii' or 'both'")
    if delete_content and not only_slices:
        raise ValueError("delete_content=True requires a non-empty only_slices selection")
    if only_slices is not None:
        only_slices = {int(index) for index in only_slices}
    if norm is not None:
        norm = tuple(float(v) for v in norm)
        if len(norm) != 4:
            raise ValueError("norm must contain four values")
        in_low, in_high, out_low, out_high = norm
        if not (0 <= in_low < in_high <= 100):
            raise ValueError("input percentile bounds must satisfy 0 <= low < high <= 100")
        if not (0 <= out_low <= 100 and 0 <= out_high <= 100):
            raise ValueError("output percentages must be within 0..100")
        if out_low == out_high:
            raise ValueError("output percentages cannot be equal")
        if datatype is None:
            datatype = "int8"
    if datatype not in (None, "int8", "int16", "uint16", "float32"):
        raise ValueError("datatype must be int8, int16/uint16 or float32")

    exponents = _as_exponents(downsampling_factor)
    res_labels = _as_res_labels(res_label, exponents)
    write_tif = output_format in ("tif", "both")
    write_nii = output_format in ("nii", "both")

    with pyczi.open_czi(os.path.join(pathin, czifilename)) as czidoc:
        scenes = czidoc.scenes_bounding_rectangle
        nb_channels = MimosaReader.get_nb_channels(czidoc)
        folders = {
            exponent: bm.get_derivative_folder(
                bids_root_path, bids_info, res_labels[exponent]
            )
            for exponent in exponents
        }

        # The helper currently creates a default "downsampled" folder. Rename
        # that path component locally when a custom desc label is requested.
        folders = {
            exponent: os.sep.join(
                desc if part == DESC else part
                for part in folder.split(os.sep)
            )
            for exponent, folder in folders.items()
        }

        for folder in folders.values():
            os.makedirs(folder, exist_ok=True)

        for scene_idx in range(len(scenes)):
            rect = scenes[scene_idx]
            roi = tuple(int(rect[i]) for i in range(4))
            slice_idx = reader.get_slice_index_for_scene(scene_idx)
            if slice_idx is None:
                print(f"  WARNING: no slice index for scene {scene_idx}, skipping")
                continue
            if only_slices is not None and slice_idx not in only_slices:
                continue
            bids_info["chunk"] = slice_idx

            with alive_bar(nb_channels, force_tty=True, title=f"Scene {scene_idx}") as bar:
                for channel_idx in range(nb_channels):
                    images = downsample_scene_zoom(
                        czidoc=czidoc,
                        roi=roi,
                        scene=scene_idx,
                        channel=channel_idx,
                        exponents=exponents,
                    )
                    stain_label = f"C{channel_idx}"
                    staining_name = reader.get_channel_name(channel_idx)

                    for exponent in exponents:
                        image = images[exponent]
                        # Normalize before padding so padding pixels do not affect
                        # percentile estimates.
                        if delete_content:
                            image = np.zeros_like(image)
                        else:
                            image = _normalize_image(image, norm, datatype)

                        # Preserve the same even-dimension padding convention.
                        if image.shape[0] % 2 == 0:
                            image = np.pad(image, ((0, 1), (0, 0)))
                        if image.shape[1] % 2 == 0:
                            image = np.pad(image, ((0, 0), (0, 1)))

                        factor = 2 ** exponent
                        base = _bids_basename(bids_info, stain_label, res_labels[exponent], desc)


                        print("WWWWWWWWW",base)

                        if write_tif:
                            tif_path = os.path.join(folders[exponent], base + ".tif")
                            tf.imwrite(tif_path, image, imagej=True)
                            tif_meta = _sidecar(
                                reader, rect, staining_name, factor, scene_idx,
                                (image.shape[1], image.shape[0]), False,
                                slice_position_map, original_thickness,
                                reorient, output_format,
                                delete_content=delete_content, norm=norm, datatype=datatype,
                            )
                            bmeta.write_micr_sidecar_json(tif_path, tif_meta)
                            print("  -> BIDS raw: " + os.path.relpath(tif_path, bids_root_path))

                        if write_nii:
                            nii_path = os.path.join(folders[exponent], base + ".nii.gz")

                            arr = np.swapaxes(image, 0, 1)
                            nii_meta = _sidecar(
                                reader, rect, staining_name, factor, scene_idx,
                                arr.shape[:2], True,
                                slice_position_map, original_thickness,
                                reorient, output_format,
                                delete_content=delete_content, norm=norm, datatype=datatype,
                            )
                            _save_nifti(
                                nii_path, arr,
                                np.asarray(nii_meta.get("SFormMatrix", np.eye(4)), dtype=float),
                                datatype=datatype,
                            )
                            bmeta.write_micr_sidecar_json(nii_path, nii_meta)
                            print("  -> derivatives: " + os.path.abspath(nii_path))
                    del images
                    bar()
    return True
