import { useState } from 'react'

const DIFFICULTY_LABEL = { 1: 'Beginner', 2: 'Intermediate', 3: 'Advanced' }
const DIFFICULTY_COLOR = {
  1: { bg: '#E1F5EE', color: '#085041' },
  2: { bg: '#FAEEDA', color: '#633806' },
  3: { bg: '#FAECE7', color: '#712B13' },
}

function StarRating({ onRate }) {
  const [hovered, setHovered] = useState(0)
  const [selected, setSelected] = useState(0)
  const [submitted, setSubmitted] = useState(false)

  const handleRate = async (score) => {
    setSelected(score)
    setSubmitted(true)
    await onRate(score)
  }

  if (submitted) {
    return (
      <div style={{ fontSize: '12px', color: '#1D9E75', fontWeight: '500' }}>
        Rated {selected}/5 — thanks!
      </div>
    )
  }

  return (
    <div style={{ display: 'flex', alignItems: 'center', gap: '2px' }}>
      <span style={{ fontSize: '11px', color: '#888', marginRight: '4px' }}>
        Rate:
      </span>
      {[1, 2, 3, 4, 5].map(star => (
        <button
          key={star}
          onClick={() => handleRate(star)}
          onMouseEnter={() => setHovered(star)}
          onMouseLeave={() => setHovered(0)}
          style={{
            background  : 'none',
            border      : 'none',
            cursor      : 'pointer',
            fontSize    : '16px',
            color       : star <= (hovered || selected) ? '#EF9F27' : '#ddd',
            padding     : '0',
            lineHeight  : '1',
          }}
        >
          ★
        </button>
      ))}
    </div>
  )
}

function SkillTag({ skill }) {
  return (
    <span style={{
      fontSize     : '11px',
      padding      : '2px 7px',
      borderRadius : '4px',
      background   : '#EEEDFE',
      color        : '#534AB7',
      whiteSpace   : 'nowrap',
    }}>
      {skill}
    </span>
  )
}

function MatchBar({ score }) {
  const pct = Math.round(score * 100)
  return (
    <div style={{ display: 'flex', alignItems: 'center', gap: '8px' }}>
      <div style={{
        flex         : 1,
        height       : '4px',
        borderRadius : '2px',
        background   : '#f0f0ec',
      }}>
        <div style={{
          width        : `${pct}%`,
          height       : '100%',
          borderRadius : '2px',
          background   : pct > 70 ? '#1D9E75' : pct > 40 ? '#EF9F27' : '#7F77DD',
          transition   : 'width 0.6s ease',
        }} />
      </div>
      <span style={{
        fontSize   : '12px',
        fontWeight : '500',
        color      : '#333',
        minWidth   : '36px',
      }}>
        {pct}%
      </span>
    </div>
  )
}

export default function CourseCard({ course, onRate, index }) {
  const [expanded, setExpanded] = useState(false)

  const diff  = DIFFICULTY_COLOR[course.difficulty] || DIFFICULTY_COLOR[2]
  const label = DIFFICULTY_LABEL[course.difficulty] || 'Intermediate'

  const skills = course.skills
    ? course.skills.split(',').map(s => s.trim()).filter(Boolean).slice(0, 4)
    : []

  return (
    <div style={{
      background   : '#fff',
      border       : '0.5px solid #e5e5e0',
      borderRadius : '12px',
      padding      : '16px',
      display      : 'flex',
      flexDirection: 'column',
      gap          : '12px',
      transition   : 'border-color 0.15s',
      cursor       : 'default',
      animationName: 'fadeUp',
      animationDuration: '0.3s',
      animationFillMode: 'both',
      animationDelay: `${index * 0.04}s`,
    }}
    onMouseEnter={e => e.currentTarget.style.borderColor = '#7F77DD'}
    onMouseLeave={e => e.currentTarget.style.borderColor = '#e5e5e0'}
    >

      {/* Top row: rank badge + difficulty */}
      <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center' }}>
        <div style={{
          width           : '24px',
          height          : '24px',
          borderRadius    : '6px',
          background      : '#EEEDFE',
          display         : 'flex',
          alignItems      : 'center',
          justifyContent  : 'center',
          fontSize        : '11px',
          fontWeight      : '600',
          color           : '#534AB7',
        }}>
          {index + 1}
        </div>
        <span style={{
          fontSize     : '11px',
          padding      : '2px 8px',
          borderRadius : '99px',
          background   : diff.bg,
          color        : diff.color,
          fontWeight   : '500',
        }}>
          {label}
        </span>
      </div>

      {/* Course name */}
      <div>
        <p style={{
          fontWeight  : '500',
          fontSize    : '14px',
          margin      : '0 0 4px',
          lineHeight  : '1.4',
          color       : '#1a1a18',
        }}>
          {course.course_name}
        </p>
        <p style={{
          fontSize : '12px',
          color    : '#888',
          margin   : 0,
        }}>
          Avg rating: {course.avg_rating?.toFixed(1) ?? '—'} / 5
        </p>
      </div>

      {/* Match score bar */}
      <div>
        <p style={{ fontSize: '11px', color: '#aaa', margin: '0 0 4px' }}>
          Match score
        </p>
        <MatchBar score={course.match_score} />
      </div>

      {/* Score breakdown */}
      <div style={{
        display       : 'grid',
        gridTemplateColumns: '1fr 1fr',
        gap           : '6px',
      }}>
        {[
          { label: 'Content',  val: course.content_score },
          { label: 'Collab',   val: course.collab_score  },
        ].map(({ label, val }) => (
          <div key={label} style={{
            background   : '#f9f9f7',
            borderRadius : '6px',
            padding      : '6px 8px',
          }}>
            <p style={{ fontSize: '10px', color: '#aaa', margin: '0 0 2px' }}>
              {label}
            </p>
            <p style={{ fontSize: '13px', fontWeight: '500', margin: 0 }}>
              {Math.round((val || 0) * 100)}%
            </p>
          </div>
        ))}
      </div>

      {/* Skills */}
      {skills.length > 0 && (
        <div style={{ display: 'flex', flexWrap: 'wrap', gap: '4px' }}>
          {skills.map(skill => (
            <SkillTag key={skill} skill={skill} />
          ))}
        </div>
      )}

      {/* Reason / explanation */}
      {course.reason && (
        <p style={{
          fontSize     : '12px',
          color        : '#666',
          margin       : 0,
          padding      : '8px 10px',
          background   : '#f9f9f7',
          borderRadius : '6px',
          borderLeft   : '2px solid #7F77DD',
          lineHeight   : '1.5',
        }}>
          {course.reason}
        </p>
      )}

      {/* Description toggle */}
      {course.description && (
        <div>
          <button
            onClick={() => setExpanded(e => !e)}
            style={{
              fontSize   : '11px',
              color      : '#7F77DD',
              background : 'none',
              border     : 'none',
              cursor     : 'pointer',
              padding    : 0,
              fontWeight : '500',
            }}
          >
            {expanded ? 'Hide description' : 'Show description'}
          </button>
          {expanded && (
            <p style={{
              fontSize   : '12px',
              color      : '#666',
              margin     : '6px 0 0',
              lineHeight : '1.6',
            }}>
              {course.description.slice(0, 300)}
              {course.description.length > 300 ? '...' : ''}
            </p>
          )}
        </div>
      )}

      {/* Star rating */}
      <div style={{
        paddingTop : '8px',
        borderTop  : '0.5px solid #f0f0ec',
      }}>
        <StarRating onRate={(score) => onRate(course.course_id, score)} />
      </div>
    </div>
  )
}