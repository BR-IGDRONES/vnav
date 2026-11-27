# Imagery sources for the offline map package (India): what I could check, 26 Nov 2026

Status: research summary, NOT legal advice. Every licence needs a review by counsel before a map package built from it is used onboard or shipped. Labels: VERIFIED (read from the source's own pages in search results), PARTIAL (secondary summary, primary text not opened), NOT CHECKED.

Requirements (from the navigation design): offline use on board, allowed to be copied onto the aircraft's SSD, metres-per-pixel known, 0.5 m or 1 m per pixel, recent date recorded, source and licence recorded in the package metadata.

| Source | Resolution | Licence terms found | Fit for offline onboard use | Status |
|---|---|---|---|---|
| **Own drone footage and orthomosaic** (your flights) | set by your flight height (about 3-5 cm at 100 m with a 1-inch sensor; 0.5 m is easy) | you own it; no third-party licence | best for route-specific maps; the licence question is only your own | VERIFIED as an option (your own data); the map-building tool is what `scripts/footage_vps.py` tests |
| **Copernicus Sentinel-2** (ESA) | 10 m | Copernicus Sentinel data licence: free, full and open; attribution required; modified data must say "Contains modified Copernicus Sentinel data [year]"; redistribution allowed | licence fits, but 10 m per pixel is too coarse for VPS at our altitudes (needs 0.5-1 m) | VERIFIED licence (ecds.ecmwf.int, dataspace.copernicus.eu); resolution is too coarse |
| **Bhuvan / Bhoonidhi (ISRO-NRSC)**, LISS-III/IV, Cartosat | 5 m and coarser are "open" for Indian users; finer than 5 m is priced (NSIL) | older Bhuvan terms: limited, non-exclusive, non-transferable licence to view and use; NRSC disclaims commercial use; 2025 Bhoonidhi: finer data is priced through NSIL | Cartosat-class data at 0.5-1 m would be priced; the terms for offline onboard use are not clear | PARTIAL: licence text found, but the current Bhuvan terms page was not opened; ask NSIL (eodata@nsilindia.co.in) |
| **Survey of India topographic maps** | varies | 2021 DST geospatial guidelines (15 Feb 2021): Indian entities may acquire and produce geospatial data; licences and approvals removed for many uses; Survey of India access still requires following the Geospatial Data Guidelines; reuse or resale by licensees prohibited | the guidelines favour use within India, but "no resale" conflicts with shipping a package in a product; needs a review | PARTIAL (secondary summaries only) |
| **OpenStreetMap** | vector map; no imagery | ODbL (share-alike, attribution) | not imagery; no use for VPS raster | VERIFIED as OSM; not useful for VPS |
| **Google Earth / Google Maps imagery** | high | terms forbid offline caching and redistribution | not allowed for an onboard package | NOT CHECKED in detail; treat as NOT allowed |
| **Commercial very high resolution** (Airbus, Maxar, and Indian providers) | 0.3-0.5 m | licence per contract: offline, onboard and redistribution rights must be negotiated | the only route to 0.5 m satellite imagery with clear offline rights; needs a contract | NOT CHECKED (no search done); next step if needed |
| **Copernicus DEM** (30 m terrain) | 30 m | Copernicus DEM licence (free, attribution) | terrain only (for the rangefinder-free height estimate), not for matching | NOT CHECKED in detail |


## RECOMMENDED FIRST MAP SOURCE: own-drone orthomosaic of the test site (added 26 Nov 2026)

The operator's own mapping flight over the test site, processed into an orthomosaic, is the first choice: the licence question is only the operator's own, the resolution fits (a 60-100 m AGL flight with a 1-inch sensor gives 1-3 cm per pixel, much finer than the 0.5 m needed), and the date is known.

Tool: **OpenDroneMap (ODM)**. Licence VERIFIED (search result from the project's own FAQ and repository): AGPLv3. Using it internally to make a map is allowed; if the modified ODM is ever offered over a network, AGPLv3 requires its source. Hardware (official docs, VERIFIED): minimum 64-bit CPU (2010 or later), 20 GB disk, 4 GB RAM; recommended 16 GB RAM and 100 GB disk for a few hundred images. Docker is the simplest route on Linux and Windows. **ODM runs on a PC, not on the Jetson** (8 GB RAM and an arm64 CPU are too small for photogrammetry of a flight; not tested here). The Windows installer is a paid product; the Docker route is free.

Steps, mapping flight to map package:
1. **Plan the mapping flight** (operator, DGCA rules, visual line of sight): grid at a fixed height (for example 80-100 m AGL) with 70-80 % forward and 60-70 % side overlap; a fixed-focus camera with a known focal length and a short exposure (the OV9281 or any camera with a calibration). Record GPS for each image (EXIF or a log).
2. **Calibrate the camera** before the flight (chart procedure, docs/calibration_ov9281.md) so the orthomosaic geometry is correct.
3. **Process on a PC (Linux/Mac; Windows path in the ODM docs):** put the photos in `<project>/images/` (JPEG, TIFF or DNG), then `docker run -ti --rm -v /home/<user>/datasets:/datasets opendronemap/odm --project-path /datasets project`. Options go at the end (for example `--orthophoto-resolution 2`; full list at docs.opendronemap.org/arguments). Source: [ODM README](https://raw.githubusercontent.com/OpenDroneMap/ODM/master/README.md).
4. **Export** the orthomosaic (GeoTIFF, with its CRS and resolution in metres per pixel).
5. **Build the package:** reproject to the map projection used by `src/vnav_map.py`, cut into tiles, compute the search descriptors, and write metadata (source = own flight, date, GSD, checksum). `vnav_map.build_package` does the tiling and checksums.
6. **Check it:** run `scripts/footage_vps.py` on a short flight over the same site with its SRT log (the map must match the flight it was built from; the error against the logged GPS is the test).

Sources (search results): [OpenDroneMap FAQ](https://docs.opendronemap.org/faq), [ODM installation](https://docs.opendronemap.org/installation/), [ODM repository](https://github.com/OpenDroneMap/ODM), [ODM Docker Hub](https://hub.docker.com/r/opendronemap/odm).

## Recommendation for today
1. For the first real flights: build the map from your own footage (orthomosaic from the flight). The licence question disappears and the resolution fits. The tool in `scripts/footage_vps.py` is written for this.
2. For satellite imagery: the commercial route (contract with offline and onboard rights) is the only one that gives 0.5 m with clear terms. Start the contract conversation before the first test area is chosen.
3. Bhuvan/NRSC: email NSIL on the priced tier and offline rights before anything else.
4. Record the source, licence, date and checksum in the map package metadata (`vnav_map.build_package` already takes these fields).

Sources consulted (search results, not opened in full):
- Copernicus Sentinel data licence: https://ecds.ecmwf.int/licences/ec-sentinel
- Copernicus Data Space terms: https://dataspace.copernicus.eu/node/10
- Bhoonidhi brochure 2025: https://www.nrsc.gov.in/nrscnew/assets/pdf/brochures/Bhoonidhi_Brochure_2025.pdf
- Bhuvan user handbook: https://bhuvan-app1.nrsc.gov.in/2dresources/documents/1_Bhuvan_User_Handbook.pdf
- OSM wiki, government geospatial data: https://wiki.openstreetmap.org/wiki/Open_Geospatial_Data_from_Government_of_India
- DST final approved geospatial guidelines (2021): https://dst.gov.in/sites/default/files/Final Approved Guidelines on Geospatial Data.pdf
- Survey of India geospatial guidelines page: https://onlinemaps.surveyofindia.gov.in/GeospatialGuidelines.aspx
