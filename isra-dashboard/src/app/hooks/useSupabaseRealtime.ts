"use client";

import { useEffect, useRef } from "react";
import type { JobRecord } from "../types";

export function useSupabaseRealtime(onJobUpdate: (updated: JobRecord) => void) {
  const callbackRef = useRef(onJobUpdate);
  callbackRef.current = onJobUpdate;

  useEffect(() => {
    if (!process.env.NEXT_PUBLIC_SUPABASE_URL) return;

    let cancelled = false;
    let removeChannel: (() => void) | null = null;

    import("@/lib/supabase").then(({ supabase }) => {
      if (cancelled) return;

      const channel = supabase
        .channel("isra_job_changes")
        // eslint-disable-next-line @typescript-eslint/no-explicit-any
        .on("postgres_changes" as any, { event: "*", schema: "isra", table: "removal_tasks" }, (payload: any) => {
          if (payload.new && typeof payload.new === "object" && "id" in payload.new) {
            callbackRef.current(payload.new as JobRecord);
          }
        })
        .subscribe();

      removeChannel = () => { void supabase.removeChannel(channel); };

      // If unmounted before import resolved, clean up immediately
      if (cancelled) removeChannel();
    });

    return () => {
      cancelled = true;
      removeChannel?.();
    };
  }, []);
}
