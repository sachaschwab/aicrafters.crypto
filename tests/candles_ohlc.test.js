const test = require("node:test");
const assert = require("node:assert/strict");

function aggregateCandle(prices) {
  if (!prices.length) return null;
  return {
    open: prices[0],
    high: Math.max(...prices),
    low: Math.min(...prices),
    close: prices[prices.length - 1],
  };
}

test("candlestick aggregation: open/high/low/close are computed correctly", () => {
  const candle = aggregateCandle([100, 105, 98, 102]);
  assert.equal(candle.open, 100);
  assert.equal(candle.high, 105);
  assert.equal(candle.low, 98);
  assert.equal(candle.close, 102);
});
