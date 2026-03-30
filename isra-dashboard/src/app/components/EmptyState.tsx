import { Package2 } from "lucide-react";

export function EmptyState({ title, description }: { title: string; description: string }) {
  return (
    <div className="surface-card rounded-[28px] px-6 py-12 text-center">
      <div className="mx-auto flex size-14 items-center justify-center rounded-3xl bg-brandSoft text-brand">
        <Package2 className="size-6" />
      </div>
      <h4 className="mt-4 text-xl font-semibold">{title}</h4>
      <p className="mx-auto mt-2 max-w-xl text-sm text-muted">{description}</p>
    </div>
  );
}

export function EmptyInlineState({ title, description }: { title: string; description: string }) {
  return (
    <div className="rounded-2xl border border-dashed border-borderStrong bg-surface px-4 py-5">
      <p className="font-medium">{title}</p>
      <p className="mt-1 text-sm text-muted">{description}</p>
    </div>
  );
}
