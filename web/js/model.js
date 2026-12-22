// Pure helpers, shared with the tests.
(function (root) {
  const fmt = n => n.toLocaleString("en-IN"), pct = x => x == null ? "n/a" : x > 0 && x < 0.005 ? "under 1%" : Math.round(x * 100) + "%";
  const NAME = { ecmwf: "ECMWF", gfs: "GFS", same: "Same as yesterday" };
  const title = s => s.toLowerCase().replace(/(^|[\s\-(&])([a-z])/g, (m, a, b) => a + b.toUpperCase());
  const CUTS = [0.2, 0.35, 0.5, 0.65], bin = r => r == null ? 0 : CUTS.filter(c => r >= c).length;
  const word = r => r == null ? "no score" : ["hardly at all", "weakly", "fairly well", "well", "closely"][bin(r)];
  const days = n => `${n} day${n === 1 ? "" : "s"}`;
  const sentence = p => {
    const lead = p.e - p.g, who = Math.abs(lead) < 0.05 ? "The two models did about equally well." : lead > 0 ? "ECMWF did better than GFS." : "GFS did better than ECMWF.";
    return `ECMWF followed the daily rain here ${word(p.e)} (match ${p.e.toFixed(2)}), GFS ${word(p.g)} (${p.g.toFixed(2)}). ${who}`;
  };
  const heavy = p => p.hv ? `Rain reached 64.5 mm on ${days(p.hv)}. ECMWF caught ${p.eh} and GFS ${p.gh}. False alarms: ECMWF ${p.ef}, GFS ${p.gf}.` : `Rain never reached 64.5 mm in a day here. False alarms: ECMWF ${p.ef}, GFS ${p.gf}.`;
  const api = { fmt, pct, NAME, title, CUTS, bin, word, sentence, heavy };
  if (typeof module !== "undefined") module.exports = api; else root.FL = api;
})(typeof self !== "undefined" ? self : this);
