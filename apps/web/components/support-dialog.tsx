"use client";

import { useEffect, useRef } from "react";
import { HeartHandshake, LifeBuoy, PhoneCall, X } from "lucide-react";
import { EMERGENCY_NOTE, TRAINER_CONTACT, TRAINER_NAME } from "@/lib/constants";

interface SupportDialogProps {
  onClose: () => void;
  onEndPractice: () => void;
  ending?: boolean;
}

export function SupportDialog({ onClose, onEndPractice, ending = false }: SupportDialogProps) {
  const dialogRef = useRef<HTMLDivElement>(null);
  const closeRef = useRef<HTMLButtonElement>(null);

  useEffect(() => {
    const previous = document.activeElement instanceof HTMLElement ? document.activeElement : null;
    closeRef.current?.focus();
    return () => {
      previous?.focus?.();
    };
  }, []);

  useEffect(() => {
    function handleKeyDown(event: KeyboardEvent) {
      if (event.key === "Escape") {
        event.preventDefault();
        if (!ending) onClose();
        return;
      }

      if (event.key !== "Tab") return;
      const focusable = dialogRef.current?.querySelectorAll<HTMLElement>(
        'button:not([disabled]), [href], input:not([disabled]), select:not([disabled]), textarea:not([disabled]), [tabindex]:not([tabindex="-1"])',
      );
      if (!focusable || focusable.length === 0) return;

      const first = focusable[0]!;
      const last = focusable[focusable.length - 1]!;
      if (event.shiftKey && document.activeElement === first) {
        event.preventDefault();
        last.focus();
      } else if (!event.shiftKey && document.activeElement === last) {
        event.preventDefault();
        first.focus();
      }
    }

    document.addEventListener("keydown", handleKeyDown);
    return () => document.removeEventListener("keydown", handleKeyDown);
  }, [ending, onClose]);

  return (
    <div
      className="fixed inset-0 z-50 flex items-end justify-center overflow-y-auto bg-forest-deep/45 p-3 backdrop-blur-[2px] sm:items-center sm:p-6"
      role="presentation"
      onMouseDown={(event) => {
        if (event.target === event.currentTarget && !ending) onClose();
      }}
    >
      <div
        ref={dialogRef}
        role="dialog"
        aria-modal="true"
        aria-labelledby="support-dialog-heading"
        aria-describedby="support-dialog-description"
        className="paper-panel relative w-full max-w-xl animate-fade-up p-5 sm:p-7"
      >
        <button
          ref={closeRef}
          type="button"
          className="btn-quiet absolute right-3 top-3 h-9 w-9 rounded-full p-0"
          onClick={onClose}
          aria-label="Close pause and support options"
          disabled={ending}
        >
          <X aria-hidden="true" className="h-4 w-4" />
        </button>

        <div className="flex items-center gap-3 text-terracotta">
          <span className="flex h-11 w-11 items-center justify-center rounded-full border border-terracotta/30 bg-terracotta/10">
            <HeartHandshake aria-hidden="true" className="h-5 w-5" />
          </span>
          <div>
            <p className="eyebrow text-terracotta">Pause and support</p>
            <h2
              id="support-dialog-heading"
              className="mt-1 font-display text-3xl leading-tight text-forest-deep"
            >
              Let&apos;s pause here.
            </h2>
          </div>
        </div>

        <p id="support-dialog-description" className="mt-4 text-[0.95rem] leading-relaxed text-ink/75">
          You&apos;ve chosen to pause. The role-play audio is quiet and your microphone is muted.
          There is no penalty for stopping, and you do not have to finish today.
        </p>

        <div className="mt-5 rounded-2xl border border-terracotta/20 bg-terracotta/[0.06] p-4">
          <div className="flex items-start gap-3">
            <LifeBuoy aria-hidden="true" className="mt-0.5 h-5 w-5 shrink-0 text-terracotta-deep" />
            <div className="text-sm leading-relaxed text-ink/80">
              <p className="font-semibold text-forest-deep">Talk it through with {TRAINER_NAME}</p>
              <p className="mt-1">
                Contact: <span className="font-medium text-ink">{TRAINER_CONTACT}</span>. Tell them
                this practice brought up something difficult, and ask for a moment to debrief with
                them.
              </p>
              <p className="mt-3 flex items-start gap-2 text-ink/70">
                <PhoneCall aria-hidden="true" className="mt-0.5 h-4 w-4 shrink-0 text-terracotta-deep" />
                <span>{EMERGENCY_NOTE}</span>
              </p>
            </div>
          </div>
        </div>

        <div className="mt-6 flex flex-col-reverse gap-3 sm:flex-row sm:justify-end">
          <button
            type="button"
            className="btn-secondary w-full sm:w-auto"
            onClick={onClose}
            disabled={ending}
          >
            I&apos;m okay — return to practice
          </button>
          <button
            type="button"
            className="btn-primary w-full sm:w-auto"
            onClick={onEndPractice}
            disabled={ending}
          >
            {ending ? "Ending practice…" : "End practice and see support"}
          </button>
        </div>
      </div>
    </div>
  );
}
