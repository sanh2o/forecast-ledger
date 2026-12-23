(async function () {
  const { fmt, pct, NAME, title, CUTS, bin, sentence, heavy } = FL, $ = s => document.querySelector(s), S = ["ecmwf", "gfs", "same"];
  const el = (t, a = {}, ...kids) => { const e = document.createElement(t); for (const k in a) k === "class" ? e.className = a[k] : e.setAttribute(k, a[k]); e.append(...kids); return e; };
  let D; try { const r = await fetch("data/ledger.json"); if (!r.ok) throw new Error(r.status); D = await r.json(); } catch (e) { $("#claim").textContent = "The data did not load. Please reload the page."; return; }
  const P = D.pooled, E = P.ecmwf, G = P.gfs, Y = P.same, Q = D.equal_alarms, M = D.heavy_errors, seen = E.heavy.h + E.heavy.m, called = E.heavy.h + E.heavy.f;
  if (D.partial) { $("#partial").hidden = false; $("#partial").textContent = `Trial data: only ${D.districts} districts are loaded.`; }
  $("#claim").textContent = `The better of two global models caught ${pct(E.heavy.pod)} of India's heavy-rain days`;
  $("#lede").textContent = `We compared two free global forecasts with India's own rain record for ${D.districts} districts, every day from 2 June to 30 September 2025. Rain of 64.5 mm or more fell on ${fmt(seen)} district-days. ECMWF, the European model, had forecast that much on ${fmt(E.heavy.h)} of them. When it did forecast heavy rain, it was right ${pct(1 - E.heavy.far)} of the time.`;
  $("#heavyText").textContent = `A forecast is only useful if it beats a guess that costs nothing. Ours is "the same rain as yesterday". Both models follow ordinary day-to-day rain better than that guess (match ${E.r.toFixed(2)} for ECMWF, ${G.r.toFixed(2)} for GFS, ${Y.r.toFixed(2)} for the guess, where 1 is perfect). For heavy rain, the guess catches ${pct(Y.heavy.pod)}, as many as the models do, but it raises ${fmt(Y.heavy.h + Y.heavy.f)} alarms to ECMWF's ${fmt(called)}.`;
  const bars = (box, val, ci, max) => { for (const s of S) { const t = el("div", { class: "trk" }), i = el("i", { class: s === "same" ? "base" : "" }); i.style.width = 100 * val(s) / max + "%"; t.append(i); const c = ci && ci(s); if (c) { const l = el("s"); l.style.left = 100 * c[0] / max + "%"; l.style.width = 100 * (c[1] - c[0]) / max + "%"; t.append(l); }
    const row = el("div", { class: "hb", title: `${NAME[s]}: ${pct(val(s))}${c ? `, 95% range ${pct(c[0])} to ${pct(c[1])}` : ""}` }, el("span", {}, NAME[s]), t, el("b", {}, pct(val(s)))); $(box).append(row); } };
  bars("#cPod", s => P[s].heavy.pod, s => P[s].ci.heavy_pod, 0.6); bars("#cTrue", s => 1 - P[s].heavy.far, s => [1 - P[s].ci.heavy_far[1], 1 - P[s].ci.heavy_far[0]], 0.6); bars("#cEq", s => Q[s].share, null, 0.6);
  $("#eqNote").textContent = `Same question, but each forecast may raise exactly ${fmt(Q.alarms)} alarms, as many as there were heavy-rain days`;
  $("#equalText").textContent = `Part of ECMWF's problem is the amount, not the day: on heavy-rain days its figures run too low. If its forecasts of ${Math.round(Q.ecmwf.cut_mm)} mm or more had been read as heavy-rain alarms, it would have caught ${pct(Q.ecmwf.share)}. That limit was chosen with hindsight from the same season, so treat it as a lead to test on another year.`;
  $("#missTitle").textContent = `What ECMWF had forecast for the ${fmt(seen)} heavy-rain days`;
  const parts = [["64.5 mm or more", E.heavy.h, "--s1"], ["15.6 to 64.4 mm", M.ecmwf.missed_called_mod, "--s2"], ["2.5 to 15.5 mm", M.ecmwf.missed - M.ecmwf.missed_called_mod - M.ecmwf.missed_called_dry, "--s3"], ["Under 2.5 mm", M.ecmwf.missed_called_dry, "--s4"]];
  $("#missBar").setAttribute("aria-label", parts.map(p => `${p[0]}: ${pct(p[1] / seen)}`).join("; "));
  for (const [n, v, c] of parts) { const i = el("i", { title: `${n}: ${fmt(v)}` }); i.style.cssText = `flex:${v} 0 0;background:var(${c})`; $("#missBar").append(i); const l = el("li", {}, el("b", {}, `${fmt(v)} · ${pct(v / seen)}`), n); l.style.setProperty("--c", `var(${c})`); $("#missKey").append(l); }
  $("#missText").textContent = `Most misses were days when it forecast real rain, just not enough. Of ECMWF's ${fmt(M.ecmwf.false)} false alarms, ${pct(M.ecmwf.nearby / M.ecmwf.false)} had heavy rain that day in another district within ${D.near_km} km, against ${pct(M.base_nearby)} on other days. Only ${M.ecmwf.dry} were followed by a dry day.`;

  const NS = "http://www.w3.org/2000/svg", sv = (t, a) => { const e = document.createElementNS(NS, t); for (const k in a) e.setAttribute(k, a[k]); return e; }, places = [...D.places].sort((a, b) => a.n.localeCompare(b.n)), dots = new Map();
  const x = p => (p.lo - 68) * 0.92 * 20 + 10, y = p => (37 - p.la) * 20 + 10, svg = sv("svg", { viewBox: "0 0 560 610", role: "group", "aria-label": "Districts of India as dots, shaded by how closely the forecast matched" });
  for (const p of places) { const c = sv("circle", { cx: x(p).toFixed(1), cy: y(p).toFixed(1), r: 6, class: "dot" }), t = sv("title", {}); c.append(t); c.addEventListener("click", () => show(p)); dots.set(p, c); svg.append(c); } $("#map").append(svg);
  const paint = () => { const k = $("#mdl").value; for (const [p, c] of dots) { c.setAttribute("fill", `var(--r${bin(p[k]) + 1})`); c.firstChild.textContent = `${title(p.n)}: match ${p[k] == null ? "n/a" : p[k].toFixed(2)}`; } }; $("#mdl").addEventListener("change", paint); paint();
  const rk = el("div", { class: "rampk" }); ["under 0.20", ...CUTS.slice(0, -1).map((c, i) => `${c.toFixed(2)}–${(CUTS[i + 1] - 0.01).toFixed(2)}`), `${CUTS.at(-1)} up`].forEach((t, i) => { const b = el("i"); b.style.background = `var(--r${i + 1})`; rk.append(el("span", {}, b, t)); }); $("#ramp").append(rk);
  const by = new Map(places.map(p => [title(p.n).toLowerCase(), p])); for (const p of places) $("#names").append(el("option", { value: title(p.n) }));
  function show(p, write = true) { for (const [k, c] of dots) c.classList.toggle("on", k === p); svg.append(dots.get(p)); if (write) $("#q").value = title(p.n);
    const more = b => `${pct(Math.abs(b))} too ${b > 0 ? "much" : "little"}`; $("#place").replaceChildren(el("h3", {}, title(p.n)), el("p", { class: "say" }, sentence(p)), el("p", {}, heavy(p)), el("p", {}, `Season total: ${fmt(p.mm)} mm. ECMWF forecast ${more(p.eb)}, GFS ${more(p.gb)}.`), el("p", {}, `It rained (2.5 mm or more) on ${p.rn} of ${D.days} days. ECMWF had rain on ${p.er} of those, and on ${p.efr} days that stayed dry.`)); }
  $("#q").addEventListener("input", e => { const p = by.get(e.target.value.trim().toLowerCase()); if (p) show(p, false); }); show(places.find(p => p.n === "RATNAGIRI") || places[0]);
  const td = v => v.map((t, i) => el("td", { class: i ? "r" : "" }, String(t))), r2 = r => r == null ? "n/a" : r.toFixed(2);
  for (const p of places) $("#tb tbody").append(el("tr", {}, ...td([title(p.n), fmt(p.mm), r2(p.e), r2(p.g), p.hv, p.eh, p.gh])));
  const best = [...D.months].sort((a, b) => b.ecmwf.pod - a.ecmwf.pod); $("#monthText").textContent = `ECMWF caught the largest share of heavy-rain days in ${best[0].m} (${pct(best[0].ecmwf.pod)}) and the smallest in ${best.at(-1).m} (${pct(best.at(-1).ecmwf.pod)}). One season is too short to say whether that repeats.`;
  for (const m of D.months) $("#mt tbody").append(el("tr", {}, ...td([m.m, fmt(m.heavy), r2(m.ecmwf.r), r2(m.gfs.r), pct(m.ecmwf.pod), pct(m.gfs.pod)])));
  const W = D.warnings, L = W.log, nice = d => new Date(d + "T00:00Z").toLocaleDateString("en-GB", { day: "numeric", month: "long", year: "numeric", timeZone: "UTC" }), top = Math.max(...L.map(d => d.red + d.orange + d.yellow));
  $("#liveText").textContent = `Since ${nice(L[0].d)} we save the India Meteorological Department's public district warnings once a day. A warning that is replaced is gone from the public page, so this record cannot be rebuilt later. ${L.length} days are saved so far. December warnings are mostly for fog, and none of them has been scored yet.`;
  for (const d of L) { const b = el("div", { class: "wb", role: "img", "aria-label": `${d.red} red, ${d.orange} orange, ${d.yellow} yellow` }); for (const k of ["red", "orange", "yellow"]) if (d[k]) { const i = el("i", { title: `${d[k]} ${k}` }); i.style.cssText = `width:${100 * d[k] / top}%;background:var(--${k})`; b.append(i); } $("#lv tbody").append(el("tr", {}, el("td", { class: "nw" }, nice(d.d).replace(/([A-Z][a-z]{2})[a-z]* \d+$/, "$1")), el("td", {}, b), ...[d.red, d.orange, d.yellow, d.stale].map(v => el("td", { class: "r" }, String(v))))); }
  const A = W.lead.find(l => l.lead === 1), B = W.lead.find(l => l.lead === 4); $("#leadText").textContent = `An early look, too short to judge: of the warnings in force on a day, ${pct(A.foreseen / A.on_day)} had already been given the day before and ${pct(B.foreseen / B.on_day)} four days before. When a warning was given a day ahead, it was still in force on the day ${pct(A.kept / A.early)} of the time.`;
  const para = (h, t) => $("#methodText").append(el("h3", {}, h), el("p", {}, t)), C = D.day_check.scores.ecmwf;
  para("What counts as the truth", `IMD's 0.25-degree gridded rain for 2025, at the grid point nearest each district's centre. One point stands for a whole district, and some neighbours share one: ${D.districts} districts use ${D.cells} points. A grid averages rain over about 25 km, so it shows fewer extremes than single gauges. We apply IMD's heavy-rain limit for gauges, 64.5 mm, to that average.`);
  para("The rain day starts at 08:30", `IMD's figure for a date covers the 24 hours up to 08:30 that morning. We add up hourly forecasts over those same hours. Compared with the calendar day instead, ECMWF's match drops from ${C.imd_day.r.toFixed(2)} to ${C.calendar_day.r.toFixed(2)} on the same rain. Any comparison that skips this step makes the models look worse than they are.`);
  para("These are short-range forecasts", "The archive joins the first hours of each new model run. So this tests forecasts made hours ahead, not days ahead. Longer-range forecasts would normally score lower.");
  para("Which models", "ECMWF's open 0.25-degree forecast and NOAA's GFS, both as served by Open-Meteo. IMD's own rain forecasts are not scored here.");
  para("Match, caught and false alarm", "Match is the correlation between forecast and observed daily rain: 1 is perfect, 0 is no relation. Caught is the share of heavy-rain days that were forecast as heavy. A false alarm is a heavy forecast followed by less than 64.5 mm.");
  para("How sure we are", `Heavy rain hits many districts at once, so ${fmt(D.pairs)} district-days hold far less independent evidence than the count suggests. The ranges come from resampling whole weeks. ECMWF's lead over GFS in daily match is clear (${D.ecmwf_minus_gfs.r.map(v => v.toFixed(2)).join(" to ")}). Its lead in heavy-rain days caught is ${D.ecmwf_minus_gfs.heavy_pod[0] > 0 ? "clear too" : "not: it could be zero"}.`);
  para("Dates", `Monsoon scores cover ${nice(D.first)} to ${nice(D.last)}. Four island districts are left out because the grid has no point there. Page data built ${nice(D.built)}.`);

  try {
    const pr = await fetch("paper/study_results.json");
    if (!pr.ok) throw new Error(pr.status);
    const S2 = await pr.json();
    const e1 = S2.exp1_alignment_audit, e2 = S2.exp2_extreme_skill_cv, e3 = S2.exp3_spatial_regimes, e4 = S2.exp4_intraseasonal_warnings;
    const ec = e1.alignment_comparison.ecmwf, gf = e1.alignment_comparison.gfs;
    const cv = e2.lomo_cv, regs = [...e3.by_region].sort((a, b) => b.ecmwf_r - a.ecmwf_r), qs = e3.by_rainfall_quartile;
    const box = $("#paperBox");
    const acts = el("div", { class: "paper-actions" },
      el("a", { class: "paper-btn primary", href: "paper/monsoon2025_forecast_verification_audit.pdf", target: "_blank", rel: "noopener" }, "Open Manuscript PDF"),
      el("a", { class: "paper-btn", href: "paper/monsoon2025_forecast_verification_audit.pdf", download: "" }, "Download PDF"),
      el("a", { class: "paper-btn", href: "paper/study_results.json", download: "" }, "Download study_results.json")
    );
    const kpi = (v, k, sub) => el("div", { class: "paper-kpi" }, el("div", { class: "v" }, v), el("div", { class: "k" }, k), el("div", { class: "s" }, sub));
    const kgrid = el("div", { class: "paper-kpis" },
      kpi(`${ec.calendar_day.r.toFixed(2)} → ${ec.imd_day.r.toFixed(2)}`, "08:30 Alignment Gain", `${e1.per_district_delta_r.ecmwf.share_improved_pct.toFixed(1)}% of districts up`),
      kpi(pct(cv.equal_alarm_ecmwf.pooled_oos.pod), "OOS Equal-Alarm POD", `4-fold LOMO (~46 mm)`),
      kpi(cv.logistic_calibration.blend.bss.toFixed(3), "Blend Brier Skill", `ROC-AUC ${cv.logistic_calibration.blend.roc_auc.toFixed(3)}`),
      kpi(cv.ols_blend.pooled_oos.r.toFixed(3), "OLS Blend OOS r", `MAE ${cv.ols_blend.pooled_oos.mae.toFixed(2)} mm`),
      kpi(`${regs[0].ecmwf_r.toFixed(2)} vs ${regs.at(-1).ecmwf_r.toFixed(2)}`, "West Coast vs NE", `${e3.by_region.length} monsoon zones`),
      kpi(`${e4.warnings_audit.stale_pct_median.toFixed(1)}%`, "Warning Stale Median", `${e4.warnings_audit.n_capture_days} live Dec captures`)
    );
    const fig = (src, alt, cap) => el("figure", { class: "paper-fig" }, el("img", { src, alt, loading: "lazy" }), el("figcaption", {}, cap));
    const fgrid = el("div", { class: "paper-fig-grid" },
      fig("paper/fig1_alignment_lag_sweep.png", "Figure 1: Hourly window lag sweep", `Figure 1. Hourly lag sweep peaks at 0 h shift (IMD 08:30 IST). Calendar mismatch cuts ECMWF r from ${ec.imd_day.r.toFixed(3)} to ${ec.calendar_day.r.toFixed(3)} and GFS from ${gf.imd_day.r.toFixed(3)} to ${gf.calendar_day.r.toFixed(3)}.`),
      fig("paper/fig2_heavy_rain_skill_cv.png", "Figure 2: Threshold sweep and LOMO CV", `Figure 2. Heavy-rain precision–recall sweep and 4-fold leave-one-month-out equal-alarm CV (pooled OOS POD ${pct(cv.equal_alarm_ecmwf.pooled_oos.pod)}, CSI ${cv.equal_alarm_ecmwf.pooled_oos.csi.toFixed(3)}).`),
      fig("paper/fig3_spatial_monsoon_regimes.png", "Figure 3: Spatial monsoon regimes across 752 districts", `Figure 3. 752 mainland districts colored by ECMWF daily r and 7-zone comparison (Q1 bias ${qs[0].ecmwf_bias_pct.toFixed(1)}% vs Q4 ${qs[3].ecmwf_bias_pct.toFixed(1)}%).`),
      fig("paper/fig4_intraseasonal_warnings.png", "Figure 4: Monthly cycle and live IMD warnings", `Figure 4. Monthly June–September skill vs heavy-day volume and 9 live December 2026 IMD public warning captures (stale share ${e4.warnings_audit.stale_pct_min.toFixed(0)}–${e4.warnings_audit.stale_pct_max.toFixed(0)}%).`)
    );
    box.replaceChildren(
      el("p", { class: "lede" }, "Aligning the Monsoon Clock: four reproducible experiments scoring short-lead ECMWF IFS 0.25° and NOAA GFS against IMD RF25_2025.nc across all 752 mainland districts (IMD's own NWP rain forecasts are not tested)."),
      acts, kgrid, el("div", { class: "card" }, el("h3", {}, "Publication figures (vector PDF inside manuscript)"), fgrid)
    );
  } catch (err) {
    const box = $("#paperBox");
    if (box) box.replaceChildren(el("p", { class: "small" }, "Study files not found locally."));
  }
})();
