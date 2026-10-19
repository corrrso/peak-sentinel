# Satartia, Mississippi: the real-world reference case

**Source:** PHMSA Office of Pipeline Safety, Accident Investigation Division,
*Failure Investigation Report - Denbury Gulf Coast Pipelines, LLC - Pipeline
Rupture / Natural Force Damage*, 26 May 2022. Principal investigator Wesley
Mathews. Incident 22 February 2020, Satartia, Yazoo County, MS. WMS activity
ID 20-176125, milepost 6.6.

Retrieved from the Illinois Commerce Commission docket copy (P2023-0161,
filed as Sangamon County Exhibit 1.3), which carries a text layer. The PHMSA
site returns 403 to automated fetches. The North Dakota PSC copy (case
22-0391) is a 47 page scan comprising the same 15 page body plus appendices;
it was OCRed at 300 dpi with tesseract 5.5.3 to check the appendices for
crater dimensions. Appendices are: A map, B two National Response Center
reports, C the PHMSA form 7000.1 final report, D the Mears Group root cause
and metallurgical analysis.

## Measured facts

| Quantity | Value |
|---|---|
| Pipe | 24 in OD (610 mm), 0.469 in wall (11.9 mm), API 5L X80 |
| Bore | 586 mm |
| Pressure at failure | 1,400 psig = 96.5 barg |
| Phase | Supercritical (above the 1,070 psig needed to stay supercritical) |
| Valve spacing | 9.55 miles = 15.4 km between Tinsley and Satartia MLBVs |
| Released | 31,405 barrels = 4,993 m3, roughly 4,000 to 5,000 t |
| Cause | Landslide after heavy rain, axial strain, full circumferential girth weld failure |
| Crater depth | 40 ft (12.2 m) downstream side, about 4 ft (1.2 m) upstream |
| Isolation | Ruptured 7:06 pm, shut down by 7:15 pm, 9 minutes (540 s) |
| Release fully secured | 23:08, about 4 hours after rupture |
| Release duration | 4 hours (stated on the NRC report) |
| Leak verified on site | 20:46, 100 minutes after the 19:07 pressure drop |
| Cloud reach | About 1 mile (1.6 km) to Satartia, over a hill crest |
| Evacuation radius | 0.25 miles (400 m), 200 people |
| Consequences | 45 sent to hospital, 2 still admitted two days later, no fatalities |
| Cost | $3,947,009 |

PHMSA notes the reported release volume "likely exceeded this amount due to a
valve operation error", so 4,000 to 5,000 t is a floor. The NRC report filed
during the response gives the lower interim figure of 21,873 barrels; 31,405
barrels is the final November 2020 number.

**Crater width and plan area are not stated anywhere in the report, including
all four appendices.** Only depth is given. The Mears appendix is metallurgy
and root cause only, with no site geometry. Do not infer a diameter from the
depth figures.

## Why it is not a like-for-like comparison

Satartia was a **dense phase** line at 96.5 barg. Peak Cluster's onshore
pipeline is stated to be **gas phase** (Scoping Report 3.2.67), which this
project models at 35 barg. Dense-phase CO2 is roughly ten times denser than
our 92 kg/m3, so Satartia released four to five times more mass from a
*smaller* bore. Absolute footprints do not transfer.

## What does transfer

1. **The pipeline self-excavates a crater.** The report is explicit: "The
   pipeline self-excavated due to the discharge of CO2." Crater formation is
   an observed fact, not a modelling convenience.
2. **The crater is deep and asymmetric**, 12.2 m against 1.2 m. Our source
   term is a flat 20 m patch, which matches neither the depth nor the
   asymmetry.
3. **The gas pooled in the crater first**, then overtopped the hill crest and
   drained into the valley. This is exactly the dense-gas behaviour TWODEE
   models well, and it supports the terrain-drainage results.
4. **Terrain dominated the outcome.** "Atmospheric conditions and unique
   topographical features of the accident site significantly delayed
   dissipation." Also relevant: winds were light, the worst case for dense gas,
   consistent with this project's F2 case being the more severe.
5. **Release continues long after valve closure.** Isolation took 9 minutes but
   venting ran for several hours. Our 930 s valve closure assumption governs
   only the feed, not the tail of the blowdown.
6. **Harm occurred at about 1.6 km** with 45 hospitalisations from a village of
   roughly 50 residents plus passing motorists. Our Greasby runs put the 4%
   contour well beyond that distance into far denser population.

## Blowdown duration: the phase confound, quantified

