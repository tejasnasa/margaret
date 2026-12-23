export default function HomePage() {
  return (
    <main className="mx-auto flex min-h-screen w-full max-w-5xl flex-col justify-center gap-8 px-6 py-16">
      <p className="text-xs font-semibold tracking-[0.24em] text-terracotta uppercase">
        Practice studio
      </p>
      <h1 className="max-w-3xl font-display text-5xl leading-[1.05] text-ink sm:text-7xl">
        A respectful conversation starts with listening.
      </h1>
      <p className="max-w-2xl text-lg leading-relaxed text-ink/75">
        Practise talking with Margaret, 82, about something she is reluctant to do. She responds
        to how you approach her — and the conversation is yours to lead.
      </p>
      <div className="rounded-3xl border border-ink/10 bg-white/60 p-6 text-sm text-ink/70">
        The practice studio is being prepared. Voice sessions will open here.
      </div>
    </main>
  );
}
