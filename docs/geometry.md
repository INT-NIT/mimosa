# Geometry: coordinate system and affine matrices

This page gathers all the geometry of the pipeline in one place: the slice
vocabulary, the physical-depth formula, and how the affine (SForm) matrix is
built at each step. The usage pages link here instead of repeating the math.

## Slice vocabulary and depth

- **SliceIndex** — the raw number that identifies a histological section (the
  chunk number read from the CZI filename or declared in the YAML). It is
  arbitrary and not necessarily contiguous.
- **SlicePosition** — the rank of that section in the complete, ordered brain
  stack (`0, 1, 2, ...`). This is what places the slice in depth.
- **NumberOfSlices** — the total number of positions in the **complete** brain.

The physical depth of a slice uses the centered stack coordinate:

```text
physical_z = (slice_position - (number_of_slices - 1) / 2) * slice_spacing
```

with `slice_spacing = original_thickness_um / 1000` (mm). This places the whole
stack around physical coordinate zero. Example with `number_of_slices = 4` and
`slice_spacing = 0.1 mm`:

```text
slice_position = 0 -> Z = -0.15 mm
slice_position = 1 -> Z = -0.05 mm
slice_position = 2 -> Z =  0.05 mm
slice_position = 3 -> Z =  0.15 mm
```

The geometric center is at `Z = 0`. With an even number of slices, zero lies
between the two central slices.

### Why NumberOfSlices must be the complete brain

Because the depth depends on `number_of_slices`, this total must always be the
one of the **complete** brain. If the complete brain has 200 sections and you
export only 10, those 10 must still be positioned with `number_of_slices = 200`,
not `10`, otherwise their depth is wrong.

This is why the slice positions are always computed from the **complete** slice
list declared in the YAML, and why you export a subset with `-only_slices`
(which keeps the full total) rather than by deleting slices from the YAML.

## 2D slice affine matrix

Each downsampled NIfTI slice receives a 4 x 4 affine matrix:

```text
[ pixel_spacing_x       0                  0              origin_x ]
[       0         pixel_spacing_y          0              origin_y ]
[       0               0            slice_spacing        origin_z ]
[       0               0                  0                  1     ]
```

### X and Y spacing

```text
pixel_spacing_x = exported_pixel_size_x_um / 1000
pixel_spacing_y = exported_pixel_size_y_um / 1000
```

(the division by 1000 converts micrometres to millimetres).

### X and Y origin

The X/Y origin centers the image on its own **downsampled** pixel grid
(`WidthPixels-DS`, `HeightPixels-DS` in the JSON sidecar):

```text
origin_x = - (ds_width  - 1) / 2 * pixel_spacing_x
origin_y = - (ds_height - 1) / 2 * pixel_spacing_y
```

Every slice is exported with **odd** dimensions (one background row/column is
added if needed), so the central pixel sits exactly on 0. All slices then share
the same in-plane center, and the different resolutions stay aligned with each
other.

### Z position

```text
origin_z = (slice_position - (number_of_slices - 1) / 2) * slice_spacing
```

(see the depth formula above).

## Padding and the affine matrix

Padding adds zero-valued pixels around the image. The tissue must stay at the
same physical coordinates, so the origin is shifted by the pixels added before
the image:

```text
padded_origin_x = origin_x - padding_before_x * pixel_spacing_x
padded_origin_y = origin_y - padding_before_y * pixel_spacing_y
padded_origin_z = origin_z
```

In vector form:

```text
padded_origin = origin
              - padding_before_x * x_axis_vector
              - padding_before_y * y_axis_vector
```

where `x_axis_vector` and `y_axis_vector` are the first and second columns of
the affine. The Z origin does not change (padding is only in the image plane).
Because slices are exported odd and the target is odd, the padding is split
exactly in half (no rounding), so raw, padded and volume all overlay, and the
different resolutions align with each other.

## 3D volume affine matrix

