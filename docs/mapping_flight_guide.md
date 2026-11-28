# Mapping flight guide (VNAV v2)

Status: a procedure for planning and flying a survey for the map packages. Not yet flown. The survey tools (OpenDroneMap) are not
installed or tested on this machine. Values marked TARGET are to be checked on a real survey.

## 1. Purpose
The VPS matches the camera against a signed map package. The package must be built from imagery that is accurately georeferenced
and recent. A mapping flight produces that imagery.

## 2. Overlap
- Forward overlap: at least 80 % (TARGET); side overlap: at least 70 % (TARGET). The GSD of the survey sets the image footprint.
- Altitude: choose the height so the GSD of the map equals the GSD the VPS will use (the map pixel size, 0.5 m for the reference
  package; 10 m for the Sentinel-2 test). Record the GSD in the package metadata.

## 3. Ground control points (GCPs)
- Place at least 5 GCPs (TARGET) across the area, spread over the corners and the middle; mark them so they show in the images.
- Survey each GCP with a GNSS receiver of known accuracy; record the coordinates and the accuracy. The georeferencing uncertainty of the
  package is the GCP residual (the value that goes into the fix uncertainty as the map georeferencing term, see SR-37 and the fix
  uncertainty model).
- Do not use GCPs that move (water, vehicles).

## 4. Processing with OpenDroneMap (not yet run here)
- Input: the survey images with their EXIF positions and the GCP file.
- Output: an orthophoto (north-up, a known GSD) and a georeference report with the GCP residuals.
- Check: the GCP residuals (horizontal) are the package's georeferencing uncertainty; the orthophoto GSD is the map pixel size.
- Then build the signed package (`services/map`) from the orthophoto; the package records its GSD and its georeferencing uncertainty.

## 5. Flying the survey
- Plan the lines north-south or east-west; check the wind; keep the GSD constant (a constant height above the ground).
- Record the flight with the field recorder (`docs/field_recording_guide.md`) so the images and their positions are on one clock.
- Do not fly the survey over the planned route with the VPS in use; the survey is a separate mission.

## 6. Records
- Keep the GCP list, the residuals, the orthophoto, the package metadata and the flight recording together.