The comparison against Satartia's four hours is confounded by phase, more so
than "the pressure was higher" suggests. At 96.5 barg and 10 C, CO2 is
supercritical at 918 kg/m3. Our gas-phase line at 35 barg is 91.8 kg/m3,
exactly ten times lighter. Satartia released 4,000 to 5,000 t from a smaller
pipe (586 mm bore against our 864 mm) because dense phase packs ten times more
mass per metre. Dense-phase blowdown is also throttled by two-phase flashing,
solid CO2 formation, and the latent heat of sublimation, so its release rate
is limited by how fast heat flows out of the soil and pipe wall. A gas-phase
line has none of that and drains in minutes to tens of minutes, not hours.

The friction-limited source term gives a defensible answer on its own terms.
Inventory is 861 t plus 88 t of feed before valves close. The rarefaction wave
travels at the CO2 sound speed (223 m/s at 35 barg), transits the 8 km
half-segment in about 36 s, and settles the whole segment into friction-limited
flow after roughly a minute. The rate starts at 1,036 kg/s and decays; the
average over the event is a few hundred kg/s, so the segment vents in roughly
30 to 40 minutes. The model's t_95 is 2,340 s (39 min), right on that estimate.

| By | Released | Share of available |
|---|---|---|
| 60 s | 61 t | 6% |
| 10 min | 475 t | 50% |
| 30 min | 855 t | 90% |
| 39 min | 904 t | 95% |

The two remaining omissions pull in opposite directions and are second order.
No decompression wave means the first minute is modelled slower than reality:
the gas at the break initially escapes at near-orifice rates, so the early
peak is understated. A fixed -49 C release temperature makes the late tail
denser than it really is, because gas released from lower pressure has
expanded less and re-warmed from the soil, so late slumping is overstated. The
duration itself is defensible, and Satartia cannot overturn it once phase is
accounted for.

Question for the pipeline engineer: for a 36-inch gas-phase segment at 20 to
43 barg with about 16 km between block valves, what blowdown duration and peak
rate would you expect, and is a quasi-steady isothermal Fanno-flow treatment
adequate for a screening hazard footprint given the rarefaction transient is
only about one minute against a roughly 40-minute release?

## The finding that matters most for consultation

Denbury's own dispersion model "did not contemplate a release that could
affect the Village of Satartia." The operator underestimated the affected
area, and PHMSA cited it as a contributing factor. That is a direct precedent
for challenging Peak Cluster's hazard modelling, and it does not depend on any
number this project computes.

## Open question this does not answer

Crater plan dimensions, the input needed to size the TWODEE source patch (see
the source-term issue in `rupture-simulation-status.md`). Depth alone does not
constrain it, and the figure is absent from the report and all four
appendices, which have been checked by OCR.

### What the crater size actually changes, and what it cannot

The source file is an area source with `KG_M2_SEC` units, so mass is conserved
whatever the patch size. The only thing the patch size sets is the upward
injection velocity: `rate / (rho * patch^2)`. A 20 m patch gives about 1 m/s at
the friction peak, a 100 m patch about 0.04 m/s, a 5 m patch about 17 m/s.

A crater sweep under the corrected friction model shows the size matters a
lot, and the 20 m assumption is the small end of it: 20 m gives a 4% footprint
of 0.89 km², while 50 to 200 m give 2.04 to 2.65 km². Because a real rupture
crater is unlikely to be as small as 20 m, the committed footprints are best
read as the low end of the crater-size range. See
`rupture-simulation-status.md` for the full sweep.

What a patch size cannot represent is what the crater actually does. The
Satartia crater was 12.2 m deep on one side and 1.2 m on the other, and the gas
pooled in it before overtopping. A flat area source models none of that: the
depth, the asymmetry, the pooling, or the verticalisation of the jet. That is
a near-field effect outside TWODEE's capability, and no patch-size slider
captures it. The variable worth sweeping in the UI is operating pressure,
because it changes inventory by roughly three times; that is already exposed
as the p20 and p43 variants.

Remaining routes, in rough order of cost:

- Photogrammetry from the published aerial drone photograph (Figure 2), scaled
  against the known width of HWY 433. Gives an approximate plan extent from a
  primary source.
- The Mississippi Emergency Management Agency, credited for the drone imagery,
  may hold unpublished site survey data.
- The NTSB was notified (appendix B) but no NTSB investigation is referenced.
- Peer-reviewed reconstructions of Satartia have been published since 2022 and
  may have derived crater geometry independently. Not yet searched.
