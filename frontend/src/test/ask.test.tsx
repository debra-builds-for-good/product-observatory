import { fireEvent, render, screen } from "@testing-library/react";
import { api } from "../api";
import AskView from "../views/AskView";
import type { AskResponse } from "../types";

const reply: AskResponse = {
  id: 7, question: "Did the berries promo work?", answer: "Uplift was +0.4%, so the result is inconclusive.",
  mode: "offline", model: null, asked_at: "2026-12-22T10:00:00Z", ungrounded_numbers: ["48"],
  trace: [{ step: 0, tool: "get_product_report", input: { product_id: "berry" }, result: { name: "Frozen Mixed Berries" } }],
};

beforeEach(() => {
  vi.spyOn(api, "askHistory").mockResolvedValue([]);
  vi.spyOn(api, "ask").mockResolvedValue(reply);
});

test("asks a question, shows the answer, the lookups and any unsupported figure", async () => {
  render(<AskView health={null} />);
  fireEvent.change(screen.getByLabelText("Your question"), { target: { value: "Did the berries promo work?" } });
  fireEvent.click(screen.getByRole("button", { name: "Ask" }));
  expect(await screen.findByText(/so the result is inconclusive/)).toBeInTheDocument();
  expect(api.ask).toHaveBeenCalledWith("Did the berries promo work?", true);   // no Claude available -> router
  expect(screen.getByRole("note")).toHaveTextContent("48");
  fireEvent.click(screen.getByRole("button", { name: /Data looked up/ }));
  expect(screen.getByText("Read product report")).toBeInTheDocument();
});

test("the Ask button waits for a real question", () => {
  render(<AskView health={null} />);
  expect(screen.getByRole("button", { name: "Ask" })).toBeDisabled();
});
