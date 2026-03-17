import { useState, useCallback } from 'react'
import { recommendAPI } from '../api'

export const useRecommendations = () => {
  const [recommendations, setRecommendations] = useState([])
  const [strategy,        setStrategy]        = useState('')
  const [meta,            setMeta]            = useState(null)
  const [loading,         setLoading]         = useState(false)
  const [error,           setError]           = useState(null)

  const fetch = useCallback(async (top_n = 10) => {
    setLoading(true)
    setError(null)
    try {
      const res = await recommendAPI.getRecommendations(top_n)
      setRecommendations(res.data.recommendations || [])
      setStrategy(res.data.strategy || '')
      setMeta(res.data.meta || null)
    } catch (err) {
      setError(err.response?.data?.error || 'Failed to load recommendations')
    } finally {
      setLoading(false)
    }
  }, [])

  const submitRating = useCallback(async (course_id, rating) => {
    try {
      await recommendAPI.submitRating(course_id, rating)
      // Remove rated course from current list
      setRecommendations(prev =>
        prev.filter(r => r.course_id !== course_id)
      )
      return { success: true }
    } catch (err) {
      return {
        success : false,
        error   : err.response?.data?.error || 'Failed to submit rating',
      }
    }
  }, [])

  return { recommendations, strategy, meta, loading, error, fetch, submitRating }
}