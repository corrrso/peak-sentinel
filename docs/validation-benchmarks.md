# Validation benchmarks for the rupture dispersion stage

The dispersion stage runs TWODEE-2.3, a shallow-layer dense-gas model, driven by
a gaseous-phase CO2 blowdown source term (35 barg, about 864 mm bore, about 16 km
segment). This note surveys published datasets that could benchmark or validate
that dispersion stage, and states for each whether it is usable and what would
need to be supplied. It complements `satartia-reference-case.md`, which covers a
real-world dense-phase incident rather than a quantitative dispersion dataset.

## 2024 full-scale CO2 pipeline burst test

The paper is Wang, Li, Feng, Liu and Lu, "Consequence of high-pressure CO2
pipeline failure: Full-scale burst test and numerical simulation", Journal of
Loss Prevention in the Process Industries 92, 105489 (2024),
[10.1016/j.jlp.2024.105489](https://doi.org/10.1016/j.jlp.2024.105489). It is
open access under CC BY but hosted on ScienceDirect, which blocks automated
full-text retrieval, so the details below come from the Crossref and OpenAlex
metadata and the published abstract rather than the full text.

The experiment was a full-scale burst of a buried high-pressure CO2 pipeline
test section. The setup was an 82.7 m buried test section of 324 mm diameter,
connected at both ends to 60 m reservoirs, with the rupture initiated at
mid-section by an explosive charge. The authors measured transient downwind CO2
concentrations and temperatures during the release, then validated a
computational fluid dynamics model against those measurements and used it to
predict consequence distances.

The abstract does not state the initial pressure, the phase, or the release
mass, and I could not retrieve the paywalled full text to recover them. The
framing (high-pressure rupture, buried test section, references to dense-phase
rupture studies by Wareing and by the COSHER project) places the test in the
dense-phase or supercritical regime rather than gaseous. A closely related
Chinese-language account of what is described as China's first domestic
full-scale CO2 pipeline burst test, conducted on 15 May 2023, appears in Oil &
Gas Storage and Transportation 2024(5),
[10.6047/j.issn.1000-8241.2024.05.002](https://doi.org/10.6047/j.issn.1000-8241.2024.05.002),
and is likely the same experiment. Because the concentration-versus-distance
tables live in the paywalled full text, I cannot quote specific measured values
here.

**Verdict.** Not usable as a direct benchmark for the gaseous-phase stage: it is
a dense-phase release from a 324 mm bore, and the specific measured
concentration numbers are paywalled, so it would be useful only as a CFD
cross-reference once the full text and a phase-matched case are obtained.

## Thorney Island dense-gas field trials

The Health and Safety Executive ran the heavy gas dispersion trials at Thorney
Island in 1982 to 1984. The final report is McQuaid and Roebuck, "Large Scale
Field Trials on Dense Vapour Dispersion" (HSE, 1985), available as a scanned PDF
from an HSE-report archive at
[thorney-island-final-report-by-mcquaid-and-roebuck-1985.pdf](https://admlc.com/wp-content/uploads/2019/05/thorney-island-final-report-by-mcquaid-and-roebuck-1985.pdf).
A peer-reviewed account of the design appeared in a special issue of the Journal
of Hazardous Materials (volume 11, 1985), starting with McQuaid, "Objectives and
design of the phase I heavy gas dispersion trials",
[10.1016/0304-3894(85)85031-7](https://doi.org/10.1016/0304-3894(85)85031-7).

The trials released a fixed 2000 m3 volume of a dense gas mixture near
instantaneously. The gas was a mixture of refrigerant 12 (dichlorodifluoromethane)
and nitrogen, with a target relative density of about 2.0 that varied per trial
(for example, trial 006 used a relative density of 1.64). The container was a
twelve-sided cylinder 14 m across and 14 m high, filled to 13 m, and collapsed
quickly so the cloud slumped and spread as a gravity current; a few phase I
trials used a 16.8 m by 9 m container at a relative density of 4.2. Phase II
added fences, screens and a building, and a later series used continuous
releases.

What was measured is concentration, not just extent. Gas sensors on a mast array
recorded released-gas concentration from 0.4 m up to 10 m height at downwind
distances from about 50 m to about 750 m, calibrated against refrigerant-12 and
nitrogen mixtures over a 0.1% to 100% by volume range, with fast-response
sensors sampling at 20 Hz. Each trial has a dedicated data report carrying the
per-sensor concentration time series and the meteorology; the trial 006 report,
for instance, is at
[heavy-gas-dispersion-trials-thorney-island-1982-3-data-for-trial-006-1.pdf](https://admlc.com/wp-content/uploads/2019/05/heavy-gas-dispersion-trials-thorney-island-1982-3-data-for-trial-006-1.pdf).

A TWODEE run can be benchmarked against these trials without any commercial
code, because TWODEE itself was validated against Thorney Island in its own
publication series: Hankin and Britter, "TWODEE: the Health and Safety
Laboratory's shallow layer model for heavy gas dispersion. Part 3: Experimental
validation (Thorney Island)", Journal of Hazardous Materials 66, 239-261 (1999),
[10.1016/S0304-3894(98)00270-2](https://doi.org/10.1016/S0304-3894(98)00270-2),
with the mathematical basis in
[Part 1](https://doi.org/10.1016/S0304-3894(98)00269-6). The open-source
TWODEE-2 successor this project runs is described in Folch, Costa and Hankin,
"twodee-2: A shallow layer model for dense gas dispersion on complex topography",
Computers & Geosciences 35, 667-674 (2009),
[10.1016/j.cageo.2007.12.017](https://doi.org/10.1016/j.cageo.2007.12.017).

The obstacle is the data, not the geometry. The release geometry is documented
in full and easy to reproduce (an instantaneous 2000 m3 cloud at about twice air
density on a flat site), and the model accepts that directly as an initial
condition. The concentration time series, however, exist only as scanned PDFs
that must be digitised, or through a compiled model-evaluation database
assembled by Hanna and co-workers that is distributed on request rather than as
a public download. A second, separate limitation is that Thorney Island is an
instantaneous dense-cloud release, whereas the Greasby and Arrowe Park scenarios
are sustained momentum-jet blowdowns, so the trials exercise the dispersion
solver and terrain handling but not the blowdown source term.

**Verdict.** Usable, and the most natural benchmark for a shallow-layer model,
but it is blocked by obtaining clean digital concentration time series; the
release geometry is not the problem, and it validates dispersion physics rather
than the blowdown source.

## Other datasets a small project can use

The COOLTRANS line of work by Wareing and co-authors validates a computational
CO2 dispersion model against large-scale pipeline release data: "Validation of a
model of gas and dense phase CO2 jet releases for carbon capture and storage
application" (IJGGC 20, 254, 2014,
[10.1016/j.ijggc.2013.11.012](https://doi.org/10.1016/j.ijggc.2013.11.012)),
"Modelling ruptures of buried high pressure dense phase CO2 pipelines in CCS
applications Part I. Validation" (IJGGC 42, 701, 2015,
[10.1016/j.ijggc.2015.01.020](https://doi.org/10.1016/j.ijggc.2015.01.020)) and
"Part II. A full-scale rupture"
([10.1016/j.ijggc.2015.08.020](https://doi.org/10.1016/j.ijggc.2015.08.020)).
The underlying experimental data come from the COSHER joint industry project,
reported in Ahmad et al., "COSHER joint industry project: large scale pipeline
rupture tests to study CO2 release and dispersion" (IJGGC 37, 340, 2015,
[10.1016/j.ijggc.2015.04.001](https://doi.org/10.1016/j.ijggc.2015.04.001)).
These datasets are dense-phase ruptures and the papers sit behind a paywall, so
they are not a free gaseous-phase benchmark, although the COOLTRANS source code
itself was released openly.

Two further dense-gas field datasets are free and citable. The 1995 Kit Fox
trials released CO2 as the dense tracer across an enhanced-roughness array and
are a standard dense-gas model evaluation case (Hanna et al., "Use of the Kit
Fox field data to analyze dense gas dispersion modeling issues", Atmospheric
Environment 35, 2231, 2001,
[10.1016/S1352-2310(00)00481-7](https://doi.org/10.1016/S1352-2310(00)00481-7)).
TWODEE's own published Thorney Island validation, cited above, is the direct
free check that the code reproduces the behaviour its authors demonstrated.

**Verdict.** The realistic free options are TWODEE's own published Thorney
Island validation and, secondarily, Kit Fox; COOLTRANS and COSHER are dense-phase
and paywalled, so they offer a source of methodology rather than a drop-in
gaseous-phase benchmark.
