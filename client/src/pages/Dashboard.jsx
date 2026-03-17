import { useEffect, useState } from 'react'
import { useAuth } from '../context/AuthContext'
import { useRecommendations } from '../hooks/useRecommendations'
import CourseCard from '../components/CourseCard.jsx'
import StrategyBadge from '../components/StrategyBadge.jsx'
import EmptyState from '../components/EmptyState.jsx'
import Navbar from '../components/Navbar.jsx'

const TOP_N_OPTIONS = [5, 10, 20]

export default function Dashboard() {
  const { student }                                      = useAuth()
  const { recommendations, strategy, meta,
          loading, error, fetch, submitRating }          = useRecommendations()
  const [topN,       setTopN]                            = useState(10)
  const [rateMsg,    setRateMsg]                         = useState('')
  const [mlStatus,   setMlStatus]                        = useState(null)

  // Load recommendations on mount
  useEffect(() => { fetch(topN) }, [])

  const handleTopNChange = (n) => {
    setTopN(n)
    fetch(n)
  }

  const handleRate = async (course_id, rating) => {
    const result = await submitRating(course_id, rating)
    if (result.success) {
      setRateMsg('Rating saved! Your recommendations will improve.')
      setTimeout(() => setRateMsg(''), 3000)
    }
  }

  return (
    <div style={{ minHeight: '100vh', background: '#f9f9f7' }}>

      <style>{`
        @keyframes fadeUp {
          from { opacity: 0; transform: translateY(12px); }
          to   { opacity: 1; transform: translateY(0); }
        }
        @keyframes spin {
          to { transform: rotate(360deg); }
        }
      `}</style>

      <Navbar />

      <div style={{ maxWidth: '1100px', margin: '0 auto', padding: '24px 16px' }}>

        {/* ── Header ─────────────────────────────── */}
        <div style={{
          display        : 'flex',
          alignItems     : 'flex-start',
          justifyContent : 'space-between',
          flexWrap       : 'wrap',
          gap            : '12px',
          marginBottom   : '24px',
        }}>
          <div>
            <h1 style={{ fontSize: '22px', fontWeight: '600', margin: '0 0 4px' }}>
              Hi {student?.name?.split(' ')[0]},
            </h1>
            <p style={{ fontSize: '14px', color: '#666', margin: 0 }}>
              Here are your personalised course recommendations
            </p>
          </div>

          <div style={{ display: 'flex', alignItems: 'center', gap: '8px', flexWrap: 'wrap' }}>
            {strategy && <StrategyBadge strategy={strategy} />}
            <button
              onClick  = {() => fetch(topN)}
              disabled = {loading}
              style={{
                fontSize     : '13px',
                padding      : '7px 14px',
                borderRadius : '8px',
                border       : '0.5px solid #e5e5e0',
                background   : '#fff',
                cursor       : loading ? 'not-allowed' : 'pointer',
                color        : '#444',
              }}
            >
              {loading ? 'Loading...' : 'Refresh'}
            </button>
          </div>
        </div>

        {/* ── Student profile strip ───────────────── */}
        <div style={{
          display         : 'flex',
          gap             : '12px',
          marginBottom    : '24px',
          flexWrap        : 'wrap',
        }}>
          {[
            { label: 'Branch',    value: student?.branch },
            { label: 'CGPA',      value: student?.cgpa },
            { label: 'Interests', value: student?.interests?.slice(0, 2).join(', ') || '—' },
            { label: 'Recommendations', value: recommendations.length },
          ].map(({ label, value }) => (
            <div key={label} style={{
              background   : '#fff',
              border       : '0.5px solid #e5e5e0',
              borderRadius : '10px',
              padding      : '10px 14px',
              minWidth     : '100px',
            }}>
              <p style={{ fontSize: '11px', color: '#aaa', margin: '0 0 2px' }}>{label}</p>
              <p style={{ fontSize: '14px', fontWeight: '500', margin: 0 }}>{value ?? '—'}</p>
            </div>
          ))}
        </div>

        {/* ── Controls ────────────────────────────── */}
        <div style={{
          display        : 'flex',
          alignItems     : 'center',
          justifyContent : 'space-between',
          marginBottom   : '16px',
          flexWrap       : 'wrap',
          gap            : '8px',
        }}>
          <p style={{ fontSize: '13px', color: '#888', margin: 0 }}>
            {loading
              ? 'Finding courses for you...'
              : `${recommendations.length} courses found`}
            {meta && (
              <span style={{ marginLeft: '8px', color: '#bbb' }}>
                · {meta.response_time_s}s
              </span>
            )}
          </p>

          {/* Show N buttons */}
          <div style={{ display: 'flex', gap: '4px' }}>
            <span style={{ fontSize: '12px', color: '#888', alignSelf: 'center', marginRight: '4px' }}>
              Show:
            </span>
            {TOP_N_OPTIONS.map(n => (
              <button
                key     = {n}
                onClick = {() => handleTopNChange(n)}
                style={{
                  fontSize     : '12px',
                  padding      : '4px 10px',
                  borderRadius : '6px',
                  border       : `0.5px solid ${topN === n ? '#7F77DD' : '#e5e5e0'}`,
                  background   : topN === n ? '#EEEDFE' : 'transparent',
                  color        : topN === n ? '#534AB7' : '#666',
                  cursor       : 'pointer',
                  fontWeight   : topN === n ? '500' : '400',
                }}
              >
                {n}
              </button>
            ))}
          </div>
        </div>

        {/* ── Rating success toast ─────────────────── */}
        {rateMsg && (
          <div style={{
            padding      : '10px 14px',
            borderRadius : '8px',
            background   : '#E1F5EE',
            color        : '#085041',
            fontSize     : '13px',
            marginBottom : '16px',
            fontWeight   : '500',
          }}>
            {rateMsg}
          </div>
        )}

        {/* ── Error state ──────────────────────────── */}
        {error && !loading && (
          <div style={{
            padding      : '14px',
            borderRadius : '10px',
            background   : '#FCEBEB',
            color        : '#A32D2D',
            fontSize     : '13px',
            marginBottom : '16px',
          }}>
            {error}
            <button
              onClick = {() => fetch(topN)}
              style={{
                marginLeft   : '12px',
                fontSize     : '12px',
                padding      : '3px 8px',
                borderRadius : '6px',
                border       : '0.5px solid #A32D2D',
                background   : 'transparent',
                color        : '#A32D2D',
                cursor       : 'pointer',
              }}
            >
              Retry
            </button>
          </div>
        )}

        {/* ── Loading spinner ──────────────────────── */}
        {loading && (
          <div style={{ display: 'flex', justifyContent: 'center', padding: '60px' }}>
            <div style={{
              width        : '32px',
              height       : '32px',
              borderRadius : '50%',
              border       : '2px solid #EEEDFE',
              borderTop    : '2px solid #7F77DD',
              animation    : 'spin 0.8s linear infinite',
            }} />
          </div>
        )}

        {/* ── Empty state ──────────────────────────── */}
        {!loading && !error && recommendations.length === 0 && (
          <EmptyState onRetry={() => fetch(topN)} />
        )}

        {/* ── Course cards grid ────────────────────── */}
        {!loading && recommendations.length > 0 && (
          <div style={{
            display               : 'grid',
            gridTemplateColumns   : 'repeat(auto-fill, minmax(280px, 1fr))',
            gap                   : '16px',
          }}>
            {recommendations.map((course, i) => (
              <CourseCard
                key    = {course.course_id}
                course = {course}
                index  = {i}
                onRate = {handleRate}
              />
            ))}
          </div>
        )}

        {/* ── Meta debug strip ─────────────────────── */}
        {meta && !loading && (
          <div style={{
            marginTop    : '32px',
            padding      : '12px 16px',
            borderRadius : '10px',
            background   : '#fff',
            border       : '0.5px solid #e5e5e0',
            fontSize     : '12px',
            color        : '#aaa',
            display      : 'flex',
            gap          : '20px',
            flexWrap     : 'wrap',
          }}>
            <span>Strategy: <b style={{ color: '#666' }}>{meta.strategy || strategy}</b></span>
            <span>CGPA: <b style={{ color: '#666' }}>{meta.cgpa}</b></span>
            <span>Ratings given: <b style={{ color: '#666' }}>{meta.n_ratings_by_student}</b></span>
            <span>Response: <b style={{ color: '#666' }}>{meta.response_time_s}s</b></span>
            <span>Model: <b style={{ color: '#666' }}>{meta.model_version}</b></span>
          </div>
        )}

      </div>
    </div>
  )
}