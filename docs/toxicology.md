# CO2 toxicological basis for the rupture contours

The rupture map draws three concentration contours, 4%, 7% and 10% CO2 by
volume at 1.5 m. This page records the primary sources behind those thresholds
and the toxic-load values that justify them.

## The thresholds

- **4% (40,000 ppm)** is the NIOSH Immediately Dangerous to Life or Health
  (IDLH) value. Above this, a person cannot escape without a respirator within
  30 minutes. Source: [NIOSH Pocket Guide, carbon dioxide](https://www.cdc.gov/niosh/npg/npgd0103.html).
- **7%** is the band where impairment becomes serious within minutes:
  headache, dizziness, breathlessness and loss of judgement. It sits below the
  onset of unconsciousness.
- **10%** is the onset of unconsciousness and suffocation; sustained exposure
  is potentially fatal. This is the band where the Satartia report describes
  stalled engines and hospitalisations.

NIOSH exposure limits for context: the recommended and permissible 8-hour
limits are 5,000 ppm (0.5%), and the 15-minute short-term limit is 30,000 ppm
(3%). The rupture contours are all well above these, which is why they use the
IDLH and effect thresholds rather than occupational limits.

## The dangerous toxic load (HSE SLOT and SLOD)

For land-use planning the UK Health and Safety Executive characterises a toxic
gas by its dangerous toxic load, `C^n x t` with C in ppm and t in minutes. For
CO2 the exponent n is 8:

- **SLOT** (Specified Level of Toxicity, significant harm to most people) =
  1.5 x 10^40 ppm^8.min.
- **SLOD** (Significant Likelihood of Death, roughly 50% lethality) =
  1.5 x 10^41 ppm^8.min.

These appear in the HSE dangerous-toxic-load methodology and are quoted in
pipeline industry documents such as
[PHMSA's design and welding requirements](https://primis.phmsa.dot.gov/rd/FileGet/22401/DEVELOPING_DESIGN_AND_WELDING_REQUIREMENTS_-_PUBLIC.pdf).

The high exponent is what makes CO2 behave as an asphyxiant rather than a
classic toxic gas: the load is dominated by concentration, so low
concentrations are almost harmless for long periods and only high
concentrations matter quickly. In minutes to reach SLOT:

| Concentration | Time to SLOT | Time to SLOD |
|---|---|---|
| 4% (40,000 ppm) | about 38 h | about 16 days |
| 7% (70,000 ppm) | about 26 min | about 4.4 h |
| 10% (100,000 ppm) | about 1.5 min | about 15 min |

This table is the quantitative reason for the chosen contours. 4% is
immediately dangerous but only slowly harmful, while 7% and 10% cross the
harm thresholds within minutes. Presenting 4%, 7% and 10% together shows the
step from "evacuate" through "serious harm" to "life-threatening".

## Two points that need care

- **Physiological effect tables vary by author.** The 4%/7%/10% bands are
  consistent across the NIOSH, HSE and CO2-pipeline literature, but the exact
  wording of effects at each band differs between sources. The tooltip on the
  map keeps to "immediately dangerous", "impairment within minutes" and "loss
  of consciousness", which are the effects every source agrees on.
- **Vehicle engine stalling is not yet sourced to a concentration.** The
  Satartia report records stalled engines and 45 hospitalisations but attaches
  no CO2 concentration to the stalling. Engines stall because CO2 displaces
  oxygen in the intake air, not because of CO2 toxicity, so the concentration
  at which it happens depends on the engine. Do not quote a stalling figure
  until one is found in a primary source.
