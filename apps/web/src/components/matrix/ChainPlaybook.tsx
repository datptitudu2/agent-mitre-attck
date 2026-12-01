import { useEffect, useState } from 'react'
import { Link } from 'react-router-dom'
import { ChevronDown, ChevronRight, FileCode2, PlaySquare } from 'lucide-react'
import type { PlaybookCaseLink, TechniquePlaybook } from '@/lib/types'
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
  caseLinks: PlaybookCaseLink[]
  fallback: ChainFallback
  sigmaCount: number
  onScrollToSigma: () => void
  onNavigateCase: () => void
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
  low: { label: 'Thấp', cls: 'border-defend/40 text-defend' },
  medium: { label: 'Trung bình', cls: 'border-caution/40 text-caution' },
  high: { label: 'Cao', cls: 'border-attack/40 text-attack' },
}

function renderInlineText(text: string) {
  if (!text) return null
  const parts = text.split(/(`[^`]+`|\*\*[^*]+\*\*)/g)
  return parts.map((part, idx) => {
    if (part.startsWith('`') && part.endsWith('`') && part.length > 2) {
      return (
        <code
          key={idx}
          className="font-mono text-[0.9em] text-bone-100 bg-surface-elevated px-1 py-0.5 rounded-xs border border-line/60 [overflow-wrap:anywhere]"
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
  caseLinks,
  fallback,
  sigmaCount,
  onScrollToSigma,
  onNavigateCase,
}: ChainPlaybookProps) {
  const [expanded, setExpanded] = useState<Record<number, boolean>>({ 1: true })

  useEffect(() => {
    setExpanded({ 1: true })
  }, [attackId])

  const toggle = (idx: number) => {
    setExpanded((prev) => ({ ...prev, [idx]: !prev[idx] }))
  }

  const hasPlaybook = Boolean(playbook)

  // Tóm tắt 1 dòng cho từng mắt xích khi thu gọn
  const variantNamesSummary =
    playbook?.behavior?.variants?.map((v) => v.name).join(' · ') || fallback.action

  const artifactSummary = playbook?.artifacts?.items?.length
    ? `${playbook.artifacts.items.length} dấu vết theo biến thể · ${playbook.artifacts.baseline?.length || 0} đối chiếu bối cảnh`
    : fallback.artifact

  const telemetrySummary = playbook?.telemetry?.collect?.length
    ? playbook.telemetry.collect.map((c) => `${c.source} (${c.event})`).slice(0, 2).join(' · ')
    : fallback.logSource

  const detectionSummary = playbook?.detection?.logic?.length
    ? playbook.detection.logic.map((l) => l.name).join(' · ')
    : fallback.detection

  const mitigationSummary = playbook?.mitigation?.items?.length
    ? playbook.mitigation.items.map((m) => `${m.control} (${m.mitre_id})`).slice(0, 2).join(' · ')
    : fallback.mitigation

  // Nhóm artifacts theo kind
  const groupedArtifacts = (playbook?.artifacts?.items || []).reduce<
    Record<string, NonNullable<TechniquePlaybook['artifacts']>['items']>
  >((acc, item) => {
    const k = item.kind || 'other'
    if (!acc[k]) acc[k] = []
    acc[k].push(item)
    return acc
  }, {})

  const rows = [
    {
      num: 1,
      badge: '① Hành vi',
      accent: 'border-attack text-attack bg-attack/10',
      summary: variantNamesSummary,
    },
    {
      num: 2,
      badge: '② Dấu vết',
      accent: 'border-caution text-caution bg-caution/10',
      summary: artifactSummary,
    },
    {
      num: 3,
      badge: '③ Nguồn log',
      accent: 'border-defend text-defend bg-defend/10',
      summary: telemetrySummary,
    },
    {
      num: 4,
      badge: '④ Cách bắt',
      accent: 'border-defend text-defend bg-defend/10',
      summary: detectionSummary,
    },
    {
      num: 5,
      badge: '⑤ Cách chặn',
      accent: 'border-caution text-caution bg-caution/10',
      summary: mitigationSummary,
    },
  ]

  return (
    <div className="space-y-4">
      {/* Header */}
      <div className="flex flex-wrap items-center justify-between gap-2 border-b border-line pb-3">
        <div className="flex flex-wrap items-center gap-2.5">
          <span className="border border-attack text-attack bg-attack/10 px-2.5 py-1 rounded-xs font-mono text-xs font-bold uppercase tracking-wider">
            HỒ SƠ 5 MẮT XÍCH
          </span>
          {hasPlaybook ? (
            <span
              className={cn(
                'px-2 py-0.5 rounded-xs font-mono text-xs font-bold uppercase border',
                playbook?.review_status === 'reviewed'
                  ? 'border-defend/50 text-defend bg-defend/10'
                  : 'border-caution/50 text-caution bg-caution/10',
              )}
            >
              {playbook?.review_status === 'reviewed' ? 'ĐÃ DUYỆT' : 'BẢN NHÁP AI'}
            </span>
          ) : (
            <span className="px-2 py-0.5 rounded-xs font-mono text-xs font-bold uppercase border border-line text-bone-400">
              CHƯA BIÊN SOẠN
            </span>
          )}
        </div>
        <span className="font-mono text-xs text-bone-400">
          KHUNG PHÂN TÍCH SOC / PURPLE TEAM
        </span>
      </div>

      {/* Tóm tắt chuyên sâu nếu có playbook */}
      {playbook ? (
        <p className="text-sm text-bone-100 leading-relaxed font-sans">
          {renderInlineText(playbook.summary_vi)}
        </p>
      ) : (
        <div className="border border-line bg-surface px-3.5 py-2.5 rounded-xs font-mono text-xs text-bone-400">
          CHƯA BIÊN SOẠN HỒ SƠ SÂU — đang hiển thị tóm tắt tự động từ STIX.
        </div>
      )}

      {/* 5 mắt xích */}
      <div className="divide-y divide-line border border-line bg-surface rounded-xs">
        {rows.map((row) => {
          const isOpen = hasPlaybook && Boolean(expanded[row.num])
          return (
            <div key={row.num} className="p-3.5 space-y-3">
              {hasPlaybook ? (
                <button
                  type="button"
                  aria-expanded={isOpen}
                  onClick={() => toggle(row.num)}
                  className="w-full flex items-start justify-between gap-3 text-left group"
                >
                  <div className="flex flex-col sm:flex-row sm:items-center gap-2 sm:gap-3 min-w-0">
                    <span
                      className={cn(
                        'border px-2 py-0.5 rounded-xs font-mono text-xs font-bold uppercase tracking-wider shrink-0 w-fit',
                        row.accent,
                      )}
                    >
                      {row.badge}
                    </span>
                    <span className="text-sm text-bone-200 font-sans leading-snug line-clamp-2 group-hover:text-bone-100">
                      {row.summary}
                    </span>
                  </div>
                  <div className="flex items-center gap-1.5 shrink-0 pt-0.5 font-mono text-xs text-bone-400 group-hover:text-bone-100">
                    <span className="hidden sm:inline">{isOpen ? 'Thu gọn' : 'Mở chi tiết'}</span>
                    {isOpen ? (
                      <ChevronDown className="h-4 w-4" />
                    ) : (
                      <ChevronRight className="h-4 w-4" />
                    )}
                  </div>
                </button>
              ) : (
                <div className="flex items-start gap-3">
                  <span
                    className={cn(
                      'border px-2 py-0.5 rounded-xs font-mono text-xs font-bold uppercase tracking-wider shrink-0',
                      row.accent,
                    )}
                  >
                    {row.badge}
                  </span>
                  <div className="text-sm text-bone-200 leading-relaxed font-sans">
                    {renderStixText(row.summary).content}
                    {row.num === 4 && sigmaCount > 0 && (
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
              )}

              {/* Nội dung chi tiết khi mở */}
              {isOpen && playbook && (
                <div className="pt-3 border-t border-line/60 space-y-4 text-sm font-sans text-bone-200">
                  {/* ① HÀNH VI: các biến thể triển khai */}
                  {row.num === 1 && (
                    <div className="space-y-3">
                      <div className="font-mono text-xs uppercase tracking-wider text-bone-400 font-bold">
                        CÁC BIẾN THỂ TRIỂN KHAI THỰC TẾ ({playbook.behavior.variants.length}):
                      </div>
                      <div className="space-y-2.5">
                        {playbook.behavior.variants.map((v, i) => (
                          <div key={i} className="border border-line bg-surface-elevated p-3.5 rounded-xs space-y-2">
                            <div className="flex flex-wrap items-center justify-between gap-2">
                              <span className="font-bold text-bone-100 text-sm">
                                {i + 1}. {v.name}
                              </span>
                              <div className="flex flex-wrap gap-1.5 font-mono text-xs">
                                {v.platforms.map((p) => (
                                  <span key={p} className="border border-line px-2 py-0.5 rounded-xs text-bone-300 bg-surface">
                                    {p}
                                  </span>
                                ))}
                              </div>
                            </div>
                            <p className="text-sm text-bone-200 leading-relaxed">{renderInlineText(v.how_vi)}</p>
                            <div className="text-xs font-mono text-bone-400 pt-1 border-t border-line/50">
                              <strong className="text-bone-300">Điều kiện cần:</strong> {renderInlineText(v.prerequisites_vi)}
                            </div>
                          </div>
                        ))}
                      </div>
                    </div>
                  )}

                  {/* ② DẤU VẾT: nhóm theo kind + bảng Bình thường vs Bất thường */}
                  {row.num === 2 && (
                    <div className="space-y-4">
                      <div className="space-y-2.5">
                        <div className="font-mono text-xs uppercase tracking-wider text-bone-400 font-bold">
                          DẤU VẾT ĐỂ LẠI THEO LỚP HỆ THỐNG:
                        </div>
                        {Object.entries(groupedArtifacts).map(([kind, items]) => (
                          <div key={kind} className="border border-line bg-surface-elevated p-3 rounded-xs space-y-1.5">
                            <div className="font-mono text-xs font-bold text-caution uppercase">
                              {KIND_LABELS[kind] || kind}
                            </div>
                            <ul className="space-y-1.5">
                              {items.map((item, idx) => (
                                <li key={idx} className="text-sm text-bone-200 leading-relaxed">
                                  <span className="font-mono text-xs text-bone-400 mr-1.5">[{item.variant}]</span>
                                  {renderInlineText(item.detail_vi)}
                                </li>
                              ))}
                            </ul>
                          </div>
                        ))}
                      </div>

                      {playbook.artifacts.baseline && playbook.artifacts.baseline.length > 0 && (
                        <div className="space-y-2">
                          <div className="font-mono text-xs uppercase tracking-wider text-bone-400 font-bold">
                            ĐỐI CHIẾU BỐI CẢNH: BÌNH THƯỜNG ↔ BẤT THƯỜNG
                          </div>
                          <div className="overflow-x-auto border border-line rounded-xs">
                            <table className="w-full text-left border-collapse text-sm">
                              <thead>
                                <tr className="border-b border-line bg-surface-elevated font-mono text-xs text-bone-300">
                                  <th className="p-2.5 w-1/4">Bối cảnh</th>
                                  <th className="p-2.5 w-[37.5%] text-defend">Bình thường</th>
                                  <th className="p-2.5 w-[37.5%] text-attack">Bất thường (Cần cảnh báo)</th>
                                </tr>
                              </thead>
                              <tbody className="divide-y divide-line">
                                {playbook.artifacts.baseline.map((b, idx) => (
                                  <tr key={idx} className="align-top bg-surface">
                                    <td className="p-2.5 font-semibold text-bone-100">{renderInlineText(b.context_vi)}</td>
                                    <td className="p-2.5 text-bone-300 leading-relaxed">{renderInlineText(b.normal_vi)}</td>
                                    <td className="p-2.5 text-bone-100 leading-relaxed">{renderInlineText(b.anomalous_vi)}</td>
                                  </tr>
                                ))}
                              </tbody>
                            </table>
                          </div>
                        </div>
                      )}
                    </div>
                  )}

                  {/* ③ NGUỒN LOG: bảng nên thu + không nên thu */}
                  {row.num === 3 && (
                    <div className="space-y-4">
                      <div className="space-y-2">
                        <div className="font-mono text-xs uppercase tracking-wider text-bone-400 font-bold">
                          NGUỒN TELEMETRY NÊN THU &amp; CẤU HÌNH BỔ SUNG:
                        </div>
                        <div className="overflow-x-auto border border-line rounded-xs">
                          <table className="w-full table-fixed text-left border-collapse text-sm">
                            <thead>
                              <tr className="border-b border-line bg-surface-elevated font-mono text-xs text-bone-300">
                                <th className="p-2.5 w-[20%]">Nguồn · Event</th>
                                <th className="p-2.5 w-[18%]">Trường quan trọng</th>
                                <th className="p-2.5 w-[23%]">Cần bật</th>
                                <th className="p-2.5 w-[12%]">Khối lượng</th>
                                <th className="p-2.5 w-[27%]">Vì sao thu</th>
                              </tr>
                            </thead>
                            <tbody className="divide-y divide-line">
                              {playbook.telemetry.collect.map((c, idx) => {
                                const vol = VOLUME_BADGE[c.volume] || { label: c.volume, cls: 'border-line text-bone-300' }
                                return (
                                  <tr key={idx} className="align-top bg-surface">
                                    <td className="p-2.5 font-mono text-xs [overflow-wrap:anywhere]">
                                      <div className="font-bold text-bone-100">{c.source}</div>
                                      <div className="text-defend">{c.event}</div>
                                    </td>
                                    <td className="p-2.5 font-mono text-xs text-bone-300 [overflow-wrap:anywhere]">
                                      {c.fields.join(', ')}
                                    </td>
                                    <td className="p-2.5 text-sm text-bone-200 [overflow-wrap:anywhere]">{renderInlineText(c.enable_vi)}</td>
                                    <td className="p-2.5">
                                      <span className={cn('px-1.5 py-0.5 rounded-xs border font-mono text-xs whitespace-nowrap', vol.cls)}>
                                        {vol.label}
                                      </span>
                                    </td>
                                    <td className="p-2.5 text-sm text-bone-200 leading-relaxed [overflow-wrap:anywhere]">{renderInlineText(c.why_vi)}</td>
                                  </tr>
                                )
                              })}
                            </tbody>
                          </table>
                        </div>
                      </div>

                      {playbook.telemetry.skip && playbook.telemetry.skip.length > 0 && (
                        <div className="border border-line bg-surface-elevated p-3 rounded-xs space-y-1.5">
                          <div className="font-mono text-xs uppercase tracking-wider text-bone-400 font-bold">
                            KHÔNG NÊN ƯU TIÊN THU (NHIỄU NHIỀU / ÍT GIÁ TRỊ):
                          </div>
                          <ul className="space-y-1">
                            {playbook.telemetry.skip.map((s, idx) => (
                              <li key={idx} className="text-sm text-bone-300 leading-relaxed">
                                <strong className="font-mono text-xs text-bone-100">{s.source}:</strong> {s.reason_vi}
                              </li>
                            ))}
                          </ul>
                        </div>
                      )}
                    </div>
                  )}

                  {/* ④ CÁCH BẮT: logic phát hiện + FP + tuning + nút cuộn xuống Sigma */}
                  {row.num === 4 && (
                    <div className="space-y-3">
                      <div className="flex flex-wrap items-center justify-between gap-2">
                        <span className="font-mono text-xs uppercase tracking-wider text-bone-400 font-bold">
                          LOGIC PHÁT HIỆN &amp; TINH CHỈNH CẢNH BÁO:
                        </span>
                        {sigmaCount > 0 && (
                          <button
                            type="button"
                            onClick={onScrollToSigma}
                            className="inline-flex items-center gap-1.5 font-mono text-xs px-2.5 py-1 rounded-xs bg-caution/15 text-caution border border-caution/40 font-bold hover:bg-caution/25"
                          >
                            <FileCode2 className="h-3.5 w-3.5" />
                            <span>{sigmaCount} LUẬT SIGMAHQ (XEM YAML Ở MỤC 02)</span>
                          </button>
                        )}
                      </div>
                      <div className="space-y-2.5">
                        {playbook.detection.logic.map((l, idx) => (
                          <div key={idx} className="border border-line bg-surface-elevated p-3.5 rounded-xs space-y-2">
                            <div className="font-bold text-bone-100 text-sm">{renderInlineText(l.name)}</div>
                            <p className="text-sm text-bone-200 leading-relaxed">{renderInlineText(l.logic_vi)}</p>
                            <div className="grid grid-cols-1 sm:grid-cols-2 gap-2 pt-2 border-t border-line/50 text-sm">
                              <div>
                                <span className="font-mono text-xs uppercase text-caution font-bold block">Dương tính giả (FP):</span>
                                <span className="text-bone-300 leading-relaxed">{renderInlineText(l.fp_vi)}</span>
                              </div>
                              <div>
                                <span className="font-mono text-xs uppercase text-defend font-bold block">Cách tinh chỉnh:</span>
                                <span className="text-bone-300 leading-relaxed">{renderInlineText(l.tuning_vi)}</span>
                              </div>
                            </div>
                          </div>
                        ))}
                      </div>
                    </div>
                  )}

                  {/* ⑤ CÁCH CHẶN: bảng biện pháp kèm cấu hình & ảnh hưởng phụ */}
                  {row.num === 5 && (
                    <div className="space-y-2">
                      <div className="font-mono text-xs uppercase tracking-wider text-bone-400 font-bold">
                        BIỆN PHÁP PHÒNG NGỪA &amp; TÁC ĐỘNG VẬN HÀNH:
                      </div>
                      <div className="overflow-x-auto border border-line rounded-xs">
                        <table className="w-full table-fixed text-left border-collapse text-sm">
                          <thead>
                            <tr className="border-b border-line bg-surface-elevated font-mono text-xs text-bone-300">
                              <th className="p-2.5 w-[20%]">Biện pháp</th>
                              <th className="p-2.5 w-[32%]">Cấu hình cụ thể</th>
                              <th className="p-2.5 w-[23%]">Áp dụng cho</th>
                              <th className="p-2.5 w-[25%] text-caution">Ảnh hưởng phụ</th>
                            </tr>
                          </thead>
                          <tbody className="divide-y divide-line">
                            {playbook.mitigation.items.map((m, idx) => (
                              <tr key={idx} className="align-top bg-surface">
                                <td className="p-2.5 [overflow-wrap:anywhere]">
                                  <div className="font-bold text-bone-100">{renderInlineText(m.control)}</div>
                                  <span className="font-mono text-xs text-defend">{m.mitre_id}</span>
                                </td>
                                <td className="p-2.5 text-bone-200 leading-relaxed [overflow-wrap:anywhere]">{renderInlineText(m.config_vi)}</td>
                                <td className="p-2.5 text-bone-300 leading-relaxed [overflow-wrap:anywhere]">{renderInlineText(m.applies_to)}</td>
                                <td className="p-2.5 text-bone-300 leading-relaxed [overflow-wrap:anywhere]">{renderInlineText(m.side_effect_vi)}</td>
                              </tr>
                            ))}
                          </tbody>
                        </table>
                      </div>
                    </div>
                  )}
                </div>
              )}
            </div>
          )
        })}
      </div>

      {/* Footer: Liên kết sang Case Study nếu technique xuất hiện trong case */}
      {caseLinks.length > 0 && (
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
