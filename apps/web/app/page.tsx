"use client";

import { useRouter } from "next/navigation";
import { NewJobForm } from "@/components/newjob/NewJobForm";

export default function NewJobPage() {
  const router = useRouter();
  return <NewJobForm onCreated={(id) => router.push(`/jobs/${id}`)} />;
}
