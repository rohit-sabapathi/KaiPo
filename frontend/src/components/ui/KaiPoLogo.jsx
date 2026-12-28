export default function KaiPoLogo({ size = 32, className = '' }) {
  return (
    <svg
      width={size}
      height={size}
      viewBox="0 0 40 40"
      fill="none"
      xmlns="http://www.w3.org/2000/svg"
      className={className}
      aria-label="KaiPo logo"
    >
      <defs>
        <linearGradient id="kaipo-bg" x1="0" y1="0" x2="40" y2="40" gradientUnits="userSpaceOnUse">
          <stop offset="0%" stopColor="#14181D" />
          <stop offset="100%" stopColor="#09090B" />
        </linearGradient>
        <linearGradient id="kaipo-beam" x1="15" y1="20" x2="30" y2="9" gradientUnits="userSpaceOnUse">
          <stop offset="0%" stopColor="#06B6D4" />
          <stop offset="100%" stopColor="#67E8F9" />
        </linearGradient>
        <linearGradient id="kaipo-check" x1="15" y1="20" x2="30" y2="31" gradientUnits="userSpaceOnUse">
          <stop offset="0%" stopColor="#10B981" />
          <stop offset="100%" stopColor="#34D399" />
        </linearGradient>
      </defs>

      {/* Obsidian squircle frame */}
      <rect x="1" y="1" width="38" height="38" rx="10" fill="url(#kaipo-bg)" stroke="rgba(255,255,255,0.16)" strokeWidth="1.2" />

      {/* Subtle forensic baseline crosshair tick */}
      <line x1="7" y1="20" x2="10.5" y2="20" stroke="rgba(255,255,255,0.2)" strokeWidth="1.5" strokeLinecap="round" />

      {/* Ledger spine (vertical truth pillar of K) */}
      <rect x="11.5" y="9" width="3.8" height="22" rx="1.9" fill="#F4F4F5" />

      {/* Upper K diagonal: electric cyan AI scan beam */}
      <path
        d="M17.2 19.4L27.8 9.8"
        stroke="url(#kaipo-beam)"
        strokeWidth="3.8"
        strokeLinecap="round"
      />

      {/* Lower K diagonal: emerald verified-math vector */}
      <path
        d="M17.2 20.6L27.8 30.2"
        stroke="url(#kaipo-check)"
        strokeWidth="3.8"
        strokeLinecap="round"
      />

      {/* Verification node dot at the divergence apex */}
      <circle cx="29.2" cy="9.8" r="2" fill="#22D3EE" />
      <circle cx="29.2" cy="30.2" r="2" fill="#10B981" />
    </svg>
  );
}
