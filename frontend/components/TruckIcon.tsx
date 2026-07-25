export function TruckIcon({ size = 16 }: { size?: number }) {
  return (
    <svg width={size} height={size} viewBox="0 0 24 24" fill="none" xmlns="http://www.w3.org/2000/svg" className="shrink-0">
      {/* trailer */}
      <rect x="1" y="7" width="11" height="8" rx="1.5" fill="#E5E7EB" stroke="#9CA3AF" strokeWidth="0.5" />
      <line x1="1" y1="10" x2="12" y2="10" stroke="#9CA3AF" strokeWidth="0.5" />
      {/* cab */}
      <path d="M12 9h4.5l2.5 3v3H12V9z" fill="#14B8A6" />
      <rect x="15.5" y="10.3" width="2.3" height="2" rx="0.3" fill="#BFF3EC" />
      {/* wheels */}
      <circle cx="4.5" cy="16" r="1.6" fill="#1F2937" />
      <circle cx="4.5" cy="16" r="0.6" fill="#9CA3AF" />
      <circle cx="10" cy="16" r="1.6" fill="#1F2937" />
      <circle cx="10" cy="16" r="0.6" fill="#9CA3AF" />
      <circle cx="16.5" cy="16" r="1.6" fill="#1F2937" />
      <circle cx="16.5" cy="16" r="0.6" fill="#9CA3AF" />
    </svg>
  );
}
