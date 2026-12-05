export function Logo({ className }: { className?: string }) {
  return (
    <span className={className}>
      <span className="inline-flex items-center gap-2 font-semibold tracking-tight">
        <span
          aria-hidden
          className="flex size-6 items-center justify-center rounded-md bg-brand text-[11px] font-bold text-brand-foreground"
        >
          K
        </span>
        KonaSight
      </span>
    </span>
  );
}
