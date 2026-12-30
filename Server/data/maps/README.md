# Built-in star maps

- `frontier.json`: The Frontier, the standard map. Made up by the map generator (`Client/src/lib/maps/mapgen.ts`: 54 stars, 4 players, seed `sun-barons-52459`), with star names given afterwards.
- `real-*.json`: twelve maps of real stars, made by `Server/tools/real_maps.mts` (run `node Server/tools/real_maps.mts` from the repository root to rebuild them).

| Size | Players | Stars | Maps |
|---|---|---|---|
| small | 4 | 55 | Sol's Neighbourhood, The Hyades, The Pleiades |
| medium | 6 | 100 | The Beehive, The Alpha Persei Cluster, Orion's Belt and Sword |
| large | 8 | 170 | Forty Light-Years, Antares and Rho Ophiuchi, Omega Centauri |
| very large | 10 | 260 | The Orion Arm, 47 Tucanae, The Large Magellanic Cloud |

## Credits and licence of the real-star maps

The `real-*.json` files are derived from these catalogues and are shared under the same terms,
[Creative Commons Attribution-ShareAlike 4.0](https://creativecommons.org/licenses/by-sa/4.0/):

- **HYG database v4.1**, by David Nash (astronexus), <https://github.com/astronexus/HYG-Database>, CC BY-SA 4.0.
  Used for the nearby stars, the Hyades, the Orion Arm, and the names and types of bright stars in every real map.
- **ESA Gaia DR3**: this work has made use of data from the European Space Agency (ESA) mission Gaia
  (<https://www.cosmos.esa.int/gaia>), processed by the Gaia Data Processing and Analysis Consortium (DPAC,
  <https://www.cosmos.esa.int/web/gaia/dpac/consortium>). Gaia data are licensed CC BY-SA 3.0 IGO.
  Used for the Pleiades, the Beehive, Alpha Persei, Orion, Upper Scorpius, Omega Centauri, 47 Tucanae and the
  Large Magellanic Cloud.

What was changed from the catalogues: the stars were flattened to two dimensions (seen from above the Milky Way's
plane, or as seen in the sky for distant groups) and scaled so neighbours are as far apart as on The Frontier;
stars closer than 1 unit to a brighter one, and stragglers out of command range, were left out; types were reduced
to B, F, G, K and M (O and A count as B; for Gaia stars the type is estimated from colour); white dwarfs and brown
dwarfs were left out; stars without a catalogue name were numbered by brightness ("Ori 12"). Entry points, home
stars (a nearby star made type G where no real G star is close), the guarded star and the clouds are game additions;
each map's description says whether its clouds sit where real nebulae are or are made up.
