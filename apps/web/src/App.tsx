import { lazy, Suspense } from 'react';
import { Disclaimer } from './components/Disclaimer';
import { useRoute } from './hooks/useRoute';
import { WatchlistPage } from './pages/WatchlistPage';

// หน้าหุ้นมีไลบรารีกราฟ (ใหญ่) โหลดแยกเมื่อเปิดหน้านั้นเท่านั้น หน้ารายการจึงเปิดเร็วเท่าเดิม
const StockPage = lazy(() => import('./pages/StockPage').then((m) => ({ default: m.StockPage })));

export default function App() {
  const route = useRoute();

  return (
    <div className="min-h-dvh bg-slate-50 text-slate-900">
      <main className="mx-auto max-w-2xl px-4 py-6">
        <h1 className="text-2xl font-bold">
          <a href="#/">Trading Copilot</a>
        </h1>
        <p className="mt-1 text-sm text-slate-500">ผู้ช่วยเรียนรู้หุ้นไทยและหุ้นอเมริกา</p>
        {route.page === 'stock' ? (
          <Suspense fallback={<p className="mt-6 text-slate-500">กำลังโหลด…</p>}>
            <StockPage key={route.symbol} symbol={route.symbol} />
          </Suspense>
        ) : (
          <WatchlistPage />
        )}
        <Disclaimer />
      </main>
    </div>
  );
}
