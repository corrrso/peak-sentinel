# The rupture simulation, in plain English

A short, non-technical summary of how we model a CO2 pipeline rupture and what
the map shows. Enough to explain it to someone new.

## The calculation, step by step

1. **How fast the pipe empties.** A full break vents gas from both cut ends.
   The rate is limited by friction over kilometres of pipe, which throttles it
   far below what the open hole alone would allow. It peaks around 1,200 kg/s
   and drains the isolated section between two isolation valves in about
   40 minutes. The operating pressure and the isolation distances come from
   Peak Cluster's November 2026 map; the crater size and the emptying rate are
   our own estimates.

2. **How the cloud spreads.** We feed that release into
   [TWODEE-2.3](https://doi.org/10.1016/j.cageo.2007.12.017), a peer-reviewed
   model that treats the CO2 as a thin, heavy layer flowing downhill and
   downwind over the real terrain while mixing with air. It is a standard model
   for dense-gas dispersion.

3. **What we draw.** For each scenario we plot where the CO2 ever reached 4%,
   7% and 10% by volume. 4% is the NIOSH "immediately dangerous" level; 7% and
   10% are life-threatening and potentially fatal. The shaded area is the
   highest concentration each spot reached at any moment, not a snapshot of the
   cloud.

## The formula we had to fix

TWODEE-2.3 calculates the density of the gas and the surrounding air from one
temperature, using the ideal-gas rule: density equals the reference density
times 293 K divided by the temperature in Kelvin. That temperature must be the
**ambient** temperature, 10 C, so the air comes out at its real density. We had
been passing the cold release temperature (-49 C) by mistake, which made the
air unrealistically dense and shifted the footprints. We corrected it to 10 C
and re-ran every scenario.

## What to quote

Because the pressure (20-43 barg) and the crater size (20-200 m) are
assumptions, a single number is misleading. For Greasby in the worst weather,
the honest range is roughly 0.45 to 2.65 km2. Quote the range, not the
0.89 km2 base case.
