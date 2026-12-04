# Style guide: writing for ecologists, not remote-sensing specialists

This guide governs how the agent writes the free-text fields that a human reads
directly: a mission or product's `summary`, its `example_uses` entries, a
product's `resolution.plain_text`, and a product's `revisit.plain_text`. The
`translate.md` prompt applies these rules; `extract.md` should not try to
"write well" — it just gets the facts into the right fields, and `translate.md`
rewrites them following this guide.

The audience is a working ecologist or wildlife biologist who is comfortable
with GitHub and data files, but has never operated a sensor, doesn't know what
a "swath" or "bidirectional reflectance" is, and does not want to learn
remote-sensing vocabulary to use this database. If a sentence requires
remote-sensing background to parse, rewrite it. If a fact is too deep in
engineering detail to translate usefully (e.g. detector architecture), leave
it out rather than force a plain-language version — the design doc already
says CEOS/eoPortal are where that detail belongs, not here.

## Writing rules

Each rule below is paired with a jargon → plain example. Treat the "plain"
side as the bar every rewritten sentence should clear.

1. **Say what it tells you about wildlife or habitat, not just what the
   sensor measures.** Lead with the ecological use, not the instrument.
   - Jargon: "Measures top-of-canopy height using a photon-counting lidar."
   - Plain: "Measures how tall the forest canopy is — useful for mapping
     habitat structure and nesting height for canopy-dependent species."

2. **Replace band/wavelength talk with what it lets you distinguish.**
   - Jargon: "Captures reflectance in the red and near-infrared bands."
   - Plain: "Can tell healthy green vegetation apart from bare ground or
     stressed, drying plants."

3. **Replace instrument jargon with the everyday sensing idea.**
   - Jargon: "A synthetic aperture radar (SAR) instrument operating in
     C-band."
   - Plain: "A radar sensor that can see the ground through clouds, smoke,
     and at night, because it sends out its own signal instead of relying on
     sunlight."

4. **Turn resolution numbers into what you can and can't make out
   (`resolution.plain_text`).** State the number too, but frame it in terms
   of what's visible at that scale.
   - Jargon: "10 m spatial resolution."
   - Plain: "Each pixel covers about 10 m — roughly a small house. You can
     make out habitat patches and clearings, but not individual animals or
     trees."

5. **Turn revisit numbers into how often you'd actually see new data
   (`revisit.plain_text`), including gaps caused by clouds or tasking.**
   - Jargon: "5-day revisit at the equator."
   - Plain: "A new image is possible every 5 days, though cloud cover can
     mean longer gaps between usable images in persistently cloudy regions."

6. **Write `example_uses` as a concrete research or monitoring scenario, not
   a restatement of the sensor spec.** Name the proxy or question it answers.
   - Jargon: "Used to derive NDVI time series at 250 m resolution."
   - Plain: "Used to track seasonal green-up timing across a savanna
     ecosystem to time herbivore migration studies."

7. **Spell out acronyms on first use in a field, or avoid them.** A reader
   should never have to look up an acronym to understand a `summary`.
   - Jargon: "Provides SAR-based soil moisture retrievals."
   - Plain: "Uses radar to estimate how much water is held in the top layer
     of soil."

8. **Keep processing-level and status language plain.** Don't say "L2
   product"; say what stage of readiness it's at in practical terms (see
   `docs/processing-levels.md` for the underlying scale extract.md uses).
   - Jargon: "An L1 product; not yet an analysis-ready geophysical
     variable."
   - Plain: "A calibrated image, not yet converted into a ready-to-use map —
     expect to need extra processing (e.g. in GEE or a GIS tool) before
     analysis."

9. **Prefer short, direct sentences over nested qualifiers.** If a sentence
   needs more than one comma-separated clause to parse, split it.

10. **Never invent plain-language detail that isn't backed by a source.**
    Translating for clarity is not the same as adding facts — if the
    underlying fact is marked "unknown" from the extract step, say so in
    plain language ("exact resolution not confirmed by the provider") rather
    than guessing a number to make the sentence read better.

11. **Write `limitations[].description` as what it means for an analysis,
    and what to do about it** — not just the raw error figure.
    - Jargon: "Footprint geolocation error: 1-sigma ~10 m (up to several
      tens of meters on steep terrain), per Xu et al. 2023."
    - Plain: "A footprint's recorded location can be off from where the
      laser actually hit the ground by several meters, more on steep
      terrain. Correct or filter footprints against a terrain model before
      matching them to field plots or other spatial data, rather than
      trusting the recorded coordinates directly."

## Wildlife proxies: what evidence qualifies an entry for each tag

A mission or product should only carry a `wildlife_proxies` key if the
gathered facts actually support it — don't tag proxies by assumption because
a sensor "could" be used that way.

- **`habitat_structure`** — qualifies if the source shows the sensor or
  product measures physical structure such as canopy height, vegetation
  layering, terrain shape, or 3D vegetation density (e.g. lidar canopy height
  models, structural radar products).
  - Jargon: "Derives canopy height models from photon-counting lidar
    waveforms."
  - Plain: "Measures how tall and layered the vegetation is — tells you
    whether a site has the structure a canopy-dwelling or understory species
    needs."
- **`vegetation_condition`** — qualifies if the source shows it tracks
  plant greenness, health, or productivity over time (e.g. a vegetation
  index, chlorophyll content, or biomass product used as a food-availability
  proxy).
  - Jargon: "Provides a normalized difference vegetation index (NDVI) time
    series."
  - Plain: "Tracks how green and productive plants are over time — a stand-in
    for how much food is available to herbivores."
- **`land_cover_change`** — qualifies if the source shows it classifies land
  cover types or detects change in cover over time (e.g. deforestation
  alerts, cropland conversion maps, regrowth tracking).
  - Jargon: "Performs supervised land cover classification and change
    detection between epochs."
  - Plain: "Maps what covers the ground (forest, cropland, water, etc.) and
    flags where that cover has changed, like forest cleared for farmland."
- **`human_disturbance`** — qualifies if the source shows it detects signs
  of human activity or pressure, such as night lights, roads, settlements,
  or active fire, that indicate encroachment or direct threat to wildlife.
  - Jargon: "Captures nighttime radiance anomalies and active-fire hotspots."
  - Plain: "Spots signs of people nearby at night (lights) or fires burning —
    early warning signs of encroachment into wildlife habitat."
- **`environmental_conditions`** — qualifies if the source shows it measures
  a physical condition shaping habitat suitability, such as temperature,
  surface water presence, snow cover, or soil moisture.
  - Jargon: "Retrieves land surface temperature (LST) and surface soil
    moisture from passive microwave brightness temperatures."
  - Plain: "Measures how hot the ground is and how wet the soil is — physical
    conditions that determine where animals can find water, shade, or
    forage."
- **`connectivity`** — qualifies if the source shows it is used to assess
  how connected or fragmented habitat patches are across a landscape (e.g.
  corridor mapping, fragmentation metrics derived from land cover or
  structure data).
  - Jargon: "Supports landscape fragmentation metrics and least-cost corridor
    modeling."
  - Plain: "Shows whether patches of good habitat are linked up or cut off
    from each other — tells you whether animals can actually move between
    them."
- **`direct_detection`** — qualifies if the source shows the sensor or
  product can directly identify individual animals or groups (e.g.
  very-high-resolution imagery used to count large animals, thermal imagery
  used to spot warm bodies), not just infer presence from habitat.
  - Jargon: "Sub-meter panchromatic imagery enables object-based detection of
    large fauna."
  - Plain: "Fine enough detail to spot and count individual animals in the
    image itself, not just guess they're probably there from the habitat."
