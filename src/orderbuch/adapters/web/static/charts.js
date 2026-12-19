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

  function chartOn(id) {
    const element = document.getElementById(id);
    if (!element) {
      return null;
    }
    // htmx can swap in a page whose chart already exists; a second init would leak the first.
    const existing = echarts.getInstanceByDom(element);
    return existing || echarts.init(element);
  }

  function historyChart(history) {
    const chart = chartOn("history-chart");
    if (!chart) {
      return;
    }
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
      legend: { data: ["Marktwert", "Einstand"] },
      xAxis: {
        type: "category",
        data: history.map(function (p) { return p.day; }),
        axisLabel: { formatter: germanDate },
      },
      yAxis: {
        type: "value",
        axisLabel: { formatter: function (value) { return money.format(value); } },
      },
      series: [
        { name: "Marktwert", type: "line", data: history.map(function (p) { return p.market_value; }) },
        { name: "Einstand", type: "line", data: history.map(function (p) { return p.cost; }) },
      ],
    });
  }

  function ringChart(id, shares) {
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
      legend: { bottom: 0 },
      series: [
        {
          type: "pie",
          radius: ["40%", "70%"],
          label: { formatter: "{b}" },
          data: shares.map(function (s) {
            return { name: s.label, value: s.value, pct: s.pct };
          }),
        },
      ],
    });
  }

  function gainChart(gains) {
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
      xAxis: { type: "category", data: gains.map(function (g) { return g.label; }) },
      yAxis: {
        type: "value",
        axisLabel: { formatter: function (value) { return money.format(value); } },
      },
      series: [
        {
          name: "Gesamtgewinn",
          type: "bar",
          data: gains.map(function (g) {
            return {
              value: g.value,
              itemStyle: { color: g.value < 0 ? "#b3261e" : "#1b7a2b" },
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

  function priceChart(prices, marks) {
    const chart = chartOn("price-chart");
    if (!chart) {
      return;
    }
    chart.setOption({
      tooltip: {
        trigger: "item",
        formatter: function (p) {
          const [day, price, detail] = p.data;
          const what = p.seriesType === "scatter"
            ? p.seriesName + " " + detail + " Stück zu " + money.format(price)
            : money.format(price) + " (" + ORIGINS[detail] + ")";
          return p.marker + germanDate(day) + ": " + what;
        },
      },
      legend: { data: ["Kurs", KINDS.BUY, KINDS.SELL] },
      xAxis: {
        type: "time",
        axisLabel: {
          formatter: function (value) {
            return new Date(value).toLocaleDateString("de-DE", { month: "2-digit", year: "numeric" });
          },
        },
      },
      yAxis: {
        type: "value",
        scale: true,
        axisLabel: { formatter: function (value) { return money.format(value); } },
      },
      series: [
        {
          name: "Kurs",
          type: "line",
          itemStyle: { color: "#1a4fa0" },
          data: prices.map(function (p) { return [p.day, p.price, p.origin]; }),
        },
        markSeries(marks, "BUY", "#1b7a2b"),
        markSeries(marks, "SELL", "#b3261e"),
      ],
    });
  }

  function render() {
    const source = document.getElementById("chart-data");
    if (!source || typeof echarts === "undefined") {
      return;
    }
    const data = JSON.parse(source.textContent);
    if (data.history) {
      historyChart(data.history);
    }
    if (data.by_security) {
      ringChart("security-chart", data.by_security);
    }
    if (data.by_type) {
      ringChart("type-chart", data.by_type);
    }
    if (data.gains) {
      gainChart(data.gains);
    }
    if (data.prices) {
      priceChart(data.prices, data.marks);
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

  document.addEventListener("DOMContentLoaded", render);
  document.addEventListener("htmx:beforeSwap", disposeCharts);
  document.addEventListener("htmx:afterSwap", render);
  window.addEventListener("resize", function () {
    document.querySelectorAll(".chart").forEach(function (element) {
      const chart = echarts.getInstanceByDom(element);
      if (chart) {
        chart.resize();
      }
    });
  });
})();
