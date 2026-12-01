import { useSearchParams } from 'react-router-dom'
import { FileCode2, Radar, Target } from 'lucide-react'
import { AgentPlannerPage } from './AgentPlannerPage'
import { CoveragePage } from './CoveragePage'
import { cn } from '@/lib/utils'

export function CoverageHubPage() {
  const [searchParams, setSearchParams] = useSearchParams()
  const tab = searchParams.get('tab') === 'rules' ? 'rules' : 'telemetry'

  const setTab = (next: 'telemetry' | 'rules') => {
    setSearchParams({ tab: next })
  }

  return (
    <div className="space-y-6 pb-16">
      {/* Header gộp chung Telemetry & Rules */}
      <div className="border-b border-line pb-5 space-y-4">
        <div className="space-y-1.5">
          <div className="flex items-center gap-2 font-mono text-xs uppercase tracking-wider text-attack font-bold">
            <Target className="h-4 w-4" />
            <span>DETECTION COVERAGE // TELEMETRY &amp; RULES</span>
          </div>
          <h1 className="font-display text-3xl sm:text-4xl font-bold text-bone-100 tracking-tight">
            Độ phủ phát hiện
          </h1>
        </div>

        {/* Giải thích trực diện 2 lớp độ phủ + Ví dụ + Chú thích trung thực */}
        <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
          <div className="border border-line bg-surface-elevated p-4 rounded-xs space-y-1">
            <div className="flex items-center gap-2 font-mono text-xs font-bold uppercase text-defend">
              <Radar className="h-4 w-4" />
              <span>① Thấy được (Telemetry)</span>
            </div>
            <p className="text-sm text-bone-200 leading-relaxed">
              Agent có thu đủ dữ liệu (telemetry) để nhìn thấy technique hay không?
            </p>
          </div>

          <div className="border border-line bg-surface-elevated p-4 rounded-xs space-y-1">
            <div className="flex items-center gap-2 font-mono text-xs font-bold uppercase text-caution">
              <FileCode2 className="h-4 w-4" />
              <span>② Bắt được (Luật / Analytic)</span>
            </div>
            <p className="text-sm text-bone-200 leading-relaxed">
              Đội SOC đã có luật phát hiện hoặc analytic thực sự cảnh báo technique đó chưa?
            </p>
          </div>
        </div>

        <div className="border border-line bg-surface px-4 py-3 rounded-xs space-y-1.5 text-sm">
          <p className="text-bone-200 leading-relaxed">
            <strong className="font-mono text-xs uppercase text-caution mr-2">VÍ DỤ:</strong>
            Thu <span className="font-mono text-bone-100">Sysmon EID 10</span> nhưng chưa có luật cho{' '}
            <span className="font-mono text-attack font-semibold">T1003.001</span> → thấy được nhưng chưa bắt được = lỗ hổng cần viết luật.
          </p>
          <p className="font-mono text-xs text-bone-400">
            * Chú thích trung thực: Quan sát được ≠ phát hiện được. Có dữ liệu mới chỉ là điều kiện cần để viết luật hoặc mô hình.
          </p>
        </div>

        {/* Tabs chuyển chế độ */}
        <div className="flex flex-wrap items-center gap-2 pt-1">
          <button
            type="button"
            aria-pressed={tab === 'telemetry'}
            onClick={() => setTab('telemetry')}
            className={cn(
              'inline-flex items-center gap-2 px-4 py-2 border font-mono text-xs font-bold uppercase tracking-wider rounded-xs transition-colors',
              tab === 'telemetry'
                ? 'border-defend bg-defend/15 text-defend'
                : 'border-line bg-surface text-bone-400 hover:text-bone-100 hover:border-line-strong',
            )}
          >
            <Radar className="h-4 w-4" />
            <span>Thấy được (Telemetry Agent)</span>
          </button>

          <button
            type="button"
            aria-pressed={tab === 'rules'}
            onClick={() => setTab('rules')}
            className={cn(
              'inline-flex items-center gap-2 px-4 py-2 border font-mono text-xs font-bold uppercase tracking-wider rounded-xs transition-colors',
              tab === 'rules'
                ? 'border-caution bg-caution/15 text-caution'
                : 'border-line bg-surface text-bone-400 hover:text-bone-100 hover:border-line-strong',
            )}
          >
            <FileCode2 className="h-4 w-4" />
            <span>Bắt được (Luật &amp; Navigator Layer)</span>
          </button>
        </div>
      </div>

      {/* Nội dung Tab tương ứng */}
      {tab === 'telemetry' ? <AgentPlannerPage embedded /> : <CoveragePage embedded />}
    </div>
  )
}
