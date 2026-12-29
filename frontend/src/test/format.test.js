import { describe, expect, it } from "vitest";
import { compactMoney, maskAccount, money, pct, titleCase } from "../utils/format";

describe("format helpers", () => {
  it("formats rupees with Indian grouping", () => {
    expect(money(1234567.5)).toBe("₹12,34,567.50");
    expect(money(null)).toBe("—");
  });
  it("compacts large amounts into lakh and crore", () => {
    expect(compactMoney(15305594)).toMatch(/Cr/);
    expect(compactMoney(250000)).toMatch(/L/);
  });
  it("handles titles, percentages and masking", () => {
    expect(titleCase("CONFIRMED_SUSPICIOUS")).toBe("Confirmed Suspicious");
    expect(pct(0.1234)).toBe("12.3%");
    expect(maskAccount("731000000014")).toBe("•••• 0014");
  });
});