The volume matrix is built from the matrix of one padded slice used as a
reference (the available slice with the smallest `SliceIndex`). Since every
padded slice shares the same in-plane origin, any slice gives the same X/Y.

**Step 1 - start from the reference slice matrix.** It already holds the X/Y
spacing, the X/Y origin after padding, the stack spacing and the physical
position of that slice.

**Step 2 - move the origin to volume position 0.** The volume matrix must
describe `volume[:, :, 0]`, so the origin is moved backward by the reference
slice position:

```text
volume_origin = reference_slice_origin
              - reference_slice_position * stack_axis_vector
```

Along Z:

```text
volume_z_origin = reference_slice_z - reference_slice_position * slice_spacing
```

**Step 3 - why it is centered and independent of the reference.** The reference
slice already has the centered position
`reference_slice_z = (reference_slice_position - (number_of_slices - 1)/2) * slice_spacing`.
Substituting, the `reference_slice_position` terms cancel:

```text
volume_z_origin = -((number_of_slices - 1) / 2) * slice_spacing
```

So the volume always starts at stack position 0, whatever slice was the
reference.

**Step 4 - geometric center.** Plugging the center index
`(number_of_slices - 1) / 2` gives `center_z = 0`: the volume is centered on
zero along the stack axis.

## Reorientation of the 3D volume

`-reorient` applies the same axis operation to the voxel array **and** the
matrix. An axis permutation permutes the corresponding affine columns; a flip
changes the sign of that column and moves the origin to the old last voxel:

```text
new_volume_origin = old_volume_origin + old_axis_vector * (axis_size - 1)
```

This preserves the physical position of every voxel, using only permutations and
flips (no resampling). The result is written to both the SForm and the QForm.

> Note: at the 2D conversion step, `-reorient` rewrites only the SForm matrix,
> not the pixels. The actual voxel-array reorientation happens here, at stacking.

## Registration spaces and grids

A **coordinate system** (reference frame) defines where a point is located in
physical space, using coordinates in millimeters. A **voxel grid** describes
how an image samples that space: its dimensions, voxel sizes, orientation and
position. Two images can therefore use the same coordinate system while having
different voxel grids, for example if one has been cropped or resampled.

Registration starts from a histology point `p` that corresponds to the
stereotaxic MRI origin. The translation `t = -p` brings that point to MRI zero;
rotation and scale are not estimated at this stage.

```text
Original histology -- forward transform --> MRI stereotaxic coordinate system
Original MRI ------ inverse transform ---> original histology coordinate system
```

The first branch updates the histology SForm/QForm to change the physical
position assigned to its voxels, while keeping their intensity values. The
second branch places the MRI in the histology coordinate system and resamples
it on the histology voxel grid, so corresponding sections can be compared.
Trilinear interpolation estimates MRI intensities between input voxels; nearest
neighbour preserves the discrete labels when resampling masks.

The saved FLIRT matrix depends on the source and reference image geometries.
The MRI mask is therefore first resampled onto the input MRI grid, allowing
the same inverse matrix to be applied to both. A FLIRT transformation matrix
must be converted before using it as a NIfTI header affine.

In registration outputs, `space-native` identifies the **original histology
coordinate system**; the MRI, masks and corrected histology are sampled on the
original histology grid. `space-stereo` identifies the MRI stereotaxic coordinate
system, but does not imply identical voxel grids. Also, `res-8x` is the sampling
label inherited from stacking, not an 8 mm voxel size.

For slice preparation, `--swap=x,z,y` places the original Y stack direction
along Z, leaving the original X/Z plane in each section. The rigid 2D step
then translates and rotates within that plane, without moving a section to a
different stack position. Finally, reconstruction restores the original axis
order and merges along the original stack axis.

See [initial alignment](05_initial_alignment.md) and
[rigid 2D registration](08_rigid_2d_registration.md) for commands and outputs.
