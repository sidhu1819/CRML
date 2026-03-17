const express = require('express')
const axios   = require('axios')
const Rating  = require('../models/Rating')
const Student = require('../models/Student')
const { protect } = require('../middleware/auth')
const router  = express.Router()

const ML_URL  = process.env.ML_SERVICE_URL || 'http://localhost:8000'

// ── Helper: call Python FastAPI ───────────────
const callMLService = async (payload) => {
  try {
    const response = await axios.post(
      `${ML_URL}/recommend`,
      payload,
      {
        timeout : 15000,                    // 15s timeout
        headers : { 'Content-Type': 'application/json' },
      }
    )
    return { data: response.data, error: null }
  } catch (err) {
    // ML service is down — return error so we can fallback
    const message = err.response?.data?.detail || err.message
    return { data: null, error: message }
  }
}

// ── POST /api/recommend ───────────────────────
// Protected — student must be logged in
router.post('/', protect, async (req, res, next) => {
  try {
    const { top_n = 10 } = req.body

    // Get student profile from MongoDB
    const student = await Student.findById(req.user.id).select('-password')
    if (!student) {
      return res.status(404).json({ error: 'Student not found' })
    }

    // Build payload for ML service
    const mlPayload = {
      student_id : student.student_id,
      branch     : student.branch,
      cgpa       : student.cgpa,
      interests  : student.interests,
      top_n      : Math.min(top_n, 50),
    }

    // Call ML service
    const { data, error } = await callMLService(mlPayload)

    if (error) {
      console.error(`ML service error: ${error}`)
      // Respond with a clear error — React will show a fallback UI
      return res.status(503).json({
        error    : 'Recommendation service temporarily unavailable',
        detail   : error,
        fallback : true,
      })
    }

    // Attach student context and return
    res.json({
      ...data,
      student : {
        name      : student.name,
        branch    : student.branch,
        cgpa      : student.cgpa,
        interests : student.interests,
      }
    })
  } catch (err) {
    next(err)
  }
})

// ── POST /api/recommend/guest ─────────────────
// No login required — for demo / new visitors
router.post('/guest', async (req, res, next) => {
  try {
    const { branch, cgpa, interests, top_n = 10 } = req.body

    if (!interests || interests.length === 0) {
      return res.status(400).json({ error: 'interests array is required' })
    }

    const mlPayload = {
      student_id : `GUEST_${Date.now()}`,
      branch     : branch    || 'CSE',
      cgpa       : cgpa      || 7.0,
      interests  : interests.map(i => i.trim().toLowerCase()),
      top_n      : Math.min(top_n, 20),
    }

    const { data, error } = await callMLService(mlPayload)

    if (error) {
      return res.status(503).json({
        error    : 'Recommendation service temporarily unavailable',
        fallback : true,
      })
    }

    res.json(data)
  } catch (err) {
    next(err)
  }
})

// ── POST /api/recommend/rate ──────────────────
// Student submits a rating after completing a course
router.post('/rate', protect, async (req, res, next) => {
  try {
    const { course_id, rating } = req.body
    const student = await Student.findById(req.user.id)

    if (!course_id || !rating) {
      return res.status(400).json({ error: 'course_id and rating are required' })
    }
    if (rating < 1 || rating > 5) {
      return res.status(400).json({ error: 'rating must be between 1 and 5' })
    }

    // Check for existing rating
    const existing = await Rating.findOne({
      student_id : student.student_id,
      course_id,
    })
    if (existing) {
      return res.status(409).json({ error: 'You have already rated this course' })
    }

    // Save to MongoDB
    const newRating = await Rating.create({
      student_id : student.student_id,
      course_id,
      rating,
    })

    // Also push to ML service so it updates its in-memory ratings
    try {
      await axios.post(
        `${ML_URL}/rate`,
        null,
        {
          params  : { student_id: student.student_id, course_id, rating },
          timeout : 5000,
        }
      )
    } catch (mlErr) {
      // ML sync failed — not critical, batch retraining will catch it
      console.warn(`ML rating sync failed: ${mlErr.message}`)
    }

    res.status(201).json({
      message    : 'Rating saved',
      student_id : student.student_id,
      course_id,
      rating,
      id         : newRating._id,
    })
  } catch (err) {
    next(err)
  }
})

// ── GET /api/recommend/history ────────────────
// Return a student's full rating history
router.get('/history', protect, async (req, res, next) => {
  try {
    const student = await Student.findById(req.user.id)
    const history = await Rating.find({ student_id: student.student_id })
      .sort({ createdAt: -1 })

    res.json({
      student_id  : student.student_id,
      total_rated : history.length,
      history,
    })
  } catch (err) {
    next(err)
  }
})

// ── GET /api/recommend/ml-health ──────────────
// Let React check if the ML service is alive
router.get('/ml-health', async (req, res) => {
  try {
    const response = await axios.get(`${ML_URL}/health`, { timeout: 5000 })
    res.json({ ml_service: 'up', ...response.data })
  } catch (err) {
    res.status(503).json({ ml_service: 'down', error: err.message })
  }
})

module.exports = router