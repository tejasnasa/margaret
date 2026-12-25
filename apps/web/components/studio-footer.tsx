import { PRACTICE_DISCLAIMER } from "@/lib/constants";

export function StudioFooter() {
  return (
    <footer className="mx-auto mt-14 flex w-full max-w-[88rem] flex-col gap-2 border-t border-forest/10 px-4 py-6 text-xs leading-relaxed text-ink/55 sm:flex-row sm:items-center sm:justify-between sm:px-7 lg:px-10">
      <p>{PRACTICE_DISCLAIMER}</p>
      <p className="shrink-0 font-medium tracking-wide text-ink/50">
        Local-first · No real patient data
      </p>
    </footer>
  );
}
