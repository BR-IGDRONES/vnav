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
