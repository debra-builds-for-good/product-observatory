import { fmt, niceMax, pct, pts, shortNum } from "../format";

test("formats numbers the way the insights do", () => {
  expect(fmt(1234.6)).toBe("1,235");
  expect(pct(0.1234)).toBe("+12.3%");
  expect(pct(-0.05, 0)).toBe("-5%");
  expect(pct(0)).toBe("0.0%");
  expect(pts(2.54)).toBe("+2.5 pts");
  expect(shortNum(2500)).toBe("2.5k");
});

test("niceMax rounds an axis up to the nearest round step", () => {
  expect(niceMax(1130)).toBe(1200);
  expect(niceMax(95)).toBe(100);
  expect(niceMax(1450)).toBe(1600);
  expect(niceMax(0)).toBe(4);
});
