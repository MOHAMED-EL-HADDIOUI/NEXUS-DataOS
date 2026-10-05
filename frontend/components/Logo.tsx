"use client";

// NEXUS mark: nodes converging on one point — a nexus. Self-colored so it
// renders identically in light and dark themes (vector-only, no emoji).
export function NexusMark({size = 32}: {size?: number}) {
  return (
    <svg width={size} height={size} viewBox="0 0 48 48" role="img" aria-label="NEXUS DataOS logo">
      <defs>
        <linearGradient id="nx-bg" x1="0" y1="0" x2="1" y2="1">
          <stop offset="0" stopColor="#1e40af" />
          <stop offset="1" stopColor="#3b82f6" />
        </linearGradient>
      </defs>
      <rect x="2" y="2" width="44" height="44" rx="12" fill="url(#nx-bg)" />
      <g stroke="#ffffff" strokeOpacity="0.75" strokeWidth="2.5" strokeLinecap="round">
        <line x1="24" y1="24" x2="24" y2="11" />
        <line x1="24" y1="24" x2="12" y2="35" />
        <line x1="24" y1="24" x2="36" y2="35" />
      </g>
      <circle cx="24" cy="11" r="3.6" fill="#ffffff" />
      <circle cx="12" cy="35" r="3.6" fill="#ffffff" />
      <circle cx="36" cy="35" r="3.6" fill="#ffffff" />
      <circle cx="24" cy="24" r="5" fill="#d97706" stroke="#ffffff" strokeWidth="2" />
    </svg>
  );
}

export default function Logo({size = 32, withWordmark = true}: {size?: number; withWordmark?: boolean}) {
  return (
    <span style={{display: "inline-flex", alignItems: "center", gap: 10}}>
      <NexusMark size={size} />
      {withWordmark && (
        <span style={{fontWeight: 800, fontSize: size * 0.52, letterSpacing: "0.01em", lineHeight: 1}}>
          NEXUS <span style={{fontWeight: 300, opacity: 0.75}}>DataOS</span>
        </span>
      )}
    </span>
  );
}
