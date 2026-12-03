# Processing levels

Remote sensing data goes through several stages of processing before it is ready to use: from the raw signal the instrument recorded, to a finished map an ecologist can load directly. Different agencies and companies use different names for these stages. To make sources comparable, every product in this database is given a **normalized level** using the NASA-style L0–L4 scale below, recorded next to the provider's own original label.

If a provider's label isn't in the mapping table, use your judgement to assign the closest NASA-equivalent level, or record `NA` ("not applicable") if the concept doesn't apply (for example, some derived map products don't correspond to a specific instrument processing stage).

## The L0–L4 scale, in plain language

| Level | Plain meaning |
|-------|---------------|
| **L0** | Raw instrument data, unprocessed. The sensor's raw output as recorded, with no corrections applied — not usable directly by an ecologist. |
| **L1** | Calibrated and geolocated. The raw signal has been converted to physical units (like radiance) and placed accurately on the Earth's surface, but it is not yet converted into an environmental variable. |
| **L2** | Derived geophysical variable, at the sensor's original resolution and sampling. The data has been converted into something meaningful on the ground (like surface reflectance, temperature, or vegetation index), still in the sensor's native pixel grid and swath pattern. |
| **L3** | Mapped onto a uniform grid, often composited over time. The variable from L2 has been resampled onto a standard map grid and often combined across multiple passes (for example, a cloud-free monthly composite), making it easier to use directly in GIS tools. |
| **L4** | Model output, or other sources combined with L1–L3 data. The product blends data with a model or with other datasets (for example, combining two sensors, or filling gaps with a model) to produce a more complete or derived result than any one source alone provides. |

## Mapping common provider labels to normalized levels

When extracting a product's processing level, look up its provider-given label here first. If it isn't listed, use the table above to judge the closest fit.

| Provider label | Normalized level |
|----------------|-------------------|
| ESA Level-1C (L1C) | L1 |
| ESA Level-2A (L2A) | L2 |
| Planet "Basic" / orthorectified ("ortho") scene | L1 |
| Planet "Surface Reflectance" | L2 |
| Planet "Analysis Ready" (data / PlanetScope ARD) | L3 |
| NEON Level 1 (L1) data product | L1 |
| NEON Level 3 (L3) data product | L3 |
| Drone orthomosaic | L3 |
| No processing-level concept applies ("not applicable") | NA |

**Example:** a product labeled by its provider as "Sentinel-2 Level-2A" should be recorded with `provider_level_label: "Level-2A"` and `normalized_level: "L2"`, since ESA's L2A (surface reflectance, still in the sensor's native tiling) corresponds to NASA's L2 definition above.
