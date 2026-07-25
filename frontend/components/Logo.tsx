export function Logo({ size = 32, withWordmark = true }: { size?: number; withWordmark?: boolean }) {
  return (
    <div className="flex items-center gap-2.5 select-none">
      <svg width={size} height={size} viewBox="0 0 48 48" fill="none" xmlns="http://www.w3.org/2000/svg">
        <rect width="48" height="48" rx="12" fill="#111113" />
        {/* Route/road mark: a mile-marker chevron over a road line */}
        <path d="M9 30 L24 9 L39 30" stroke="#F5B301" strokeWidth="4.2" strokeLinecap="round" strokeLinejoin="round" fill="none" />
        <path d="M14 39 L24 24 L34 39" stroke="#F5B301" strokeWidth="4.2" strokeLinecap="round" strokeLinejoin="round" fill="none" opacity="0.55" />
      </svg>
      {withWordmark && (
        <span className="font-heading font-bold text-xl tracking-tight text-white">
          Net<span className="text-amber">Mile</span>
        </span>
      )}
    </div>
  );
}
