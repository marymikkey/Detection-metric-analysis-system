import { useState } from 'react';
import Sidebar from './components/Sidebar';
import SetupTab from './components/setup/SetupTab';
import EDATab from './components/eda/EDATab';
import ValidationTab from './components/validation/ValidationTab';
import ResultsTab from './components/results/ResultsTab';
import DetectionErrorTab from './components/detection_error/DetectionErrorTab';

const TITLES = ['Конфигурация', 'Анализ данных — EDA', 'Валидация', 'Результаты', 'Detection Error'];

export default function App() {
  const [step, setStep] = useState(0);
  const [cfg, setCfg] = useState({ datasets: [], models: [], valCfg: null });
  const [edaReady, setEdaReady] = useState(false);
  const [valDone, setValDone] = useState(false);
  const [valResults, setValResults] = useState({});

  const locks = { 0: false, 1: !edaReady, 2: !edaReady, 3: !valDone, 4: !valDone };

  const handleStart = (datasets, models, valCfg) => {
    setCfg({ datasets, models, valCfg });
    setEdaReady(true);
    setStep(1);
  };
  const handleValComplete = results => {
    setValResults(results);
    setValDone(true);
    setStep(3);
  };

  return (
    <div style={{ display: 'flex', flexDirection: 'column', height: '100vh', overflow: 'hidden' }}>
      {/* Header */}
      <div style={{ height: 48, background: 'var(--surf)', borderBottom: '1px solid var(--border)', display: 'flex', alignItems: 'center', padding: '0 20px', gap: 16, flexShrink: 0 }}>
        <div style={{ fontFamily: 'Syne', fontWeight: 800, fontSize: 16, letterSpacing: '.14em', color: 'var(--accent)' }}>DETECTOR</div>
        <div style={{ width: 1, height: 16, background: 'var(--border)' }} />
        <div style={{ fontFamily: 'IBM Plex Mono', fontSize: 10, color: 'var(--text2)', display: 'flex', gap: 10, alignItems: 'center', flexWrap: 'wrap' }}>
          {cfg.datasets.length > 0 && <span style={{ color: 'var(--green)' }}>{cfg.datasets.length} датас.</span>}
          {cfg.models.length > 0 && <><span style={{ color: 'var(--muted)' }}>·</span><span style={{ color: 'var(--accent)' }}>{cfg.models.length} мод.</span></>}
          {cfg.datasets.length > 0 && cfg.models.length > 0 && <><span style={{ color: 'var(--muted)' }}>·</span><span>{cfg.datasets.length * cfg.models.length} заданий</span></>}
          {valDone && <><span style={{ color: 'var(--muted)' }}>·</span><span style={{ color: 'var(--green)' }}>✓ Завершено</span></>}
        </div>
        <div style={{ flexGrow: 1 }} />
        <div style={{ display: 'flex', gap: 5, alignItems: 'center' }}>
          {[0, 1, 2, 3, 4].map(i => (
            <div key={i} style={{ height: 3, width: i === step ? 18 : 3, borderRadius: 2, transition: 'all .3s', background: i === step ? 'var(--accent)' : locks[i] ? 'var(--border)' : 'var(--border2)' }} />
          ))}
        </div>
      </div>

      <div style={{ display: 'flex', flex: 1, overflow: 'hidden' }}>
        <Sidebar step={step} setStep={setStep} locks={locks} />
        <div style={{ flex: 1, overflow: 'hidden', display: 'flex', flexDirection: 'column' }}>
          <div style={{ padding: '18px 24px 0', flexShrink: 0 }}>
            <div style={{ fontFamily: 'Syne', fontWeight: 800, fontSize: 20, letterSpacing: '-.01em' }}>{TITLES[step]}</div>
          </div>
          <div style={{ flex: 1, overflow: 'hidden' }}>
            {step === 0 && <SetupTab onStart={handleStart} />}
            {step === 1 && <EDATab datasets={cfg.datasets} />}
            {step === 2 && <ValidationTab key={JSON.stringify(cfg)} datasets={cfg.datasets} models={cfg.models} valCfg={cfg.valCfg} onComplete={handleValComplete} />}
            {step === 3 && <ResultsTab datasets={cfg.datasets} models={cfg.models} results={valResults} />}
            {step === 4 && <DetectionErrorTab />}
          </div>
        </div>
      </div>
    </div>
  );
}
