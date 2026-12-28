export default function Sparkline({ points = [24, 30, 28, 38, 34, 48, 44, 58], color = 'var(--ink)', height = 30 }) {
  const width = 120;
  const max = Math.max(...points, 1);
  const min = Math.min(...points, 0);
  const span = Math.max(1, max - min);
  const coords = points.map((p, i) => {
    const x = (i / Math.max(1, points.length - 1)) * width;
    const y = height - 4 - ((p - min) / span) * (height - 8);
    return `${x.toFixed(1)},${y.toFixed(1)}`;
  });
  return (
    <svg width="100%" height={height} viewBox={`0 0 ${width} ${height}`}>
      <path d={`M ${coords.join(' L ')}`} fill="none" stroke={color} strokeWidth="2" />
    </svg>
  );
}
