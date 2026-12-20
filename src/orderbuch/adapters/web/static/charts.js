// Draws the charts of the page from its chart data; every sum and share is computed by the
// server in Decimal, so this script only turns the numbers into pictures and German text.
(function () {
  "use strict";

  const money = new Intl.NumberFormat("de-DE", { style: "currency", currency: "EUR" });

  // An ISO date parsed by Date is midnight in UTC, which is the day before west of Greenwich.
  function germanDate(iso) {
    const [year, month, day] = iso.split("-").map(Number);
    return new Date(year, month - 1, day).toLocaleDateString("de-DE", {
      day: "2-digit",
      month: "2-digit",
      year: "numeric",
    });
  }

  // The colours of the theme stand as variables in base.html, so the charts follow its choice.
  function palette() {
    const style = getComputedStyle(document.documentElement);
    function colour(name) {
      return style.getPropertyValue(name).trim();
    }
    return {
      fg: colour("--fg"),
      muted: colour("--muted"),
      line: colour("--line"),
      accent: colour("--accent"),
      pos: colour("--pos"),
      neg: colour("--neg"),
    };
  }

  function axis(colours, options) {
    return Object.assign({}, options, {
      axisLabel: Object.assign({ color: colours.muted }, options.axisLabel),
      axisLine: { lineStyle: { color: colours.muted } },
      splitLine: { lineStyle: { color: colours.line } },
    });
  }

  function legend(colours, options) {
    return Object.assign({ textStyle: { color: colours.fg } }, options);
  }

  function chartOn(id) {
    const element = document.getElementById(id);
    if (!element) {
      return null;
    }
    // htmx can swap in a page whose chart already exists; a second init would leak the first.
    const existing = echarts.getInstanceByDom(element);
    return existing || echarts.init(element);
  }

  function historyChart(history, colours, key) {
    const chart = chartOn("history-chart");
    if (!chart) {
      return;
    }
    // The server puts the last point on today, so the range counts back from its day.
    const start = key === "all" ? "" : rangeStart(history[history.length - 1].day, key);
    const shown = history.filter(function (p) { return p.day >= start; });
    chart.setOption({
      tooltip: {
        trigger: "axis",
        formatter: function (params) {
          const lines = params.map(function (p) {
            return p.marker + p.seriesName + ": " + money.format(p.value);
          });
          return [germanDate(params[0].axisValue)].concat(lines).join("<br>");
        },
      },
      legend: legend(colours, { data: ["Marktwert", "Einstand"] }),
      xAxis: axis(colours, {
        type: "category",
        data: shown.map(function (p) { return p.day; }),
        axisLabel: { formatter: germanDate },
      }),
      yAxis: axis(colours, {
        type: "value",
        axisLabel: { formatter: function (value) { return money.format(value); } },
      }),
      series: [
        { name: "Marktwert", type: "line", data: shown.map(function (p) { return p.market_value; }) },
        { name: "Einstand", type: "line", data: shown.map(function (p) { return p.cost; }) },
      ],
    }, true);
  }

  function ringChart(id, shares, colours) {
    const chart = chartOn(id);
    if (!chart) {
      return;
    }
    chart.setOption({
      tooltip: {
        trigger: "item",
        formatter: function (p) {
          // The share in percent is the one the server rounded, not the one ECharts computes.
          const pct = p.data.pct.toLocaleString("de-DE", {
            minimumFractionDigits: 2,
            maximumFractionDigits: 2,
          });
          return p.marker + p.name + ": " + money.format(p.value) + " (" + pct + " %)";
        },
      },
      legend: legend(colours, { bottom: 0 }),
      series: [
        {
          type: "pie",
          radius: ["40%", "70%"],
          label: { formatter: "{b}", color: colours.fg },
          data: shares.map(function (s) {
            return { name: s.label, value: s.value, pct: s.pct };
          }),
        },
      ],
    });
  }

  function gainChart(gains, colours) {
    const chart = chartOn("gain-chart");
    if (!chart) {
      return;
    }
    chart.setOption({
      tooltip: {
        trigger: "axis",
        axisPointer: { type: "shadow" },
        formatter: function (params) {
          return params[0].marker + params[0].name + ": " + money.format(params[0].value);
        },
      },
      xAxis: axis(colours, {
        type: "category",
        data: gains.map(function (g) { return g.label; }),
      }),
      yAxis: axis(colours, {
        type: "value",
        axisLabel: { formatter: function (value) { return money.format(value); } },
      }),
      series: [
        {
          name: "Gesamtgewinn",
          type: "bar",
          data: gains.map(function (g) {
            return {
              value: g.value,
              itemStyle: { color: g.value < 0 ? colours.neg : colours.pos },
            };
          }),
        },
      ],
    });
  }

  const ORIGINS = { MANUAL: "manuell", ORDER: "Order" };
  const KINDS = { BUY: "Kauf", SELL: "Verkauf" };

  function markSeries(marks, kind, color) {
    return {
      name: KINDS[kind],
      type: "scatter",
      symbolSize: 12,
      itemStyle: { color: color },
      z: 3,
      data: marks
        .filter(function (m) { return m.kind === kind; })
        .map(function (m) { return [m.day, m.price, m.quantity]; }),
    };
  }

  // A level is the same on every day, so two points at the ends of the prices draw it across.
  function levelSeries(level, prices, colour) {
    return {
      name: level.name,
      type: "line",
      symbol: "none",
      // The legend draws its sign in the colour of the item, not in that of the line.
      itemStyle: { color: colour },
      lineStyle: { type: level.style, color: colour },
      data: [[prices[0].day, level.value], [prices[prices.length - 1].day, level.value]],
    };
  }

  function priceChart(prices, marks, colours, levels) {
    const chart = chartOn("price-chart");
    if (!chart) {
      return;
    }
    // A closed position has neither average; != also passes over data without the keys.
    const drawn = levels.filter(function (level) { return level.value != null; });
    const levelNames = drawn.map(function (level) { return level.name; });
    chart.setOption({
      tooltip: {
        trigger: "item",
        formatter: function (p) {
          if (levelNames.includes(p.seriesName)) {
            return p.marker + p.seriesName + ": " + money.format(p.data[1]);
          }
          const [day, price, detail] = p.data;
          const what = p.seriesType === "scatter"
            ? p.seriesName + " " + detail + " Stück zu " + money.format(price)
            : money.format(price) + " (" + ORIGINS[detail] + ")";
          return p.marker + germanDate(day) + ": " + what;
        },
      },
      legend: legend(colours, { data: ["Kurs", KINDS.BUY, KINDS.SELL].concat(levelNames) }),
      xAxis: axis(colours, {
        type: "time",
        axisLabel: {
          formatter: function (value) {
            return new Date(value).toLocaleDateString("de-DE", { month: "2-digit", year: "numeric" });
          },
        },
      }),
      yAxis: axis(colours, {
        type: "value",
        scale: true,
        axisLabel: { formatter: function (value) { return money.format(value); } },
      }),
      series: [
        {
          name: "Kurs",
          type: "line",
          itemStyle: { color: colours.accent },
          data: prices.map(function (p) { return [p.day, p.price, p.origin]; }),
        },
        markSeries(marks, "BUY", colours.pos),
        markSeries(marks, "SELL", colours.neg),
      ].concat(drawn.map(function (level) {
        return levelSeries(level, prices, colours[level.colour]);
      })),
    });
  }

  const RANGES = {
    "1W": { days: 7 },
    "1M": { months: 1 },
    "3M": { months: 3 },
    "YTD": { yearEnd: true },
    "1J": { months: 12 },
    "5J": { months: 60 },
  };
  // A theme switch redraws from the chart data, which does not know the button chosen since.
  let range = "1J";
  // "Kurse abrufen" brings the buttons of the history anew with 1J pressed, so render presses them.
  let historyRange = "1J";

  function isoDay(year, monthIndex, day) {
    return new Date(Date.UTC(year, monthIndex, day)).toISOString().slice(0, 10);
  }

  // Counted in UTC, so that a change to summer time never moves the day.
  function rangeStart(today, key) {
    const [year, month, day] = today.split("-").map(Number);
    const span = RANGES[key];
    if (span.yearEnd) {
      return isoDay(year - 1, 11, 31);
    }
    if (span.days) {
      return isoDay(year, month - 1, day - span.days);
    }
    const target = year * 12 + month - 1 - span.months;
    const [targetYear, targetMonth] = [Math.floor(target / 12), target % 12];
    // Day 0 of the month after is the last day of the target month, so 31.03. becomes 29.02.
    const lastDay = new Date(Date.UTC(targetYear, targetMonth + 1, 0)).getUTCDate();
    return isoDay(targetYear, targetMonth, Math.min(day, lastDay));
  }

  // Prices are sorted by day; ISO days compare as strings.
  function normalize(prices, start) {
    const before = prices.filter(function (p) { return p[0] <= start; });
    const within = prices.filter(function (p) { return p[0] > start; });
    if (before.length === 0 && within.length === 0) {
      return [];
    }
    // Without a price on or before the start, the line begins with its first price (AC-4).
    const basis = before.length > 0 ? before[before.length - 1][1] : within[0][1];
    const head = before.length > 0 ? [[start, 100]] : [];
    return head.concat(within.map(function (p) { return [p[0], (p[1] / basis) * 100]; }));
  }

  const percent = new Intl.NumberFormat("de-DE", {
    minimumFractionDigits: 2,
    maximumFractionDigits: 2,
  });

  function performanceChart(data, colours, key) {
    const chart = chartOn("performance-chart");
    if (!chart) {
      return;
    }
    const start = rangeStart(data.today, key);
    const hundred = {
      silent: true,
      symbol: "none",
      label: { show: false },
      lineStyle: { type: "dashed", color: colours.muted },
      data: [{ yAxis: 100 }],
    };
    // Without notMerge a range whose series lack points would keep those of the range before.
    chart.setOption({
      tooltip: {
        trigger: "axis",
        formatter: function (params) {
          const lines = params.map(function (p) {
            return p.marker + p.seriesName + ": " + percent.format(p.value[1]) + " %";
          });
          return [germanDate(params[0].value[0])].concat(lines).join("<br>");
        },
      },
      legend: legend(colours, {}),
      xAxis: axis(colours, {
        type: "time",
        min: start,
        max: data.today,
        axisLabel: {
          formatter: function (value) {
            return new Date(value).toLocaleDateString("de-DE", { month: "2-digit", year: "numeric" });
          },
        },
      }),
      yAxis: axis(colours, {
        type: "value",
        scale: true,
        axisLabel: { formatter: function (value) { return percent.format(value) + " %"; } },
      }),
      series: data.series.map(function (s, index) {
        const line = { name: s.label, type: "line", symbol: "none", data: normalize(s.prices, start) };
        return index === 0 ? Object.assign(line, { markLine: hundred }) : line;
      }),
    }, true);
  }

  function chartData() {
    const source = document.getElementById("chart-data");
    if (!source || typeof echarts === "undefined") {
      return null;
    }
    return JSON.parse(source.textContent);
  }

  function chooseRange(event) {
    const button = event.target && event.target.closest("[data-range]");
    const data = button && chartData();
    if (!data || !data.performance) {
      return;
    }
    range = button.getAttribute("data-range");
    document.querySelectorAll("[data-range]").forEach(function (b) {
      b.setAttribute("aria-pressed", String(b === button));
    });
    performanceChart(data.performance, palette(), range);
  }

  function pressHistoryRange() {
    document.querySelectorAll("[data-history-range]").forEach(function (b) {
      b.setAttribute("aria-pressed", String(b.getAttribute("data-history-range") === historyRange));
    });
  }

  function chooseHistoryRange(event) {
    const button = event.target && event.target.closest("[data-history-range]");
    const data = button && chartData();
    if (!data || !data.history) {
      return;
    }
    historyRange = button.getAttribute("data-history-range");
    pressHistoryRange();
    historyChart(data.history, palette(), historyRange);
  }

  function render() {
    const data = chartData();
    if (!data) {
      return;
    }
    const colours = palette();
    if (data.history) {
      pressHistoryRange();
      historyChart(data.history, colours, historyRange);
    }
    if (data.by_security) {
      ringChart("security-chart", data.by_security, colours);
    }
    if (data.by_type) {
      ringChart("type-chart", data.by_type, colours);
    }
    if (data.gains) {
      gainChart(data.gains, colours);
    }
    if (data.prices) {
      priceChart(data.prices, data.marks, colours, [
        { name: "Ø-Kaufkurs", value: data.avg_price, style: "dashed", colour: "muted" },
        { name: "Ø-Einstandskurs", value: data.avg_cost, style: "dotted", colour: "fg" },
      ]);
    }
    if (data.performance) {
      performanceChart(data.performance, colours, range);
    }
  }

  function disposeAll(elements) {
    elements.forEach(function (element) {
      if (echarts.getInstanceByDom(element)) {
        echarts.dispose(element);
      }
    });
  }

  // An instance on an element htmx removes stays registered in ECharts, so every swap of the
  // position body would keep one more chart in memory.
  function disposeCharts(event) {
    // htmx fires this for a 204 or an error too, and then leaves the old chart on the page.
    if (!event.detail.shouldSwap || typeof echarts === "undefined") {
      return;
    }
    const target = event.detail.target;
    const charts = Array.from(target.querySelectorAll(".chart"));
    if (target.matches(".chart")) {
      charts.push(target);
    }
    disposeAll(charts);
  }

  // setOption merges into what an instance already holds, so a fresh instance drops the old theme.
  function redraw() {
    if (typeof echarts === "undefined") {
      return;
    }
    disposeAll(document.querySelectorAll(".chart"));
    render();
  }

  document.addEventListener("DOMContentLoaded", render);
  document.addEventListener("htmx:beforeSwap", disposeCharts);
  document.addEventListener("htmx:afterSwap", render);
  document.addEventListener("orderbuch:theme", redraw);
  document.addEventListener("click", chooseRange);
  document.addEventListener("click", chooseHistoryRange);
  window.addEventListener("resize", function () {
    document.querySelectorAll(".chart").forEach(function (element) {
      const chart = echarts.getInstanceByDom(element);
      if (chart) {
        chart.resize();
      }
    });
  });
})();
