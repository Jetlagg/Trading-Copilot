import { Disclaimer } from './components/Disclaimer';
import { WatchlistPage } from './pages/WatchlistPage';

export default function App() {
  return (
    <div className="min-h-dvh bg-slate-50 text-slate-900">
      <main className="mx-auto max-w-2xl px-4 py-6">
        <h1 className="text-2xl font-bold">Trading Copilot</h1>
        <p className="mt-1 text-sm text-slate-500">ผู้ช่วยเรียนรู้หุ้นไทยและหุ้นอเมริกา</p>
        <WatchlistPage />
        <Disclaimer />
      </main>
    </div>
  );
}
