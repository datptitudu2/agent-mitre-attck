import { useEffect, useState } from 'react'
import { Link } from 'react-router-dom'
import { ArrowRight, FileCode2, Layers, PlaySquare } from 'lucide-react'
import type { PlaybookCaseLink, RelatedPlaybookSummary, TechniquePlaybook } from '@/lib/types'
import { renderStixText } from '@/lib/stixRenderer'
import { cn } from '@/lib/utils'

interface ChainFallback {
  action: string
  artifact: string
  logSource: string
  detection: string
  mitigation: string
}

interface ChainPlaybookProps {
  attackId: string
  playbook: TechniquePlaybook | null | undefined
  isLoading?: boolean
  caseLinks: PlaybookCaseLink[]
  relatedPlaybooks?: RelatedPlaybookSummary[]
  fallback: ChainFallback
  sigmaCount: number
  onScrollToSigma: () => void
  onNavigateCase: () => void
  onSelectTechnique?: (targetAttackId: string) => void
}

const KIND_LABELS: Record<string, string> = {
  process: 'TIẾN TRÌNH (PROCESS)',
  file: 'TỆP TIN (FILE)',
  registry: 'REGISTRY',
  network: 'MẠNG (NETWORK)',
  log: 'NHẬT KÝ (EVENT LOG)',
  memory: 'BỘ NHỚ (MEMORY)',
}

const VOLUME_BADGE: Record<string, { label: string; cls: string }> = {
  low: { label: 'Log thấp', cls: 'border-defend/50 text-defend bg-defend/10' },
  medium: { label: 'Log vừa', cls: 'border-caution/50 text-caution bg-caution/10' },
  high: { label: 'Log cao', cls: 'border-attack/50 text-attack bg-attack/10' },
}

const STEPS = [
  { num: 1, short: '① Hành vi', title: 'Hành vi & Biến thể triển khai' },
  { num: 2, short: '② Dấu vết', title: 'Dấu vết & Đối chiếu bối cảnh' },
  { num: 3, short: '③ Nguồn log', title: 'Telemetry nên thu & nên bỏ' },
  { num: 4, short: '④ Cách bắt', title: 'Logic phát hiện, FP & Tuning' },
  { num: 5, short: '⑤ Cách chặn', title: 'Phòng ngừa & Ảnh hưởng phụ' },
] as const

