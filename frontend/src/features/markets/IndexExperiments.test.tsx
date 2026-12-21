import { renderToStaticMarkup } from "react-dom/server";
import { expect, it } from "vitest";
import { IndexExperiments, type Study } from "./IndexExperiments";

it("keeps unverified gaps and unfilled cases separate from returns", () => {
  const row:Study["runs"][number] = {
    rule:"trend", exit:"adaptive", minutes:15, sessions:1, recent:0, closed:0,
    wins:0, gaps:1, net:0, stress:0, fees:0, drawdown:0, correct:0,
    misses:1, conflicts:1, status:"Incomplete quotes", sides:{}
  };
  const html=renderToStaticMarkup(<IndexExperiments study={{at:null,runs:[row,{...row,minutes:5,rule:"reclaim"}]}}/>);
  expect(html).toContain("Paper only");
  expect(html).toContain("Incomplete quotes");
  expect(html).toContain("1 unverified");
  expect(html).toContain("Trend acceleration");
  expect(html).not.toContain("Pullback recovery");
  expect(html).not.toContain("NaN");
  expect(html).not.toContain("BUY");
});
