import { memo, useMemo, useState } from 'react'
import { useSearchParams } from 'react-router-dom'
import { useQuery } from '@tanstack/react-query'
import Fuse from 'fuse.js'
import {
  Bookmark,
  BookOpen,
  ChevronDown,
  ChevronRight,
  Flame,
  Filter,
  Info,
  Search,
  Sparkles,
  X,
} from 'lucide-react'
import { apiFetch } from '@/lib/api'
import { getTacticMeta } from '@/lib/tacticTheme'
import type {
  AttackDomain,
  MatrixPayload,
  MatrixTacticColumn,
  MatrixTechniqueItem,
} from '@/lib/types'
import { cn } from '@/lib/utils'
import { useBookmarks, useCoverageLayers } from '@/hooks/useUserData'
import { useUiStore } from '@/stores/useUiStore'

type HeatmapMode = 'off' | 'popularity' | 'coverage'

const DOMAIN_TABS: Array<{ id: AttackDomain; label: string; desc: string }> = [
  { id: 'enterprise-attack', label: 'Enterprise', desc: 'IT, Cloud, Windows/Linux/macOS, AI' },
  { id: 'mobile-attack', label: 'Mobile', desc: 'Android & iOS' },
  { id: 'ics-attack', label: 'ICS / OT', desc: 'Hệ thống điều khiển công nghiệp' },
]

function heatColorClass(ratio: number): string {
  if (ratio <= 0) return ''
  if (ratio < 0.2) return 'border-l-4 border-l-cyan-500/60 bg-cyan-500/[0.06]'
  if (ratio < 0.45) return 'border-l-4 border-l-amber-500/70 bg-amber-500/[0.09]'
  if (ratio < 0.75) return 'border-l-4 border-l-orange-500/80 bg-orange-500/[0.13]'
  return 'border-l-4 border-l-rose-500 bg-rose-500/[0.18]'
}

interface TacticColumnProps {
  column: MatrixTacticColumn
  domain: AttackDomain
  heatmapMode: HeatmapMode
  maxUsage: number
  bookmarkedIds: Set<string>
  coveredIds: Map<string, number>
  playbookIds: Set<string>
  playbookParentIds: Set<string>
  autoExpandPlaybooks: boolean
  onOpenTechnique: (attackId: string, domain: AttackDomain) => void
}

