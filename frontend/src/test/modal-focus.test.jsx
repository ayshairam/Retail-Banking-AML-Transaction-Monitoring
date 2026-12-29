import { useState } from "react";
import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { describe, expect, it } from "vitest";
import { Modal, Textarea } from "../components/ui";

// Regression test: the dialog used to re-run its focus effect whenever the parent re-rendered (an inline
// onClose is a new function each render), which pulled focus out of the field after every keystroke.
function Harness() {
  const [open, setOpen] = useState(true);
  const [notes, setNotes] = useState("");
  return (
    <Modal open={open} onClose={() => setOpen(false)} title="Review AI draft">
      <Textarea aria-label="Reviewer notes" value={notes} onChange={(e) => setNotes(e.target.value)} />
    </Modal>
  );
}

describe("Modal", () => {
  it("keeps focus in a field while typing and deleting", async () => {
    const user = userEvent.setup();
    render(<Harness />);
    const field = screen.getByLabelText("Reviewer notes");
    await user.click(field);
    await user.keyboard("Checked against the ledger{Backspace}{Backspace}");
    expect(field).toHaveValue("Checked against the ledg");
    expect(field).toHaveFocus();
  });

  it("still closes on Escape with the latest onClose", async () => {
    const user = userEvent.setup();
    render(<Harness />);
    await user.keyboard("{Escape}");
    expect(screen.queryByRole("dialog")).not.toBeInTheDocument();
  });
});
