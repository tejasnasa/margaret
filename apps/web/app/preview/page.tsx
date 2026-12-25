import { notFound } from "next/navigation";
import { PreviewStudio, type PreviewMode } from "@/app/preview/preview-studio";

export const dynamic = "force-dynamic";

const PREVIEW_MODES: readonly PreviewMode[] = ["live", "coach", "support"];

export default async function PreviewPage({
  searchParams,
}: {
  searchParams: Promise<{ state?: string }>;
}) {
  const enabled = process.env.NODE_ENV === "development" || process.env.ENABLE_UI_PREVIEW === "1";
  if (!enabled) notFound();

  const { state } = await searchParams;
  const initialMode = PREVIEW_MODES.includes(state as PreviewMode)
    ? (state as PreviewMode)
    : "live";

  return <PreviewStudio initialMode={initialMode} />;
}