const TacticColumnCard = memo(function TacticColumnCard({
  column,
  domain,
  heatmapMode,
  maxUsage,
  bookmarkedIds,
  coveredIds,
  playbookIds,
  playbookParentIds,
  autoExpandPlaybooks,
  onOpenTechnique,
}: TacticColumnProps) {
  const [expandedParents, setExpandedParents] = useState<Record<string, boolean>>({})
  const activeAttackId = useUiStore((s) => s.selectedTechnique?.attackId)
  const meta = getTacticMeta(column.shortname)
  const Icon = meta.icon

  const toggleSub = (attackId: string) => {
    setExpandedParents((prev) => ({ ...prev, [attackId]: !prev[attackId] }))
  }

  return (
    <div className="flex w-[256px] shrink-0 flex-col rounded-xs border border-line bg-surface-elevated">
      {/* Sticky Tactic Header */}
      <div
        title={meta.viHint}
        className="sticky top-0 z-10 border-b border-line bg-surface-elevated p-3"
        style={{ borderTop: `3px solid ${meta.accentHex}` }}
      >
        <div className="flex items-center justify-between gap-1.5">
          <span className="font-mono text-xs font-semibold text-bone-400">
            {column.attack_id}
          </span>
          <div className="flex items-center gap-1">
            {meta.isSplitV19 && (
              <span className="rounded-xs border border-attack/40 bg-attack/10 px-1.5 py-0.5 font-mono text-xs font-semibold text-attack">
                v19
              </span>
            )}
            <span className="rounded-xs border border-line bg-surface px-1.5 py-0.5 font-mono text-xs font-semibold text-bone-300">
              {column.techniques.length}
            </span>
          </div>
        </div>

        <div className="mt-1 flex items-center gap-1.5">
          <Icon className="h-4 w-4 shrink-0" style={{ color: meta.accentHex }} />
          <h3 className="font-mono text-xs font-bold leading-snug text-bone-100 truncate uppercase tracking-tight">
            {column.name}
          </h3>
        </div>
        <p className="mt-0.5 font-sans text-sm font-semibold text-bone-100 truncate">
          {meta.viTitle}
        </p>
        <p className="mt-0.5 font-sans text-xs text-bone-400 line-clamp-2 leading-snug">
          {meta.viHint}
        </p>
      </div>

      {/* Danh sách Technique trong cột */}
      <div className="flex-1 space-y-1.5 p-2">
        {column.techniques.map((tech: MatrixTechniqueItem) => {
          const hasDirectPlaybook = playbookIds.has(tech.attack_id)
          const hasChildPlaybook = playbookParentIds.has(tech.attack_id)
          const isExpanded = Boolean(expandedParents[tech.attack_id]) || (autoExpandPlaybooks && hasChildPlaybook)
          const isBookmarked = bookmarkedIds.has(tech.attack_id)
          const covScore = coveredIds.get(tech.attack_id)

          let heatClass = ''
          if (heatmapMode === 'popularity' && maxUsage > 0) {
            heatClass = heatColorClass(tech.usage_count / maxUsage)
          } else if (heatmapMode === 'coverage') {
            heatClass =
              covScore !== undefined
                ? covScore >= 70
                  ? 'border-l-4 border-l-defend bg-defend/10'
                  : 'border-l-4 border-l-caution bg-caution/10'
                : 'opacity-65'
          }

          const isActive = tech.attack_id === activeAttackId

          return (
            <div
              key={tech.attack_id}
              className={cn(
                'rounded-xs border border-line bg-surface transition-colors hover:border-line-strong',
                heatClass,
                isActive && '!border-attack !bg-attack/15 z-10',
              )}
            >
              <div className="flex items-start justify-between gap-1 p-2">
                <button
                  type="button"
                  onClick={() => onOpenTechnique(tech.attack_id, domain)}
                  className="flex-1 text-left"
                >
                  <div className="flex flex-wrap items-center gap-1">
                    <span
                      className={cn(
                        'font-mono text-xs font-semibold',
                        isActive ? 'text-attack font-bold' : 'text-bone-300',
                      )}
                    >
                      {tech.attack_id}
                    </span>
                    {(hasDirectPlaybook || hasChildPlaybook) && (
                      <span
                        title={
                          hasDirectPlaybook
                            ? 'Đã có Hồ sơ 5 mắt xích chuyên sâu'
                            : 'Có kỹ thuật nhánh đã biên soạn Hồ sơ 5 mắt xích'
                        }
                        className="rounded-xs border border-defend/50 bg-defend/10 px-1 py-0.2 font-mono text-xs font-bold text-defend"
                      >
                        5M
                      </span>
                    )}
                    {tech.is_new && (
                      <span className="rounded-xs border border-defend/40 bg-defend/15 px-1 py-0.2 font-mono text-xs font-bold text-defend">
                        NEW
                      </span>
                    )}
                    {!tech.is_new && tech.is_changed && (
                      <span className="rounded-xs border border-caution/40 bg-caution/10 px-1 py-0.2 font-mono text-xs text-caution">
                        Đổi
                      </span>
                    )}
                    {isBookmarked && (
                      <Bookmark className="h-3 w-3 text-caution fill-caution" />
                    )}
                  </div>
                  <div className="mt-0.5 text-[13px] font-medium leading-snug text-bone-100">
                    {tech.name}
                  </div>
                  {heatmapMode === 'popularity' && tech.usage_count > 0 && (
                    <div className="mt-1 font-mono text-xs text-attack">
                      {tech.usage_count} Groups/Software
                    </div>
                  )}
                </button>

                {tech.subtechnique_count > 0 && (
                  <button
                    type="button"
                    onClick={() => toggleSub(tech.attack_id)}
                    aria-expanded={isExpanded}
                    aria-label={`Mở ${tech.subtechnique_count} sub-techniques của ${tech.attack_id}`}
                    className="inline-flex items-center gap-0.5 rounded-xs border border-line bg-surface-elevated px-1.5 py-0.5 font-mono text-xs text-bone-400 hover:text-bone-100 hover:border-line-strong"
                  >
                    <span>.{tech.subtechnique_count}</span>
                    {isExpanded ? (
                      <ChevronDown className="h-3 w-3" />
                    ) : (
                      <ChevronRight className="h-3 w-3" />
                    )}
                  </button>
                )}
              </div>

              {/* Accordion Sub-techniques (chỉ mount khi mở để cuộn 60fps siêu mượt) */}
              {isExpanded && tech.subtechniques.length > 0 && (
                <div className="border-t border-line bg-surface-elevated p-1.5 space-y-1">
                  {tech.subtechniques.map((sub) => {
                    const isSubActive = sub.attack_id === activeAttackId
                    const subHasPlaybook = playbookIds.has(sub.attack_id)
                    return (
                      <button
                        key={sub.attack_id}
                        type="button"
                        onClick={() => onOpenTechnique(sub.attack_id, domain)}
                        className={cn(
                          'flex w-full items-center justify-between gap-1 rounded-xs px-2 py-1 text-left text-xs transition-colors',
                          isSubActive
                            ? 'border border-attack bg-attack/15 font-bold text-attack'
                            : 'hover:bg-surface',
                        )}
                      >
                        <span className="truncate text-bone-200">
                          <span className="font-mono text-bone-400 mr-1">
                            {sub.attack_id.split('.')[1] ? `.${sub.attack_id.split('.')[1]}` : sub.attack_id}
                          </span>
                          {sub.name}
                        </span>
                        <span className="flex items-center gap-1 shrink-0">
                          {subHasPlaybook && (
                            <span className="rounded-xs border border-defend/50 bg-defend/10 px-1 font-mono text-xs font-bold text-defend">
                              5M
                            </span>
                          )}
                          {sub.is_new && (
                            <span className="rounded-xs bg-defend/15 px-1 font-mono text-xs text-defend">
                              NEW
                            </span>
                          )}
                        </span>
                      </button>
                    )
                  })}
                </div>
              )}
            </div>
          )
        })}
      </div>
    </div>
  )
})

