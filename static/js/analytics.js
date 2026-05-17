/* Shared analytics helpers used by UI and tests. */
(function (globalScope) {
  function normalizeSeries(rawSeries) {
    return (rawSeries || [])
      .map((p) => {
        const timestamp = p.timestamp || p.date;
        const price = Number(p.price ?? p.close);
        return {
          timestamp,
          time: new Date(timestamp).getTime(),
          price,
          open: Number(p.open),
          high: Number(p.high),
          low: Number(p.low),
          close: Number(p.close ?? price),
          volume: Number(p.volume) || 0,
        };
      })
      .filter((p) => p.timestamp && Number.isFinite(p.time) && Number.isFinite(p.price) && p.price > 0)
      .sort((a, b) => a.time - b.time);
  }

  function alignSeries(seriesA, seriesB, toleranceMs) {
    if (!seriesA.length || !seriesB.length) return [];
    if (!toleranceMs) {
      const mapB = new Map(seriesB.map((p) => [p.timestamp, p]));
      return seriesA
        .filter((p) => mapB.has(p.timestamp))
        .map((p) => {
          const pointB = mapB.get(p.timestamp);
          return {
            timestamp: p.timestamp,
            time: p.time,
            pointA: p,
            pointB,
            priceA: p.price,
            priceB: pointB.price,
          };
        });
    }

    const aligned = [];
    let j = 0;
    for (const pointA of seriesA) {
      while (j < seriesB.length - 1 && seriesB[j + 1].time <= pointA.time) j++;
      const candidates = [seriesB[j], seriesB[j + 1]].filter(Boolean);
      const nearest = candidates
        .map((pointB) => ({ pointB, diff: Math.abs(pointB.time - pointA.time) }))
        .sort((x, y) => x.diff - y.diff)[0];
      if (!nearest || nearest.diff > toleranceMs) continue;
      aligned.push({
        timestamp: pointA.timestamp,
        time: pointA.time,
        pointA,
        pointB: nearest.pointB,
        priceA: pointA.price,
        priceB: nearest.pointB.price,
      });
    }
    return aligned;
  }

  function calculateRelativeStrength(seriesA, seriesB, options) {
    const opts = options || {};
    const toleranceMs = opts.toleranceMs || 0;
    const minPoints = opts.minPoints || 3;
    const cleanA = normalizeSeries(seriesA);
    const cleanB = normalizeSeries(seriesB);
    const aligned = alignSeries(cleanA, cleanB, toleranceMs);
    if (aligned.length < minPoints) return [];

    const firstA = aligned[0].priceA;
    const firstB = aligned[0].priceB;
    if (!Number.isFinite(firstA) || !Number.isFinite(firstB) || firstA <= 0 || firstB <= 0) return [];

    return aligned.map((row) => {
      const normalizedA = (row.priceA / firstA) * 100;
      const normalizedB = (row.priceB / firstB) * 100;
      const relativeStrength = (normalizedA / normalizedB) * 100;
      const outperformancePct = relativeStrength - 100;
      return {
        timestamp: row.timestamp,
        priceA: row.priceA,
        priceB: row.priceB,
        normalizedA,
        normalizedB,
        relativeStrength,
        outperformancePct,
      };
    });
  }

  const api = {
    normalizeSeries,
    alignSeries,
    calculateRelativeStrength,
  };

  if (typeof module !== "undefined" && module.exports) {
    module.exports = api;
  }

  globalScope.CryptoAnalytics = api;
})(typeof globalThis !== "undefined" ? globalThis : window);
