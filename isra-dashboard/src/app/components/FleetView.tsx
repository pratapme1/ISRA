"use client";

import { Server } from "lucide-react";
import { formatDate } from "../lib/utils";
import type { EndpointRecord } from "../types";
import { StatusPill } from "./StatusPill";

export function FleetView({ endpoints }: { endpoints: EndpointRecord[] }) {
  return (
    <div className="space-y-6">
      <div>
        <p className="text-xs font-semibold uppercase tracking-[0.24em] text-textFaint">Fleet</p>
        <h3 className="mt-2 text-2xl font-semibold md:text-3xl">Endpoints</h3>
      </div>
      <div className="grid gap-4 md:grid-cols-2 xl:grid-cols-3">
        {endpoints.map((endpoint) => (
          <div key={endpoint.id} className="surface-card rounded-[28px] p-5">
            <div className="flex items-start justify-between gap-3">
              <div className="flex items-center gap-3">
                <div className="flex size-11 items-center justify-center rounded-2xl bg-brandSoft text-brand">
                  <Server className="size-5" />
                </div>
                <div>
                  <p className="font-semibold">{endpoint.hostname}</p>
                  <p className="text-sm text-muted">{endpoint.os_info || "Linux endpoint"}</p>
                </div>
              </div>
              <StatusPill label={endpoint.status} tone={endpoint.status === "online" ? "success" : "warning"} />
            </div>
            <div className="mt-5 grid grid-cols-2 gap-3 text-sm">
              <div className="rounded-2xl bg-surfaceInset p-3">
                <p className="text-xs uppercase tracking-[0.18em] text-textFaint">Artifacts</p>
                <p className="mt-2 text-xl font-semibold">{endpoint.artifact_count}</p>
              </div>
              <div className="rounded-2xl bg-surfaceInset p-3">
                <p className="text-xs uppercase tracking-[0.18em] text-textFaint">Created</p>
                <p className="mt-2 text-sm font-medium">{formatDate(endpoint.created_at)}</p>
              </div>
            </div>
          </div>
        ))}
      </div>
    </div>
  );
}
