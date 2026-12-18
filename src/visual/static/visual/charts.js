/* Графики дашборда (Plotly). Данные приходят из processor.services через json_script. */
const FONT = { family: "Arial, Helvetica, sans-serif", size: 12, color: "#222831" };
const CONFIG = { displaylogo: false, responsive: true, modeBarButtonsToRemove: ["lasso2d", "select2d"] };
const ACCENT = "#0e8a83";

function base(extra) {
  return Object.assign({ font: FONT, margin: { l: 50, r: 20, t: 10, b: 40 }, paper_bgcolor: "#fff",
                         plot_bgcolor: "#fff", hoverlabel: { bgcolor: "#ffffff", bordercolor: "#64748b", font: FONT } }, extra || {});
}

/* ------------------------------------------------------------------ Обзор организации */
function renderOverview(d) {
  const tm = d.treemap;
  Plotly.newPlot("treemap", [{
    type: "treemap", ids: tm.ids, labels: tm.labels, parents: tm.parents, values: tm.values,
    marker: { colors: tm.colors, line: { color: "#fff", width: 1 } }, branchvalues: "total",
    textinfo: "label+value", hovertemplate: "%{label}<br>%{value} работ<extra></extra>", maxdepth: 2,
  }], base({ margin: { l: 0, r: 0, t: 0, b: 0 } }), CONFIG);

  document.getElementById("treemap").on("plotly_treemapclick", event => {
    const code = event.points[0].id;
    if (code && code.includes(".")) {
      const form = document.querySelector("select[name=domain]").form;
      window.location.assign(form.action + "?domain=" + encodeURIComponent(code));
      return false;
    }
  });

  Plotly.newPlot("dynamics", d.dynamics.series.map(s => ({
    type: "scatter", mode: "lines", stackgroup: "one", name: s.name, x: d.dynamics.years, y: s.values,
    line: { width: 0.5, color: s.color }, fillcolor: s.color,
    hovertemplate: "%{x}: %{y} работ<extra>" + s.name + "</extra>",
  })), base({ yaxis: { title: "работ в год", gridcolor: "#eee" }, legend: { orientation: "h", y: -0.18 } }), CONFIG);

  const b = d.bubbles;
  const labelled = new Set(b.slice().sort((p, q) => q.works - p.works).slice(0, 5).map(r => r.code));
  const maxWorks = Math.max(...b.map(r => r.works), 10);
  Plotly.newPlot("bubbles", [{
    type: "scatter", mode: "markers+text", x: b.map(r => r.works), y: b.map(r => r.fwci),
    text: b.map(r => labelled.has(r.code) ? r.label : ""), textposition: "top center", textfont: { size: 10 },
    marker: { size: b.map(r => r.authors), sizemode: "area", sizeref: Math.max(...b.map(r => r.authors), 1) / 900,
              color: b.map(r => r.color), opacity: 0.85, line: { color: "#fff", width: 1 } },
    customdata: b.map(r => [r.label, r.authors]),
    hovertemplate: "%{customdata[0]}<br>%{x} работ, FWCI %{y}<br>%{customdata[1]} авторов<extra></extra>",
  }], base({
    xaxis: { title: "работ в направлении (лог. шкала)", type: "log", gridcolor: "#eee",
             range: [Math.log10(Math.max(Math.min(...b.map(r => r.works), 1) / 1.6, 1)), Math.log10(maxWorks * 1.6)],
             tickvals: [10, 20, 50, 100, 200, 500, 1000, 2000, 5000], ticktext: ["10", "20", "50", "100", "200", "500", "1000", "2000", "5000"] },
    yaxis: { title: "средний FWCI", gridcolor: "#eee" },
    shapes: [{ type: "line", xref: "paper", x0: 0, x1: 1, y0: 1, y1: 1, line: { dash: "dot", color: "#555", width: 1 } }],
  }), CONFIG);

  const l = d.lorenz;
  Plotly.newPlot("lorenz", [
    { type: "scatter", mode: "lines", x: l.x, y: l.y, line: { color: ACCENT, width: 2.5 }, name: "работы", fill: "tonexty" },
    { type: "scatter", mode: "lines", x: [0, 1], y: [0, 1], line: { color: "#bbb", dash: "dash" }, name: "равномерно" },
  ], base({
    xaxis: { title: "доля авторов", range: [0, 1] }, yaxis: { title: "доля работ", range: [0, 1] }, showlegend: false,
    annotations: [{ x: 0.05, y: 0.92, xref: "x", yref: "y", showarrow: false, xanchor: "left",
                    text: "Джини = " + l.gini, font: { size: 13, color: ACCENT } }],
  }), CONFIG);
}

