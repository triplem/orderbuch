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

  function render() {
    const source = document.getElementById("chart-data");
    if (!source || typeof echarts === "undefined") {
      return;
    }
    const data = JSON.parse(source.textContent);
    if (data.history) {
      historyChart(data.history);
    }
  }

  document.addEventListener("DOMContentLoaded", render);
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
