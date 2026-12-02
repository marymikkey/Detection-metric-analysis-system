import { useRef, useEffect } from 'react';
import { Chart } from 'chart.js/auto';

/* ── Real data: Chart.js line chart ─────────────────────────────────────── */

function RealIntensityChart({ histogram, height }) {
  const ref = useRef(null);
  const inst = useRef(null);

  useEffect(() => {
    if (!ref.current) return;
    inst.current?.destroy();
    inst.current = new Chart(ref.current, {
      type: 'line',
      data: {
        labels: Array.from({ length: 256 }, (_, i) => i),
        datasets: [{
          data: histogram,
          borderColor: '#818cf8',
          borderWidth: 1.5,
          backgroundColor: 'rgba(129,140,248,0.14)',
          fill: true,
          pointRadius: 0,
          tension: 0.15,
        }],
      },
      options: {
        responsive: true,
        maintainAspectRatio: false,
        plugins: {
          legend: { display: false },
          tooltip: { callbacks: { label: c => ` ${c.raw.toLocaleString()} px` } },
        },
        scales: {
          x: {
            grid: { color: '#1c1f35' },
            ticks: {
              color: '#4e5270',
              font: { family: 'IBM Plex Mono', size: 9 },
              maxTicksLimit: 9,
              callback: (_, i) => i % 32 === 0 ? i : undefined,
            },
          },
          y: {
            grid: { color: '#1c1f35' },
            ticks: { color: '#4e5270', font: { family: 'IBM Plex Mono', size: 9 }, maxTicksLimit: 5 },
          },
        },
      },
    });
    return () => inst.current?.destroy();
  }, [histogram]);

  return <div style={{ position: 'relative', height }}><canvas ref={ref} /></div>;
}

export default function IntensityChart({ height = 130, histogram }) {
  if (histogram?.length === 256) return <RealIntensityChart histogram={histogram} height={height} />;
  return <div style={{ height, display: 'flex', alignItems: 'center', justifyContent: 'center', fontSize: 11, color: 'var(--muted)' }}>Нет данных</div>;
}