/* ------------------------------------------------------------------ Профиль сотрудника */
function renderProfile(d, profileUrlZero) {
  const urlFor = id => profileUrlZero.replace(/0\/$/, id + "/");
  const a = d.activity;
  const traces = a.series.map(s => ({
    type: "bar", name: s.name, x: a.years, y: s.values, marker: { color: s.color },
    hovertemplate: "%{x}: %{y}<extra>" + s.name + "</extra>",
  }));
  traces.push({ type: "scatter", mode: "lines+markers", name: "FWCI (среднее)", x: a.years, y: a.fwci, yaxis: "y2",
                line: { color: "#333", width: 2 }, marker: { size: 5 }, connectgaps: true });
  Plotly.newPlot("activity", traces, base({
    barmode: "stack", yaxis: { title: "работ в год", gridcolor: "#eee" },
    yaxis2: { title: "FWCI", overlaying: "y", side: "right", rangemode: "tozero", showgrid: false },
    legend: { orientation: "h", y: -0.2 }, margin: { l: 50, r: 50, t: 10, b: 50 },
    shapes: [{ type: "line", xref: "paper", yref: "y2", x0: 0, x1: 1, y0: 1, y1: 1, line: { dash: "dot", color: "#777", width: 1 } }],
  }), CONFIG);

  const t = d.topics.slice().reverse();
  Plotly.newPlot("topics", [{
    type: "bar", orientation: "h", x: t.map(r => r.share), y: t.map(r => r.label), marker: { color: t.map(r => r.color) },
    text: t.map(r => r.share + "%"), textposition: "outside", hovertemplate: "%{y}: %{x}%<extra></extra>",
  }], base({ margin: { l: 170, r: 30, t: 10, b: 40 },
             xaxis: { title: "доля, %", gridcolor: "#eee", range: [0, Math.max(...t.map(r => r.share), 1) * 1.18] } }), CONFIG);

  const p = d.pairs.slice().reverse();
  Plotly.newPlot("pairs", p.length ? [
    { type: "bar", orientation: "h", x: p.map(r => r.n / 2), y: p.map(r => r.label), marker: { color: p.map(r => r.color_a) }, hoverinfo: "skip" },
    { type: "bar", orientation: "h", x: p.map(r => r.n / 2), y: p.map(r => r.label), marker: { color: p.map(r => r.color_b) },
      text: p.map(r => r.n), textposition: "outside", customdata: p.map(r => r.n), hovertemplate: "%{y}: %{customdata} работ<extra></extra>" },
  ] : [], base({ barmode: "stack", showlegend: false, margin: { l: 260, r: 30, t: 10, b: 40 },
                 xaxis: { title: "работ", gridcolor: "#eee" },
                 annotations: p.length ? [] : [{ text: "Нет работ с несколькими направлениями", showarrow: false,
                                                 xref: "paper", yref: "paper", x: 0.5, y: 0.5 }] }), CONFIG);

  const r = d.radar;
  const close = arr => arr.concat(arr.slice(0, 1));
  Plotly.newPlot("radar", [
    { type: "scatterpolar", r: close(r.map(x => x.value)), theta: close(r.map(x => x.label)), fill: "toself",
      name: "автор", line: { color: ACCENT, width: 2 }, fillcolor: "rgba(14,138,131,0.22)",
      hovertemplate: "%{theta}: %{r}<extra>автор</extra>" },
    { type: "scatterpolar", r: close(r.map(x => x.median)), theta: close(r.map(x => x.label)), mode: "lines",
      name: "медиана ТПУ", line: { color: "#333", dash: "dot", width: 1.5 }, hovertemplate: "%{theta}: %{r}<extra>медиана ТПУ</extra>" },
  ], base({ polar: { radialaxis: { range: [0, 1], showticklabels: true, tickfont: { size: 9 } }, angularaxis: { tickfont: { size: 11 } } },
            legend: { orientation: "h", y: -0.1 }, margin: { l: 70, r: 70, t: 30, b: 30 } }), CONFIG);

  const g = d.neighbours;
  const n0 = g.nodes[0];
  const edgeTraces = g.edges.map(e => {
    const n = g.nodes[e.target];
    return { type: "scatter", mode: "lines", x: [n0.x, n.x], y: [n0.y, n.y], hoverinfo: "skip", showlegend: false,
             line: { color: e.is_coauthor ? "#555" : "#bbb", width: 1 + 4 * Math.max(e.similarity - 0.5, 0), dash: e.is_coauthor ? "solid" : "dash" } };
  });
  const nodes = {
    type: "scatter", mode: "markers+text", x: g.nodes.map(n => n.x), y: g.nodes.map(n => n.y),
    text: g.nodes.map(n => n.ego ? n.name : n.name.split(" ")[0]), textposition: "bottom center", textfont: { size: 11 },
    marker: { size: g.nodes.map(n => (n.ego ? 26 : 12) + Math.sqrt(n.n_works || 1) * 1.5), color: g.nodes.map(n => n.color),
              line: { color: g.nodes.map(n => n.ego ? "#222" : "#fff"), width: g.nodes.map(n => n.ego ? 2.5 : 1) } },
    customdata: g.nodes.map(n => [n.id, n.name, n.domain, n.n_works, n.similarity ?? "", n.is_coauthor ? "уже соавторы (" + n.n_joint + " работ)" : (n.ego ? "" : "потенциальный соавтор")]),
    hovertemplate: "<b>%{customdata[1]}</b><br>%{customdata[2]}, работ: %{customdata[3]}<br>близость: %{customdata[4]}<br>%{customdata[5]}<extra></extra>",
    showlegend: false,
  };
  const div = document.getElementById("neighbours");
  Plotly.newPlot(div, edgeTraces.concat([nodes]), base({
    xaxis: { visible: false, range: [-1.25, 1.25] }, yaxis: { visible: false, range: [-1.2, 1.2], scaleanchor: "x" },
    margin: { l: 10, r: 10, t: 10, b: 10 }, hovermode: "closest",
  }), CONFIG);
  div.on("plotly_click", ev => {
    const pt = ev.points.find(p => p.customdata);
    if (pt && pt.customdata[0] !== n0.id) window.location = urlFor(pt.customdata[0]);
  });
}
