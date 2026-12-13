"use client";

import { useParams, useRouter, useSearchParams } from "next/navigation";
import { Suspense, useState } from "react";
import { JobScreen } from "@/components/job/JobScreen";
import { ApiError, makeVariant } from "@/lib/api";
import { useJob } from "@/lib/useJob";

function JobPage() {
  const { id } = useParams<{ id: string }>();
  const fake = useSearchParams().get("fake") === "1";
  const router = useRouter();
  const { job, error, refresh } = useJob(id, fake);
  const [notice, setNotice] = useState<string | null>(null);

  async function onVariant(clipId: string) {
    if (fake) return setNotice("Variants need the real API.");
    try {
      await makeVariant(id, clipId);
      setNotice(null);
      await refresh();
    } catch (e) {
      setNotice(e instanceof ApiError ? e.message : "Couldn't make another version.");
    }
  }

  if (!job) {
    return (
      <div className="grid min-h-screen place-items-center text-sm text-muted">
        {error ? `Can't load job ${id}: ${error}` : "Loading…"}
      </div>
    );
  }
  return (
    <JobScreen
      job={job}
      notice={notice ?? (error ? `Connection problem: ${error}. Retrying…` : null)}
      onEdit={(clipId) => router.push(`/jobs/${id}/edit/${clipId}${fake ? "?fake=1" : ""}`)}
      onVariant={onVariant}
      onChanged={() => void refresh()}
    />
  );
}

export default function Page() {
  return (
    <Suspense>
      <JobPage />
    </Suspense>
  );
}
