import { fireEvent, render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { afterEach, describe, expect, it, vi } from "vitest";
import { SupportDialog } from "@/components/support-dialog";

afterEach(() => {
  vi.restoreAllMocks();
});

function renderDialog(overrides: { onClose?: () => void; onEndPractice?: () => void; ending?: boolean } = {}) {
  const onClose = overrides.onClose ?? vi.fn();
  const onEndPractice = overrides.onEndPractice ?? vi.fn();
  const view = render(
    <SupportDialog
      onClose={onClose}
      onEndPractice={onEndPractice}
      ending={overrides.ending ?? false}
    />,
  );
  return { ...view, onClose, onEndPractice };
}

describe("SupportDialog", () => {
  it("is a labelled modal dialog with trainer and emergency guidance", () => {
    renderDialog();
    const dialog = screen.getByRole("dialog");
    expect(dialog).toHaveAttribute("aria-modal", "true");
    expect(dialog).toHaveAccessibleName(/let's pause here/i);
    expect(dialog).toHaveAccessibleDescription(/you've chosen to pause/i);
    expect(screen.getByText(/your course trainer/i)).toBeInTheDocument();
    expect(screen.getByText(/your course handbook/i)).toBeInTheDocument();
    expect(screen.getByText(/local emergency services or a crisis line/i)).toBeInTheDocument();
  });

  it("focuses the close button on open and closes with Escape", async () => {
    const { onClose } = renderDialog();
    const closeButton = screen.getByRole("button", { name: /close pause and support/i });
    expect(closeButton).toHaveFocus();

    fireEvent.keyDown(document, { key: "Escape" });
    expect(onClose).toHaveBeenCalledTimes(1);
  });

  it("wraps keyboard focus inside the dialog", () => {
    renderDialog();
    const closeButton = screen.getByRole("button", { name: /close pause and support/i });
    const endButton = screen.getByRole("button", { name: /end practice and see support/i });

    endButton.focus();
    fireEvent.keyDown(document, { key: "Tab" });
    expect(closeButton).toHaveFocus();

    fireEvent.keyDown(document, { key: "Tab", shiftKey: true });
    expect(endButton).toHaveFocus();
  });

  it("lets the student return to practice or end for support", async () => {
    const user = userEvent.setup();
    const { onClose, onEndPractice } = renderDialog();

    await user.click(screen.getByRole("button", { name: /i'm okay — return to practice/i }));
    expect(onClose).toHaveBeenCalledTimes(1);

    await user.click(screen.getByRole("button", { name: /end practice and see support/i }));
    expect(onEndPractice).toHaveBeenCalledTimes(1);
  });

  it("closes when the backdrop is clicked and disables actions while ending", async () => {
    const user = userEvent.setup();
    const first = renderDialog();
    fireEvent.mouseDown(screen.getByRole("presentation"));
    expect(first.onClose).toHaveBeenCalledTimes(1);
    first.unmount();

    const ending = renderDialog({ ending: true });
    expect(screen.getByRole("button", { name: /ending practice/i })).toBeDisabled();
    expect(screen.getByRole("button", { name: /i'm okay/i })).toBeDisabled();
    fireEvent.mouseDown(screen.getByRole("presentation"));
    expect(ending.onClose).not.toHaveBeenCalled();

    await user.keyboard("{Escape}");
    expect(ending.onClose).not.toHaveBeenCalled();
  });
});
