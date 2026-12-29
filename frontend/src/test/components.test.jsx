import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { describe, expect, it, vi } from "vitest";
import AIUnavailable, { isAiUnavailable } from "../components/AIUnavailable";
import { DataTable, Markdown, RiskBadge } from "../components/ui";
import { PASSWORD_RULES } from "../pages/public/Register";

describe("UI components", () => {
  it("renders risk badges with level and score", () => {
    render(<RiskBadge level="CRITICAL" score={79} />);
    expect(screen.getByText(/Critical/)).toBeInTheDocument();
    expect(screen.getByText(/79/)).toBeInTheDocument();
  });

  it("shows an empty state and handles row clicks", async () => {
    const onClick = vi.fn();
    const { rerender } = render(<DataTable columns={[{ key: "a", label: "A" }]} rows={[]} />);
    expect(screen.getByText("No records found")).toBeInTheDocument();
    rerender(<DataTable columns={[{ key: "a", label: "A" }]} rows={[{ id: 1, a: "row one" }]} onRowClick={onClick} />);
    await userEvent.click(screen.getByText("row one"));
    expect(onClick).toHaveBeenCalledWith({ id: 1, a: "row one" });
  });

  it("renders AI markdown safely with citation tags", () => {
    render(<Markdown text={"## Summary\n- **Large** transfer [D1]\n<script>alert(1)</script>"} />);
    expect(screen.getByRole("heading", { name: "Summary" })).toBeInTheDocument();
    expect(screen.getByText("D1")).toBeInTheDocument();
    expect(document.querySelector("script")).toBeNull();
  });
});

describe("AI unavailable panel", () => {
  const err = { status: 503, code: "AI_UNAVAILABLE", message: "The AI service is not reachable.",
    details: { ai_status: { provider: "ollama", base_url: "http://x", model: "llama3.2:3b", action_required: "ollama pull llama3.2:3b" }, retrieved_sources: [{ tag: "D1", title: "Accounts", content: "balance 100" }] } };
  it("detects AI errors only", () => {
    expect(isAiUnavailable(err)).toBe(true);
    expect(isAiUnavailable({ status: 503, code: "DB_DOWN" })).toBe(false);
  });
  it("explains the fix and shows retrieved data, never fake text", () => {
    render(<AIUnavailable error={err} />);
    expect(screen.getByText(/no text was generated/)).toBeInTheDocument();
    expect(screen.getByText("ollama pull llama3.2:3b")).toBeInTheDocument();
    expect(screen.getByText("Accounts")).toBeInTheDocument();
  });
});

describe("password policy (mirrors the API)", () => {
  it.each([["short1!A", false], ["alllowercase1!", false], ["NoNumber!!aa", false], ["Strong@Pass123", true]])("%s → %s", (pw, ok) => {
    expect(PASSWORD_RULES.validate(pw) === true).toBe(ok);
  });
});
