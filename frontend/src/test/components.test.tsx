import { fireEvent, render, screen } from "@testing-library/react";
import ProfileHeatmap from "../components/ProfileHeatmap";
import SalesChart from "../components/SalesChart";
import StatusTag from "../components/StatusTag";
import UpliftChart from "../components/UpliftChart";
import { product, segmentation, series } from "./fixtures";

test("sales chart marks anomalies and promotions and describes itself", () => {
  const { container } = render(<SalesChart series={series} title="Bread weekly units" showPromos showTable={false} />);
  expect(screen.getByRole("img")).toHaveAccessibleName(/26 weeks, 1 unusual week flagged/);
  expect(screen.getByText("▲ ANOMALY")).toBeInTheDocument();
  expect(container.querySelectorAll(".promo-band")).toHaveLength(1);
  expect(container.querySelectorAll(".anomaly-dot")).toHaveLength(1);
});

test("sales chart keyboard navigation shows the tooltip", () => {
  render(<SalesChart series={series} title="Bread" showPromos showTable={false} />);
  const chart = screen.getByRole("img");
  fireEvent.keyDown(chart, { key: "ArrowLeft" });
  expect(screen.getByRole("status")).toHaveTextContent("26 Jun");
});

test("sales chart table view has every week", () => {
  render(<SalesChart series={series} title="Bread" showPromos showTable />);
  expect(screen.getAllByRole("row")).toHaveLength(27);
  expect(screen.getByText("Anomaly")).toBeInTheDocument();
  expect(screen.getByText("Promotion, 25% off")).toBeInTheDocument();
});

test("uplift chart: a filled dot only when the interval is on one side of zero", () => {
  const products = [product("a", [0.3, 0.1, 0.5]), product("b", [0.02, -0.1, 0.14]), product("c", null)];
  const onSelect = vi.fn();
  const { container } = render(<UpliftChart products={products} selected="a" onSelect={onSelect} />);
  expect(container.querySelectorAll(".uplift-row")).toHaveLength(2);           // no row for no promotions
  expect(screen.getByRole("button", { name: /Product b.*inconclusive/ })).toBeInTheDocument();
  expect(container.querySelectorAll(".ci-dot.is-open")).toHaveLength(1);
  fireEvent.click(screen.getByRole("button", { name: /Product b/ }));
  expect(onSelect).toHaveBeenCalledWith("b");
});

test("status tags carry an icon and a word", () => {
  render(<StatusTag status={{ kind: "anomaly", label: "Anomaly" }} />);
  expect(screen.getByText("Anomaly")).toHaveClass("status-anomaly");
  expect(screen.getByText("▲", { exact: false })).toBeInTheDocument();
});

test("heatmap prints every value so colour is never the only cue", () => {
  render(<ProfileHeatmap seg={segmentation} />);
  expect(screen.getByText("1.6×")).toBeInTheDocument();
  expect(screen.getByText("0.4×")).toBeInTheDocument();
  expect(screen.getByRole("rowheader", { name: "Family weekly shop" })).toBeInTheDocument();
});
