# Glossary

Plain-language definitions of remote sensing terms used in this database, written for ecologists and wildlife biologists who are not remote sensing specialists. Mission and product entries link to these terms by key name (for example, a `sensor_types` value of `lidar` links to the [Lidar](#lidar) entry below).

Terms are grouped into sensor types (matching the `sensor_types` list in `schema/vocab.yaml`) and other general terms.

## Sensor types

### Multispectral

A camera-like sensor that records a handful of separate color bands, including ones humans can't see such as near-infrared. A handful of bands is usually enough to tell vegetation, water, bare ground, and built-up areas apart.

### Hyperspectral

A sensor that records hundreds of narrow color bands instead of a handful. The extra detail can distinguish plant species, stress, and chemistry that a multispectral sensor would blur together.

### Thermal

A sensor that measures heat radiating from the land or water surface, rather than reflected sunlight. It is used for surface temperature maps and, in some cases, for spotting warm-bodied animals against a cooler background at night.

### Radar

A sensor that sends out its own radio-wave pulses and measures what bounces back, instead of relying on sunlight. Because it supplies its own signal, radar can see through clouds and in the dark, and it is sensitive to surface roughness, moisture, and structure (such as flooded vegetation or forest canopy).

### Lidar

A sensor that fires laser pulses at the ground and precisely times how long they take to bounce back, which gives very accurate height measurements. Lidar is widely used to map canopy height, forest structure, and fine-scale terrain in 3D.

### RGB camera (ordinary camera)

A standard color camera that records red, green, and blue light the same way the human eye does. RGB cameras are common on drones and provide high-detail imagery, but unlike multispectral sensors they cannot see near-infrared or other non-visible light.

### Passive microwave

A sensor that detects natural microwave energy given off by the Earth's surface, rather than sunlight or a signal it sends itself. Passive microwave sensors see through clouds and are especially useful for soil moisture, sea ice, and snow, though typically at coarser resolution than optical sensors.

## Other terms

### Revisit time

How often a sensor comes back to image the same spot on Earth, such as "every 5 days." A shorter revisit time means you can track change (like vegetation growth or flooding) more frequently, but it is often a trade-off with finer spatial resolution.

### Swath

The width of the strip of ground a sensor images in a single pass. A wide swath covers more area per orbit (good for large-scale, frequent coverage) but usually at coarser resolution than a narrow-swath sensor.

### Orthomosaic

A single, seamless image created by stitching together many overlapping photos (often from a drone) and correcting them so that every part of the image is accurately positioned on the ground, as if looking straight down. Orthomosaics can be measured and compared like a map, unlike raw, uncorrected photos.

### Spatial resolution

The size of the smallest feature a sensor can distinguish on the ground, usually given as the length of one side of a pixel (for example, 10 m resolution means each pixel represents a 10 x 10 m area). Finer (smaller-number) resolution shows more detail but typically covers less area per image and may be captured less often.

### Processing level

A label (L0 through L4 in the NASA-style scheme used by this database) describing how much a dataset has been processed from the sensor's raw signal toward a ready-to-use product. See `docs/processing-levels.md` for the full explanation and the mapping from other agencies' labels.

### Coverage type

How a source images the Earth: globally and systematically, over a defined region only, only when specifically requested ("tasking"), or only during specific field campaigns.

### Ready-to-use product

A finished, analysis-ready map or dataset that an ecologist can load directly (for example, in GIS software) without further specialist processing, as opposed to raw or intermediate data that still needs calibration, correction, or derivation work.
