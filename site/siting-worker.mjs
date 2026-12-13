// HiGHS runs inside this worker so a solve leaves the map responsive.
const HIGHS_URL = "https://cdn.jsdelivr.net/npm/highs@1.16.0/build/highs.mjs";
const EARTH_MILES = 3958.7613;
const radians = degrees => degrees * Math.PI / 180;

function sitesWithinRadius(demand, sites, radius) {
  const cutoff = Math.sin(Math.min(radius / EARTH_MILES, Math.PI) / 2) ** 2;
  const coordinates = sites.map(site => [radians(site.lat), radians(site.lon)]);
  return demand.map(zip => {
    const lat = radians(zip.lat), lon = radians(zip.lon);
    const nearby = [];
    coordinates.forEach(([siteLat, siteLon], index) => {
      const haversine = Math.sin((lat - siteLat) / 2) ** 2
        + Math.cos(lat) * Math.cos(siteLat) * Math.sin((lon - siteLon) / 2) ** 2;
      if (haversine <= cutoff) nearby.push(index);
    });
    return nearby;
  });
}

function coveringModel(demand, nearby, nSites, budget) {
  const sites = Array.from({length:nSites}, (_, i) => "s" + i);
  const covered = demand.flatMap((zip, i) => zip.predicted > 0 && nearby[i].length ? [i] : []);
  if (!covered.length) return null;
  const weights = covered.map(i => demand[i].predicted.toFixed(12) + " z" + i);
  const limits = covered.map(i => " cover" + i + ": z" + i + " - "
    + nearby[i].map(j => sites[j]).join(" - ") + " <= 0");
  return ["Maximize", " value: " + weights.join(" + "), "Subject To",
    " budget: " + sites.join(" + ") + " <= " + budget, ...limits,
    "Binary", ...sites, ...covered.map(i => "z" + i), "End"].join("\n");
}

function summarize(demand, nearby, sites, selected) {
  const ids = new Set(selected);
  const covered = demand.map((_, i) => nearby[i].some(site => ids.has(site)));
  function share(key, includes) {
    let coveredWeight = 0, totalWeight = 0;
    demand.forEach((zip, i) => {
      if (includes(zip)) {
        totalWeight += zip[key];
        if (covered[i]) coveredWeight += zip[key];
      }
    });
    return totalWeight > 0 ? coveredWeight / totalWeight : null;
  }
  function equity(field) {
    const shares = [1, 2, 3, 4].map(q => share("predicted", zip => zip[field] === q));
    const available = shares.filter(value => value != null);
    return {q1:shares[0], q2:shares[1], q3:shares[2], q4:shares[3],
      worst_quartile_coverage:available.length ? Math.min(...available) : null};
  }
  return {sites:selected.map(i => sites[i].name), n_selected:selected.length,
    zips_covered:covered.filter(Boolean).length,
    pred_coverage:share("predicted", () => true),
    obs_coverage:share("observed", () => true),
    equity_income_quartile:equity("incomeQuartile"),
    equity_ces_quartile:equity("cesQuartile")};
}

async function solvePlan({budget, radius, demand, sites}) {
  const nearby = sitesWithinRadius(demand, sites, radius);
  if (!nearby.some(list => list.length)) {
    return {plan:summarize(demand, nearby, sites, [])};
  }
  if (budget === sites.length) {
    return {plan:summarize(demand, nearby, sites, sites.map((_, i) => i)), allSites:true};
  }
  const model = coveringModel(demand, nearby, sites.length, budget);
  if (model == null) {
    return {plan:summarize(demand, nearby, sites, [])};
  }

  const {default:loadHighs} = await import(HIGHS_URL);
  const highs = await loadHighs({
    locateFile: file => new URL(file, HIGHS_URL).href,
  });
  const result = highs.solve(model, {time_limit:15, mip_rel_gap:0, mip_abs_gap:0,
    threads:1, random_seed:42, output_flag:false});
  if (result.Status !== "Optimal") return {status:result.Status};
  const selected = sites.flatMap((_, i) => result.Columns["s" + i]?.Primal > 0.5 ? [i] : []);
  if (selected.length > budget) throw new Error("The solver returned an invalid site selection.");
  const plan = summarize(demand, nearby, sites, selected);
  const total = demand.reduce((sum, zip) => sum + zip.predicted, 0);
  if (!Number.isFinite(result.ObjectiveValue) || Math.abs(plan.pred_coverage * total - result.ObjectiveValue) > 1e-6) {
    throw new Error("Selected sites do not reproduce the solver objective.");
  }
  return {plan, optimal:true};
}

self.onmessage = async ({data}) => {
  try {
    self.postMessage(await solvePlan(data));
  } catch (error) {
    console.error(error);
    self.postMessage({error:true});
  }
};
