import { ArrowLeft } from "lucide-react";

interface StudioHeaderProps {
  context?: string;
  onExit?: () => void;
  exitLabel?: string;
}

export function StudioHeader({
  context,
  onExit,
  exitLabel = "Back to welcome",
}: StudioHeaderProps) {
  return (
    <header className="studio-header mx-auto flex w-full max-w-[88rem] items-center justify-between gap-4 px-4 py-5 sm:px-7 lg:px-10">
      <div className="flex min-w-0 items-center gap-3">
        <span className="brand-mark" aria-hidden="true">
          <svg viewBox="0 0 32 32" className="h-5 w-5" fill="none">
            <path
              d="M16 26c0-6 2-11 8-15"
              stroke="currentColor"
              strokeWidth="1.6"
              strokeLinecap="round"
            />
            <path
              d="M16 26c-.5-5-3-9-9-12"
              stroke="currentColor"
              strokeWidth="1.6"
              strokeLinecap="round"
            />
            <path
              d="M18.5 17.2c1.2-3.4 4.2-5.5 8.3-6-.3 4-2.6 6.8-6.8 7.3"
              fill="currentColor"
              opacity=".84"
            />
            <path
              d="M13.4 18.4c-1.8-2.5-4.6-3.6-7.9-3.3 1.2 3 3.8 4.6 7.2 4.4"
              fill="currentColor"
              opacity=".62"
            />
            <circle cx="16" cy="11" r="5.2" fill="#b45f3f" />
            <path
              d="M13.2 11c1.6-1.7 3.8-1.8 5.6 0-1.6 1.8-3.8 1.9-5.6 0Z"
              fill="#f4d6c3"
              opacity=".86"
            />
          </svg>
        </span>
        <div className="min-w-0">
          <p className="whitespace-nowrap font-display text-[1.05rem] leading-none tracking-[-0.01em] text-forest sm:text-xl">
            Willow House
          </p>
          <p className="eyebrow mt-1 whitespace-nowrap text-[0.6rem] text-ink/55">
            Practice studio
          </p>
        </div>
      </div>

      <div className="flex shrink-0 items-center gap-2 sm:gap-3">
        {context ? (
          <span className="hidden max-w-[18rem] sm:block">
            <span className="tag-chip max-w-[18rem] truncate" data-tone="forest">
              <span
                aria-hidden="true"
                className="inline-block h-1.5 w-1.5 rounded-full bg-current opacity-70"
              />
              {context}
            </span>
          </span>
        ) : null}
        {onExit ? (
          <button type="button" className="btn-quiet" onClick={onExit}>
            <ArrowLeft aria-hidden="true" className="h-4 w-4" />
            {exitLabel}
          </button>
        ) : null}
      </div>
    </header>
  );
}