function renderInlineText(text: string) {
  if (!text) return null
  const parts = text.split(/(`[^`]+`|\*\*[^*]+\*\*)/g)
  return parts.map((part, idx) => {
    if (part.startsWith('`') && part.endsWith('`') && part.length > 2) {
      return (
        <code
          key={idx}
          className="font-mono text-[0.9em] text-bone-100 bg-surface-elevated px-1.5 py-0.5 rounded-xs border border-line/70 [overflow-wrap:anywhere]"
        >
          {part.slice(1, -1)}
        </code>
      )
    }
    if (part.startsWith('**') && part.endsWith('**') && part.length > 4) {
      return (
        <strong key={idx} className="font-semibold text-bone-100">
          {part.slice(2, -2)}
        </strong>
      )
    }
    return <span key={idx}>{part}</span>
  })
}

export function ChainPlaybook({
  attackId,
  playbook,
  isLoading = false,
  caseLinks,
  relatedPlaybooks = [],
  fallback,
  sigmaCount,
  onScrollToSigma,
  onNavigateCase,
  onSelectTechnique,
}: ChainPlaybookProps) {
  const [activeStep, setActiveStep] = useState<number>(1)
  const [showAll, setShowAll] = useState(false)

  useEffect(() => {
    setActiveStep(1)
    setShowAll(false)
  }, [attackId])

  const groupedArtifacts = (playbook?.artifacts?.items || []).reduce<
    Record<string, NonNullable<TechniquePlaybook['artifacts']>['items']>
  >((acc, item) => {
    const k = item.kind || 'other'
    if (!acc[k]) acc[k] = []
    acc[k].push(item)
    return acc
  }, {})

  const renderStepContent = (stepNum: number) => {
    if (!playbook) return null

    if (stepNum === 1) {
      return (
        <div className="space-y-3">
          <div className="font-mono text-xs uppercase tracking-wider text-bone-400 font-bold">
            CÁC BIẾN THỂ TRIỂN KHAI THỰC TẾ ({playbook.behavior.variants.length})
          </div>
          <div className="space-y-3">
            {playbook.behavior.variants.map((v, i) => (
              <div key={i} className="border border-line bg-surface p-4 rounded-xs space-y-2">
                <div className="flex flex-wrap items-center justify-between gap-2">
                  <h4 className="font-semibold text-bone-100 text-sm">
                    {i + 1}. {renderInlineText(v.name)}
                  </h4>
                  <div className="flex flex-wrap gap-1.5 font-mono text-xs">
                    {v.platforms.map((p) => (
                      <span
                        key={p}
                        className="border border-line px-2 py-0.5 rounded-xs text-bone-300 bg-surface-elevated"
                      >
                        {p}
                      </span>
                    ))}
                  </div>
                </div>
                <p className="text-sm text-bone-200 leading-relaxed">{renderInlineText(v.how_vi)}</p>
                <div className="text-xs font-mono text-bone-400 pt-2 border-t border-line/50 leading-relaxed">
                  <strong className="text-bone-300">Điều kiện cần:</strong> {renderInlineText(v.prerequisites_vi)}
                </div>
              </div>
            ))}
          </div>
        </div>
      )
    }

    if (stepNum === 2) {
      return (
        <div className="space-y-5">
          {/* Phần 2A: Dấu vết theo lớp */}
          <div className="space-y-2.5">
            <div className="font-mono text-xs uppercase tracking-wider text-bone-400 font-bold">
              DẤU VẾT SINH RA THEO LỚP HỆ THỐNG
            </div>
            <div className="grid grid-cols-1 gap-2.5">
              {Object.entries(groupedArtifacts).map(([kind, items]) => (
                <div key={kind} className="border border-line bg-surface p-3.5 rounded-xs space-y-2">
                  <div className="font-mono text-xs font-bold text-caution uppercase tracking-wider">
                    {KIND_LABELS[kind] || kind}
                  </div>
                  <ul className="space-y-2">
                    {items.map((item, idx) => (
                      <li key={idx} className="text-sm text-bone-200 leading-relaxed flex items-start gap-2">
                        <span className="text-bone-500 mt-0.5 shrink-0">•</span>
                        <span>
                          <span className="font-mono text-xs text-bone-400 mr-1.5">[{item.variant}]</span>
                          {renderInlineText(item.detail_vi)}
                        </span>
                      </li>
                    ))}
                  </ul>
                </div>
              ))}
            </div>
          </div>

          {/* Phần 2B: So sánh Bình thường vs Bất thường dạng 2 cột thoáng */}
          {playbook.artifacts.baseline && playbook.artifacts.baseline.length > 0 && (
            <div className="space-y-2.5">
              <div className="font-mono text-xs uppercase tracking-wider text-bone-400 font-bold">
                ĐỐI CHIẾU BỐI CẢNH: BÌNH THƯỜNG ↔ BẤT THƯỜNG
              </div>
              <div className="space-y-3">
                {playbook.artifacts.baseline.map((b, idx) => (
                  <div key={idx} className="border border-line bg-surface rounded-xs overflow-hidden">
                    <div className="px-3.5 py-2 border-b border-line bg-surface-elevated font-sans text-sm font-semibold text-bone-100">
                      {renderInlineText(b.context_vi)}
                    </div>
                    <div className="grid grid-cols-1 md:grid-cols-2 divide-y md:divide-y-0 md:divide-x divide-line">
                      <div className="p-3.5 space-y-1">
                        <div className="font-mono text-xs font-bold uppercase text-defend">
                          ✓ Bình thường
                        </div>
                        <p className="text-sm text-bone-300 leading-relaxed">
                          {renderInlineText(b.normal_vi)}
                        </p>
                      </div>
                      <div className="p-3.5 space-y-1 bg-attack/5">
                        <div className="font-mono text-xs font-bold uppercase text-attack">
                          ▲ Bất thường (Cần cảnh báo)
                        </div>
                        <p className="text-sm text-bone-100 leading-relaxed">
                          {renderInlineText(b.anomalous_vi)}
                        </p>
                      </div>
                    </div>
                  </div>
                ))}
              </div>
            </div>
          )}
        </div>
      )
    }

    if (stepNum === 3) {
      return (
        <div className="space-y-4">
          <div className="font-mono text-xs uppercase tracking-wider text-bone-400 font-bold">
            NGUỒN TELEMETRY NÊN THU &amp; CẤU HÌNH BỔ SUNG ({playbook.telemetry.collect.length})
          </div>
          <div className="space-y-3">
            {playbook.telemetry.collect.map((c, idx) => {
              const vol = VOLUME_BADGE[c.volume] || { label: c.volume, cls: 'border-line text-bone-300' }
              return (
                <div key={idx} className="border border-line bg-surface p-4 rounded-xs space-y-3">
                  <div className="flex flex-wrap items-start justify-between gap-2 border-b border-line/60 pb-2.5">
                    <div>
                      <div className="font-mono text-xs text-bone-400 uppercase">{c.source}</div>
                      <div className="font-mono text-sm font-bold text-defend">{c.event}</div>
                    </div>
                    <span className={cn('px-2 py-0.5 rounded-xs border font-mono text-xs font-semibold shrink-0', vol.cls)}>
                      {vol.label}
                    </span>
                  </div>

                  {/* Trường quan trọng dạng chip */}
                  <div className="flex flex-wrap items-center gap-1.5">
                    <span className="font-mono text-xs text-bone-400 mr-1">Trường:</span>
                    {c.fields.map((field) => (
                      <span
                        key={field}
                        className="font-mono text-xs px-2 py-0.5 rounded-xs border border-line bg-surface-elevated text-bone-200"
                      >
                        {field}
                      </span>
                    ))}
                  </div>

                  {/* Cách bật */}
                  <div className="text-sm text-bone-200 leading-relaxed">
                    <span className="font-mono text-xs uppercase text-bone-400 font-bold mr-2">Cần bật:</span>
                    {renderInlineText(c.enable_vi)}
                  </div>

                  {/* Vì sao thu */}
                  <div className="text-sm text-bone-100 leading-relaxed bg-surface-elevated border-l-2 border-defend px-3 py-2">
                    <span className="font-mono text-xs uppercase text-defend font-bold block mb-0.5">Vì sao đáng thu:</span>
                    {renderInlineText(c.why_vi)}
                  </div>
                </div>
              )
            })}
          </div>

          {playbook.telemetry.skip && playbook.telemetry.skip.length > 0 && (
            <div className="border border-line bg-surface p-4 rounded-xs space-y-2">
              <div className="font-mono text-xs uppercase tracking-wider text-caution font-bold">
                KHÔNG NÊN ƯU TIÊN THU (NHIỄU NHIỀU / ÍT GIÁ TRỊ)
              </div>
              <ul className="space-y-1.5">
                {playbook.telemetry.skip.map((s, idx) => (
                  <li key={idx} className="text-sm text-bone-300 leading-relaxed">
                    <strong className="font-mono text-xs text-bone-100">{s.source}:</strong>{' '}
                    {renderInlineText(s.reason_vi)}
                  </li>
                ))}
              </ul>
            </div>
          )}
        </div>
      )
    }

    if (stepNum === 4) {
      return (
        <div className="space-y-3">
          <div className="flex flex-wrap items-center justify-between gap-2">
            <span className="font-mono text-xs uppercase tracking-wider text-bone-400 font-bold">
              LOGIC PHÁT HIỆN &amp; TINH CHỈNH CẢNH BÁO ({playbook.detection.logic.length})
            </span>
            {sigmaCount > 0 && (
              <button
                type="button"
                onClick={onScrollToSigma}
                className="inline-flex items-center gap-1.5 font-mono text-xs px-2.5 py-1 rounded-xs bg-caution/15 text-caution border border-caution/40 font-bold hover:bg-caution/25 transition-colors"
              >
                <FileCode2 className="h-3.5 w-3.5" />
                <span>{sigmaCount} LUẬT SIGMAHQ (XEM YAML Ở MỤC 02)</span>
              </button>
            )}
          </div>
          <div className="space-y-3">
            {playbook.detection.logic.map((l, idx) => (
              <div key={idx} className="border border-line bg-surface p-4 rounded-xs space-y-3">
                <h4 className="font-semibold text-bone-100 text-sm">{renderInlineText(l.name)}</h4>
                <p className="text-sm text-bone-200 leading-relaxed">{renderInlineText(l.logic_vi)}</p>
                <div className="grid grid-cols-1 sm:grid-cols-2 gap-3 pt-2.5 border-t border-line/60 text-sm">
                  <div className="space-y-1">
                    <span className="font-mono text-xs uppercase text-caution font-bold block">
                      Dương tính giả (FP):
                    </span>
                    <p className="text-bone-300 leading-relaxed">{renderInlineText(l.fp_vi)}</p>
                  </div>
                  <div className="space-y-1">
                    <span className="font-mono text-xs uppercase text-defend font-bold block">
                      Cách tinh chỉnh (Tuning):
                    </span>
                    <p className="text-bone-300 leading-relaxed">{renderInlineText(l.tuning_vi)}</p>
                  </div>
                </div>
              </div>
            ))}
          </div>
        </div>
      )
    }

    if (stepNum === 5) {
      return (
        <div className="space-y-3">
          <div className="font-mono text-xs uppercase tracking-wider text-bone-400 font-bold">
            BIỆN PHÁP PHÒNG NGỪA &amp; TÁC ĐỘNG VẬN HÀNH ({playbook.mitigation.items.length})
          </div>
          <div className="space-y-3">
            {playbook.mitigation.items.map((m, idx) => (
              <div key={idx} className="border border-line bg-surface p-4 rounded-xs space-y-2.5">
                <div className="flex flex-wrap items-center justify-between gap-2 border-b border-line/60 pb-2">
                  <div className="flex items-center gap-2">
                    <span className="font-mono text-xs font-bold px-2 py-0.5 rounded-xs border border-defend/50 text-defend bg-defend/10">
                      {m.mitre_id}
                    </span>
                    <h4 className="font-semibold text-bone-100 text-sm">{renderInlineText(m.control)}</h4>
                  </div>
                </div>
                <div className="text-sm text-bone-200 leading-relaxed">
                  <span className="font-mono text-xs uppercase text-bone-400 font-bold mr-2">Cấu hình cụ thể:</span>
                  {renderInlineText(m.config_vi)}
                </div>
                <div className="grid grid-cols-1 sm:grid-cols-2 gap-3 pt-2 border-t border-line/50 text-sm">
                  <div>
                    <span className="font-mono text-xs uppercase text-defend font-bold block mb-0.5">
                      Áp dụng cho:
                    </span>
                    <p className="text-bone-300 leading-relaxed">{renderInlineText(m.applies_to)}</p>
                  </div>
                  <div>
                    <span className="font-mono text-xs uppercase text-caution font-bold block mb-0.5">
                      Ảnh hưởng phụ cần lưu ý:
                    </span>
                    <p className="text-bone-300 leading-relaxed">{renderInlineText(m.side_effect_vi)}</p>
                  </div>
                </div>
              </div>
            ))}
          </div>
        </div>
      )
    }

    return null
  }

  return (
    <div className="space-y-4">
      {/* Header */}
      <div className="flex flex-wrap items-center justify-between gap-2 border-b border-line pb-3">
        <div className="flex flex-wrap items-center gap-2.5">
          <span className="border border-attack text-attack bg-attack/10 px-2.5 py-1 rounded-xs font-mono text-xs font-bold uppercase tracking-wider">
            HỒ SƠ 5 MẮT XÍCH
          </span>
          {isLoading ? (
            <span className="px-2 py-0.5 rounded-xs font-mono text-xs border border-line text-bone-400 animate-pulse">
              ĐANG TẢI...
            </span>
          ) : playbook ? (
            <span
              className={cn(
                'px-2 py-0.5 rounded-xs font-mono text-xs font-bold uppercase border',
                playbook.review_status === 'reviewed'
                  ? 'border-defend/50 text-defend bg-defend/10'
                  : 'border-caution/50 text-caution bg-caution/10',
              )}
            >
              {playbook.review_status === 'reviewed' ? 'ĐÃ DUYỆT' : 'BẢN NHÁP AI'}
            </span>
          ) : (
            <span className="px-2 py-0.5 rounded-xs font-mono text-xs font-bold uppercase border border-line text-bone-400">
              CHƯA BIÊN SOẠN
            </span>
          )}
        </div>

        {playbook && !isLoading && (
          <button
            type="button"
            onClick={() => setShowAll((v) => !v)}
            className="inline-flex items-center gap-1.5 font-mono text-xs px-2.5 py-1 rounded-xs border border-line text-bone-300 hover:text-bone-100 hover:border-line-strong transition-colors"
          >
            <Layers className="h-3.5 w-3.5" />
            <span>{showAll ? 'Xem từng bước' : 'Mở toàn bộ 5 mắt xích'}</span>
          </button>
        )}
      </div>

      {/* Loading State */}
      {isLoading && (
        <div className="space-y-3 py-2 animate-pulse">
          <div className="h-4 w-3/4 rounded-xs bg-line/60" />
          <div className="grid grid-cols-5 gap-2">
            {[1, 2, 3, 4, 5].map((n) => (
              <div key={n} className="h-9 rounded-xs bg-line/40" />
            ))}
          </div>
          <div className="h-32 rounded-xs bg-line/30" />
        </div>
      )}

      {/* Loaded: Deep Playbook */}
      {!isLoading && playbook && (
        <>
          <p className="text-sm text-bone-100 leading-relaxed font-sans">
            {renderInlineText(playbook.summary_vi)}
          </p>

          {/* 5-Step Horizontal Navigation Bar */}
          {!showAll ? (
            <>
              <div
                role="tablist"
                aria-label="5 mắt xích phân tích kỹ thuật"
                className="grid grid-cols-2 sm:grid-cols-5 gap-1.5"
              >
                {STEPS.map((st) => {
                  const isActive = activeStep === st.num
                  return (
                    <button
                      key={st.num}
                      type="button"
                      role="tab"
                      aria-selected={isActive}
                      onClick={() => setActiveStep(st.num)}
                      className={cn(
                        'px-2.5 py-2 rounded-xs border font-mono text-xs font-bold text-center transition-colors whitespace-nowrap',
                        isActive
                          ? 'border-attack bg-attack/15 text-attack'
                          : 'border-line bg-surface text-bone-400 hover:text-bone-100 hover:border-line-strong',
                      )}
                    >
                      {st.short}
                    </button>
                  )
                })}
              </div>

              {/* Active Step Panel */}
              <div className="pt-1">{renderStepContent(activeStep)}</div>
            </>
          ) : (
            <div className="space-y-6 pt-1">
              {STEPS.map((st) => (
                <div key={st.num} className="space-y-3 pt-4 first:pt-0 border-t first:border-t-0 border-line">
                  <div className="flex items-center gap-2 font-mono text-xs font-bold uppercase text-attack">
                    <span className="px-2 py-0.5 border border-attack/50 bg-attack/10 rounded-xs">
                      {st.short}
                    </span>
                    <span className="text-bone-200">{st.title}</span>
                  </div>
                  {renderStepContent(st.num)}
                </div>
              ))}
            </div>
          )}
        </>
      )}

      {/* Loaded: Fallback (No Playbook yet) */}
      {!isLoading && !playbook && (
        <div className="space-y-4">
          {/* Nếu là kỹ thuật cha có kỹ thuật nhánh đã viết sâu -> gợi ý mở thẳng */}
          {relatedPlaybooks.length > 0 && onSelectTechnique && (
            <div className="border border-defend/50 bg-defend/10 p-3.5 rounded-xs space-y-2.5">
              <div className="font-mono text-xs font-bold uppercase tracking-wider text-defend">
                KỸ THUẬT NHÁNH ĐÃ CÓ HỒ SƠ 5 MẮT XÍCH CHUYÊN SÂU ({relatedPlaybooks.length})
              </div>
              <div className="space-y-2">
                {relatedPlaybooks.map((sub) => (
                  <button
                    key={sub.attack_id}
                    type="button"
                    onClick={() => onSelectTechnique(sub.attack_id)}
                    className="w-full text-left flex items-center justify-between gap-3 p-3 border border-line bg-surface hover:border-defend rounded-xs transition-colors"
                  >
                    <div className="space-y-0.5 min-w-0">
                      <div className="font-mono text-xs font-bold text-bone-100">
                        <span className="text-defend mr-2">{sub.attack_id}</span>
                        <span>{sub.technique_name}</span>
                      </div>
                      <p className="text-xs text-bone-300 line-clamp-1 font-sans">
                        {renderInlineText(sub.summary_vi)}
                      </p>
                    </div>
                    <span className="inline-flex items-center gap-1 font-mono text-xs text-defend shrink-0">
                      <span>Mở hồ sơ</span>
                      <ArrowRight className="h-3.5 w-3.5" />
                    </span>
                  </button>
                ))}
              </div>
            </div>
          )}

          <div className="border border-line bg-surface px-3.5 py-2.5 rounded-xs font-mono text-xs text-bone-400">
            CHƯA BIÊN SOẠN HỒ SƠ SÂU — đang hiển thị tóm tắt tự động từ STIX.
          </div>

          <div className="divide-y divide-line border border-line bg-surface rounded-xs">
            {[
              { badge: '① Hành vi', accent: 'border-attack text-attack bg-attack/10', text: fallback.action },
              { badge: '② Dấu vết', accent: 'border-caution text-caution bg-caution/10', text: fallback.artifact },
              { badge: '③ Nguồn log', accent: 'border-defend text-defend bg-defend/10', text: fallback.logSource },
              { badge: '④ Cách bắt', accent: 'border-defend text-defend bg-defend/10', text: fallback.detection, isDet: true },
              { badge: '⑤ Cách chặn', accent: 'border-caution text-caution bg-caution/10', text: fallback.mitigation },
            ].map((item) => (
              <div key={item.badge} className="p-3.5 flex flex-col sm:flex-row items-start gap-2.5 sm:gap-3">
                <span
                  className={cn(
                    'border px-2 py-0.5 rounded-xs font-mono text-xs font-bold uppercase tracking-wider shrink-0',
                    item.accent,
                  )}
                >
                  {item.badge}
                </span>
                <div className="text-sm text-bone-200 leading-relaxed font-sans">
                  {renderStixText(item.text).content}
                  {item.isDet && sigmaCount > 0 && (
                    <button
                      type="button"
                      onClick={onScrollToSigma}
                      className="inline-flex items-center gap-1 font-mono text-xs px-2 py-0.5 rounded-xs bg-caution/15 text-caution border border-caution/40 font-bold ml-2 hover:bg-caution/25"
                    >
                      <FileCode2 className="h-3.5 w-3.5" />
                      {sigmaCount} LUẬT SIGMAHQ
                    </button>
                  )}
                </div>
              </div>
            ))}
          </div>
        </div>
      )}

      {/* Footer: Liên kết sang Case Study nếu technique xuất hiện trong case */}
      {!isLoading && caseLinks.length > 0 && (
        <div className="border border-line bg-surface p-3.5 rounded-xs space-y-2">
          <div className="flex items-center gap-1.5 font-mono text-xs font-bold uppercase tracking-wider text-defend">
            <PlaySquare className="h-4 w-4" />
            <span>XUẤT HIỆN TRONG CASE STUDY THỰC TẾ</span>
          </div>
          <div className="flex flex-col gap-1.5">
            {caseLinks.map((cl) => (
              <Link
                key={`${cl.slug}-${cl.step_number}`}
                to={`/cases?slug=${encodeURIComponent(cl.slug)}`}
                onClick={onNavigateCase}
                className="flex items-center justify-between gap-3 px-3 py-2 border border-line bg-surface-elevated hover:border-defend rounded-xs transition-colors text-sm"
              >
                <span className="text-bone-100">
                  <strong className="text-defend">{cl.title}</strong> · Bước {cl.step_number}: {cl.step_title}
                </span>
                <span className="font-mono text-xs text-defend shrink-0">Xem trong Case →</span>
              </Link>
            ))}
          </div>
        </div>
      )}
    </div>
  )
}