export function MatrixPage() {
  const [searchParams, setSearchParams] = useSearchParams()
  const openTechnique = useUiStore((s) => s.openTechnique)

  const domainParam = (searchParams.get('domain') as AttackDomain) || 'enterprise-attack'
  const domain: AttackDomain = DOMAIN_TABS.some((d) => d.id === domainParam)
    ? domainParam
    : 'enterprise-attack'

  const [searchText, setSearchText] = useState(searchParams.get('q') ?? '')
  const [selectedPlatform, setSelectedPlatform] = useState<string>('ALL')
  const [heatmapMode, setHeatmapMode] = useState<HeatmapMode>('off')
  const [onlyNew, setOnlyNew] = useState(false)
  const [onlyBookmarked, setOnlyBookmarked] = useState(false)
  const [onlyPlaybooks, setOnlyPlaybooks] = useState(false)
  const [showSplitBanner, setShowSplitBanner] = useState(true)

  const { data: matrix, isLoading } = useQuery({
    queryKey: ['matrix', domain],
    queryFn: () => apiFetch<MatrixPayload>(`/api/matrix/${domain}`),
  })

  const { data: playbookListData } = useQuery({
    queryKey: ['playbook-ids'],
    queryFn: () => apiFetch<{ attack_ids: string[] }>('/api/detection/playbooks'),
  })

  const { playbookIds, playbookParentIds } = useMemo(() => {
    const exact = new Set<string>(playbookListData?.attack_ids ?? [])
    const parents = new Set<string>()
    for (const id of exact) {
      if (id.includes('.')) {
        parents.add(id.split('.')[0])
      }
    }
    return { playbookIds: exact, playbookParentIds: parents }
  }, [playbookListData])

  const { bookmarks } = useBookmarks()
  const { layers } = useCoverageLayers(domain)

  const bookmarkedIds = useMemo(
    () =>
      new Set(
        bookmarks.filter((b) => b.domain === domain).map((b) => b.attack_id),
      ),
    [bookmarks, domain],
  )

  const coveredIds = useMemo(() => {
    const map = new Map<string, number>()
    const activeLayer = layers[0]
    if (activeLayer) {
      for (const item of activeLayer.techniques ?? []) {
        map.set(item.techniqueID, item.score ?? 100)
      }
    }
    return map
  }, [layers])

  // Chỉ mục Fuse.js trên client cho phản hồi gõ phím tức thì (< 5ms)
  const matchedIds = useMemo(() => {
    const q = searchText.trim()
    if (!q || !matrix) return null

    const catalog: Array<{ attack_id: string; name: string; sub_names: string }> = []
    for (const col of matrix.tactics) {
      for (const t of col.techniques) {
        catalog.push({
          attack_id: t.attack_id,
          name: t.name,
          sub_names: t.subtechniques
            .map((s) => `${s.attack_id} ${s.name}`)
            .join(' '),
        })
      }
    }

    const fuse = new Fuse(catalog, {
      keys: [
        { name: 'attack_id', weight: 2 },
        { name: 'name', weight: 1.5 },
        { name: 'sub_names', weight: 1 },
      ],
      threshold: 0.3,
      ignoreLocation: true,
    })

    return new Set(fuse.search(q).map((r) => r.item.attack_id))
  }, [matrix, searchText])

  const { filteredColumns, maxUsage, visibleTechCount } = useMemo(() => {
    if (!matrix) {
      return { filteredColumns: [] as MatrixTacticColumn[], maxUsage: 1, visibleTechCount: 0 }
    }

    let highest = 1
    const uniqueVisible = new Set<string>()

    const cols = matrix.tactics.map((col) => {
      const techs = col.techniques.filter((t) => {
        if (matchedIds && !matchedIds.has(t.attack_id)) return false
        if (selectedPlatform !== 'ALL' && !t.platforms.includes(selectedPlatform)) {
          const subHasPlatform = t.subtechniques.some((s) =>
            s.platforms.includes(selectedPlatform),
          )
          if (!subHasPlatform) return false
        }
        if (onlyNew && !t.is_new && !t.subtechniques.some((s) => s.is_new)) {
          return false
        }
        if (onlyBookmarked && !bookmarkedIds.has(t.attack_id)) {
          return false
        }
        if (onlyPlaybooks && !playbookIds.has(t.attack_id) && !playbookParentIds.has(t.attack_id)) {
          return false
        }
        return true
      })

      for (const t of techs) {
        uniqueVisible.add(t.attack_id)
        if (t.usage_count > highest) highest = t.usage_count
      }

      return { ...col, techniques: techs }
    })

    return {
      filteredColumns: cols,
      maxUsage: highest,
      visibleTechCount: uniqueVisible.size,
    }
  }, [matrix, matchedIds, selectedPlatform, onlyNew, onlyBookmarked, onlyPlaybooks, bookmarkedIds, playbookIds, playbookParentIds])

  const switchDomain = (next: AttackDomain) => {
    setSelectedPlatform('ALL')
    setSearchParams({ domain: next })
  }

  return (
    <div className="space-y-4">
      {/* Thanh tiêu đề & chuyển Domain */}
      <div className="flex flex-col justify-between gap-4 lg:flex-row lg:items-center border-b border-line pb-4">
        <div>
          <h1 className="font-display text-2xl sm:text-3xl font-bold text-bone-100 flex flex-wrap items-center gap-2.5">
            <span>Matrix Explorer</span>
            {matrix && (
              <span className="rounded-xs border border-line bg-surface-elevated px-2.5 py-0.5 font-mono text-xs text-bone-300">
                v{matrix.version} · {matrix.tactics.length} Tactics · {visibleTechCount} Techniques
              </span>
            )}
          </h1>
          <p className="text-sm text-bone-400 mt-1">
            Nhấn vào bất kỳ Technique nào để mở Hồ sơ 5 mắt xích &amp; Detection Strategy. Nhãn{' '}
            <span className="font-mono text-xs font-bold px-1.5 py-0.5 rounded-xs border border-defend/50 bg-defend/10 text-defend">
              5M
            </span>{' '}
            đánh dấu kỹ thuật đã biên soạn hồ sơ chuyên sâu.
          </p>
        </div>

        <div className="inline-flex rounded-xs border border-line bg-surface-elevated p-1 self-start">
          {DOMAIN_TABS.map((tab) => (
            <button
              key={tab.id}
              type="button"
              onClick={() => switchDomain(tab.id)}
              title={tab.desc}
              className={cn(
                'rounded-xs px-3.5 py-1.5 font-mono text-xs font-semibold transition-colors whitespace-nowrap',
                domain === tab.id
                  ? 'bg-attack text-[#0A0C0B] font-bold'
                  : 'text-bone-400 hover:text-bone-100 hover:bg-surface',
              )}
            >
              {tab.label}
            </button>
          ))}
        </div>
      </div>

      {/* Banner giải thích việc tách Defense Evasion -> Stealth & Defense Impairment (v19+) */}
      {domain === 'enterprise-attack' && showSplitBanner && (
        <div className="flex items-start justify-between gap-4 rounded-xs border border-line bg-surface-elevated px-4 py-3 text-sm text-bone-200">
          <div className="flex items-start gap-2.5">
            <Info className="h-4 w-4 text-attack shrink-0 mt-0.5" />
            <div>
              <strong className="text-bone-100">Lưu ý cho người học:</strong> Nhiều giáo trình cũ vẫn ghi Enterprise có{' '}
              <em>&ldquo;14 Tactics&rdquo;</em>. Từ <strong>ATT&amp;CK v19 (04/2026)</strong>, tactic{' '}
              <code className="font-mono text-xs text-bone-100">Defense Evasion (TA0005)</code> đã được tách thành{' '}
              <strong className="text-defend">Stealth (TA0005 — ẩn mình ngụy trang)</strong>{' '}
              và{' '}
              <strong className="text-attack">
                Defense Impairment (TA0112 — chủ động tắt/phá công cụ bảo mật)
              </strong>
              , nâng tổng số lên <strong>15 cột Tactic</strong>.
            </div>
          </div>
          <button
            type="button"
            onClick={() => setShowSplitBanner(false)}
            aria-label="Ẩn thông báo giải thích 15 tactics"
            className="text-bone-400 hover:text-bone-100"
          >
            <X className="h-4 w-4" />
          </button>
        </div>
      )}

      {/* Thanh công cụ Lọc, Tìm kiếm & Heatmap */}
      <div className="rounded-xs border border-line bg-surface-elevated p-3 flex flex-wrap items-center justify-between gap-3">
        <div className="flex flex-wrap items-center gap-2 flex-1 min-w-[260px]">
          <div className="relative flex-1 min-w-[220px] max-w-sm">
            <Search className="pointer-events-none absolute left-3 top-1/2 -translate-y-1/2 h-4 w-4 text-bone-400" />
            <input
              type="search"
              value={searchText}
              onChange={(e) => setSearchText(e.target.value)}
              placeholder="Lọc nhanh theo ID hoặc tên (vd: LSASS, PowerShell, T1562)..."
              className="w-full rounded-xs border border-line bg-surface pl-9 pr-3 py-1.5 text-xs text-bone-100 placeholder:text-bone-500 focus:border-attack focus:outline-none"
            />
          </div>

          {/* Lọc Platform */}
          <div className="inline-flex items-center gap-1.5">
            <Filter className="h-3.5 w-3.5 text-bone-400" />
            <select
              aria-label="Lọc theo nền tảng Platform"
              value={selectedPlatform}
              onChange={(e) => setSelectedPlatform(e.target.value)}
              className="rounded-xs border border-line bg-surface px-2.5 py-1.5 text-xs text-bone-200 focus:border-attack focus:outline-none"
            >
              <option value="ALL">Tất cả Platform ({matrix?.platforms.length ?? 0})</option>
              {(matrix?.platforms ?? []).map((pf) => (
                <option key={pf} value={pf}>
                  {pf}
                </option>
              ))}
            </select>
          </div>

          <button
            type="button"
            onClick={() => setOnlyPlaybooks((v) => !v)}
            className={cn(
              'inline-flex items-center gap-1.5 rounded-xs border px-2.5 py-1.5 font-mono text-xs font-semibold transition-colors whitespace-nowrap',
              onlyPlaybooks
                ? 'border-defend bg-defend/15 text-defend'
                : 'border-line bg-surface text-bone-300 hover:border-line-strong hover:text-bone-100',
            )}
          >
            <BookOpen className="h-3.5 w-3.5" />
            <span>Hồ sơ 5 mắt xích ({playbookIds.size})</span>
          </button>

          <button
            type="button"
            onClick={() => setOnlyNew((v) => !v)}
            className={cn(
              'inline-flex items-center gap-1 rounded-xs border px-2.5 py-1.5 font-mono text-xs font-medium transition-colors whitespace-nowrap',
              onlyNew
                ? 'border-defend bg-defend/15 text-defend'
                : 'border-line bg-surface text-bone-300 hover:border-line-strong hover:text-bone-100',
            )}
          >
            <Sparkles className="h-3.5 w-3.5" />
            <span>Mới ở bản này</span>
          </button>

          <button
            type="button"
            onClick={() => setOnlyBookmarked((v) => !v)}
            className={cn(
              'inline-flex items-center gap-1 rounded-xs border px-2.5 py-1.5 font-mono text-xs font-medium transition-colors whitespace-nowrap',
              onlyBookmarked
                ? 'border-caution bg-caution/15 text-caution'
                : 'border-line bg-surface text-bone-300 hover:border-line-strong hover:text-bone-100',
            )}
          >
            <Bookmark className="h-3.5 w-3.5" />
            <span>Bookmark ({bookmarkedIds.size})</span>
          </button>
        </div>

        {/* Chế độ Heatmap */}
        <div className="flex items-center gap-1.5">
          <Flame className="h-4 w-4 text-attack" />
          <span className="font-mono text-xs text-bone-400">Heatmap:</span>
          {(
            [
              { id: 'off', label: 'Tắt' },
              { id: 'popularity', label: 'Độ phổ biến thực tế' },
              { id: 'coverage', label: 'Coverage của tôi' },
            ] as const
          ).map((mode) => (
            <button
              key={mode.id}
              type="button"
              onClick={() => setHeatmapMode(mode.id)}
              className={cn(
                'rounded-xs px-2.5 py-1 font-mono text-xs font-medium transition-colors whitespace-nowrap border',
                heatmapMode === mode.id
                  ? 'border-attack bg-attack/15 text-attack font-bold'
                  : 'border-transparent text-bone-400 hover:text-bone-100 hover:border-line',
              )}
            >
              {mode.label}
            </button>
          ))}
        </div>
      </div>

      {/* Bảng Ma trận cuộn ngang & dọc mượt 60fps */}
      {isLoading ? (
        <div className="flex gap-3 overflow-hidden">
          {Array.from({ length: 6 }).map((_, idx) => (
            <div
              key={idx}
              className="h-[540px] w-[256px] shrink-0 animate-pulse rounded-xs bg-surface-elevated border border-line"
            />
          ))}
        </div>
      ) : (
        <div
          role="region"
          aria-label={`Ma trận MITRE ATT&CK ${domain}`}
          tabIndex={0}
          className="overflow-x-auto pb-4 max-h-[calc(100vh-250px)] focus:outline-none focus-visible:ring-1 focus-visible:ring-attack"
        >
          <div className="flex items-start gap-3 min-w-max pr-2">
            {filteredColumns.map((col) => (
              <TacticColumnCard
                key={col.attack_id}
                column={col}
                domain={domain}
                heatmapMode={heatmapMode}
                maxUsage={maxUsage}
                bookmarkedIds={bookmarkedIds}
                coveredIds={coveredIds}
                playbookIds={playbookIds}
                playbookParentIds={playbookParentIds}
                autoExpandPlaybooks={onlyPlaybooks}
                onOpenTechnique={openTechnique}
              />
            ))}
          </div>
        </div>
      )}
    </div>
  )
}
