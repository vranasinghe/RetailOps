"use client";

import { useRouter } from "next/navigation";
import { useEffect } from "react";

import { Shell, useSession } from "@/components/shell";
import { LoadingBlock } from "@/components/ui/states";

export default function ConsoleLayout({ children }: { children: React.ReactNode }) {
  const session = useSession();
  const router = useRouter();

  useEffect(() => {
    if (session.isError) router.replace("/login");
  }, [session.isError, router]);

  if (session.isLoading) {
    return (
      <div className="p-8">
        <LoadingBlock label="Checking the session" />
      </div>
    );
  }
  if (!session.data) return null;
  return <Shell user={session.data}>{children}</Shell>;
}
