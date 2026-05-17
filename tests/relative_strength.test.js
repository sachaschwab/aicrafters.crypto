const test = require("node:test");
const assert = require("node:assert/strict");
const { calculateRelativeStrength } = require("../static/js/analytics.js");

test("relative strength: A 100->110 vs B 100->100 yields +10%", () => {
  const seriesA = [
    { timestamp: "2024-01-01T00:00:00Z", price: 100 },
    { timestamp: "2024-01-01T01:00:00Z", price: 110 },
  ];
  const seriesB = [
    { timestamp: "2024-01-01T00:00:00Z", price: 100 },
    { timestamp: "2024-01-01T01:00:00Z", price: 100 },
  ];
  const out = calculateRelativeStrength(seriesA, seriesB, { minPoints: 2 });
  const last = out[out.length - 1];
  assert.equal(Number(last.relativeStrength.toFixed(6)), 110);
  assert.equal(Number(last.outperformancePct.toFixed(6)), 10);
});

test("relative strength: A 100->90 vs B 100->100 yields -10%", () => {
  const seriesA = [
    { timestamp: "2024-01-01T00:00:00Z", price: 100 },
    { timestamp: "2024-01-01T01:00:00Z", price: 90 },
  ];
  const seriesB = [
    { timestamp: "2024-01-01T00:00:00Z", price: 100 },
    { timestamp: "2024-01-01T01:00:00Z", price: 100 },
  ];
  const out = calculateRelativeStrength(seriesA, seriesB, { minPoints: 2 });
  const last = out[out.length - 1];
  assert.equal(Number(last.relativeStrength.toFixed(6)), 90);
  assert.equal(Number(last.outperformancePct.toFixed(6)), -10);
});

test("relative strength: equivalent performance yields 100 and 0%", () => {
  const seriesA = [
    { timestamp: "2024-01-01T00:00:00Z", price: 100 },
    { timestamp: "2024-01-01T01:00:00Z", price: 110 },
  ];
  const seriesB = [
    { timestamp: "2024-01-01T00:00:00Z", price: 200 },
    { timestamp: "2024-01-01T01:00:00Z", price: 220 },
  ];
  const out = calculateRelativeStrength(seriesA, seriesB, { minPoints: 2 });
  const last = out[out.length - 1];
  assert.equal(Number(last.relativeStrength.toFixed(6)), 100);
  assert.equal(Number(last.outperformancePct.toFixed(6)), 0);
});

test("relative strength: tolerance alignment works for non-matching timestamps", () => {
  const seriesA = [
    { timestamp: "2024-01-01T00:00:00Z", price: 100 },
    { timestamp: "2024-01-01T01:00:00Z", price: 101 },
  ];
  const seriesB = [
    { timestamp: "2024-01-01T00:10:00Z", price: 200 },
    { timestamp: "2024-01-01T01:10:00Z", price: 202 },
  ];
  const out = calculateRelativeStrength(seriesA, seriesB, {
    minPoints: 2,
    toleranceMs: 15 * 60 * 1000,
  });
  assert.equal(out.length, 2);
});
