export default function KaiPoLogo({ size = 30 }) {
  return (
    <svg
      width={size}
      height={size}
      viewBox="0 0 40 40"
      fill="none"
      xmlns="http://www.w3.org/2000/svg"
      aria-label="KaiPo logo"
    >
      <rect x="0" y="0" width="40" height="40" fill="#0A0A0A" />
      <rect x="9" y="8" width="5.5" height="24" fill="#FFFFFF" />
      <path d="M16 19.5L28 8H33L20.5 20L33 32H28L16 20.5V19.5Z" fill="#E11D2E" />
    </svg>
  );
}
