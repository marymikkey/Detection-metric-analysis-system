import { useRef, useEffect } from 'react';

const GRID = 35;
const ACCENT_RGB = '129,140,248';
const SZ = 400;      // internal canvas resolution (square)
const LABEL_H = 18;  // bottom strip for x-axis labels
const PLOT = SZ - LABEL_H; // square plot area: PLOT × PLOT

/* ── Real data ───────────────────────────────────────────────────────────── */

function drawReal(ctx, centers) {
  // Background
  ctx.fillStyle = '#080a14';
  ctx.fillRect(0, 0, SZ, SZ);

  // ── Density binning ──────────────────────────────────────────────────────
  const bins = Array.from({ length: GRID }, () => new Array(GRID).fill(0));
  centers.forEach(pt => {
    const x = Array.isArray(pt) ? pt[0] : pt.x;
    const y = Array.isArray(pt) ? pt[1] : pt.y;
    bins[Math.min(Math.floor(y * GRID), GRID - 1)]
        [Math.min(Math.floor(x * GRID), GRID - 1)]++;
  });
  const maxBin = Math.max(...bins.flat(), 1);

  // ── Draw density cells ───────────────────────────────────────────────────
  const cell = PLOT / GRID;
  for (let row = 0; row < GRID; row++) {
    for (let col = 0; col < GRID; col++) {
      const count = bins[row][col];
      if (count === 0) continue;
      const alpha = 0.05 + Math.sqrt(count / maxBin) * 0.93;
      ctx.fillStyle = `rgba(${ACCENT_RGB},${alpha.toFixed(3)})`;
      ctx.fillRect(col * cell, row * cell, cell, cell);
    }
  }

  // ── Draw individual points on top ────────────────────────────────────────
  ctx.globalAlpha = 0.42;
  ctx.fillStyle = '#ffffff';
  centers.forEach(pt => {
    const x = Array.isArray(pt) ? pt[0] : pt.x;
    const y = Array.isArray(pt) ? pt[1] : pt.y;
    ctx.beginPath();
    ctx.arc(x * PLOT, y * PLOT, 2, 0, Math.PI * 2);
    ctx.fill();
  });
  ctx.globalAlpha = 1;

  // ── Guide grid lines ─────────────────────────────────────────────────────
  ctx.strokeStyle = 'rgba(255,255,255,.08)'; ctx.lineWidth = .5;
  [.25, .5, .75].forEach(v => {
    ctx.beginPath(); ctx.moveTo(v * PLOT, 0); ctx.lineTo(v * PLOT, PLOT); ctx.stroke();
    ctx.beginPath(); ctx.moveTo(0, v * PLOT); ctx.lineTo(PLOT, v * PLOT); ctx.stroke();
  });

  // ── Border ───────────────────────────────────────────────────────────────
  ctx.strokeStyle = 'rgba(255,255,255,.22)'; ctx.lineWidth = 1;
  ctx.strokeRect(0, 0, PLOT, PLOT);

  // ── X-axis labels ────────────────────────────────────────────────────────
  ctx.fillStyle = '#4e5270'; ctx.font = '9px IBM Plex Mono';
  ['0', '0.25', '0.5', '0.75', '1.0'].forEach((l, i) =>
    ctx.fillText(l, i * (PLOT - 16) / 4, SZ - 3));

  // ── max count badge (top-right) ──────────────────────────────────────────
  ctx.fillStyle = 'rgba(255,255,255,.28)'; ctx.font = '8px IBM Plex Mono';
  ctx.fillText(`max ${maxBin}`, PLOT - 52, 12);
}

/* ── Component ───────────────────────────────────────────────────────────── */

// `height` prop is accepted for API compatibility but ignored — the chart
// is always square so the aspect ratio is maintained regardless of container.
export default function BBoxCenterHeatmap({ centers }) {
  const ref = useRef(null);

  useEffect(() => {
    const c = ref.current;
    if (!c || !centers?.length) return;
    drawReal(c.getContext('2d'), centers);
  }, [centers]);

  if (!centers?.length) {
    return <div style={{ fontSize: 11, color: 'var(--muted)' }}>Нет данных</div>;
  }

  return (
    <div style={{ width: '100%', maxWidth: 380, aspectRatio: '1 / 1' }}>
      <canvas
        ref={ref}
        width={SZ}
        height={SZ}
        style={{ width: '100%', height: '100%', display: 'block', borderRadius: 5, border: '1px solid var(--border)' }}
      />
    </div>
  );
}
