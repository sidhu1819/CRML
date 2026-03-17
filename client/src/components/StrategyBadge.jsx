const STRATEGY_META = {
  full_hybrid              : { label: 'Full hybrid',        bg: '#E1F5EE', color: '#085041' },
  partial_content_heavy    : { label: 'Content-led',        bg: '#FAEEDA', color: '#633806' },
  cold_start_interests     : { label: 'Interest match',     bg: '#EEEDFE', color: '#3C3489' },
  cold_start_popularity    : { label: 'Top rated',          bg: '#E6F1FB', color: '#0C447C' },
  popularity_fallback      : { label: 'Popular courses',    bg: '#E6F1FB', color: '#0C447C' },
  blend_fallback_popularity: { label: 'Popular courses',    bg: '#E6F1FB', color: '#0C447C' },
}

export default function StrategyBadge({ strategy }) {
  const meta = STRATEGY_META[strategy] || {
    label: strategy, bg: '#f0f0ec', color: '#666'
  }
  return (
    <span style={{
      fontSize     : '11px',
      padding      : '3px 8px',
      borderRadius : '99px',
      background   : meta.bg,
      color        : meta.color,
      fontWeight   : '500',
    }}>
      {meta.label}
    </span>
  )
}