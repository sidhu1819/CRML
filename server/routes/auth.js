const express = require('express')
const jwt     = require('jsonwebtoken')
const Student = require('../models/Student')
const { protect } = require('../middleware/auth')

const router  = express.Router()

// ── Helper: generate JWT ──────────────────────
const generateToken = (id) => {
  return jwt.sign({ id }, process.env.JWT_SECRET, {
    expiresIn: '7d'
  })
}


// ── POST /api/auth/register ───────────────────
router.post('/register', async (req, res) => {
  try {

    const { student_id, name, email, password, branch, cgpa, year, interests } = req.body

    // Validate required fields
    if (!student_id || !name || !email || !password) {
      return res.status(400).json({
        error: 'student_id, name, email and password are required'
      })
    }

    // Check duplicate student
    const exists = await Student.findOne({
      $or: [{ email }, { student_id }]
    })

    if (exists) {
      return res.status(409).json({
        error: 'Student with this email or student_id already exists'
      })
    }

    // Create student
    const student = await Student.create({
      student_id,
      name,
      email,
      password,
      branch    : branch || 'CSE',
      cgpa      : cgpa   || 7.0,
      year      : year   || 1,
      interests : interests || []
    })

    res.status(201).json({
      message    : 'Registered successfully',
      token      : generateToken(student._id),
      student_id : student.student_id,
      name       : student.name,
      branch     : student.branch,
      cgpa       : student.cgpa,
      interests  : student.interests
    })

  } catch (err) {

    console.error("REGISTER ERROR:", err)

    res.status(500).json({
      error: err.message || 'Registration failed'
    })

  }
})


// ── POST /api/auth/login ──────────────────────
router.post('/login', async (req, res) => {

  try {

    const { email, password } = req.body

    if (!email || !password) {
      return res.status(400).json({
        error: 'Email and password required'
      })
    }

    // include password for comparison
    const student = await Student.findOne({ email }).select('+password')

    if (!student) {
      return res.status(401).json({
        error: 'Invalid credentials'
      })
    }

    const isMatch = await student.matchPassword(password)

    if (!isMatch) {
      return res.status(401).json({
        error: 'Invalid credentials'
      })
    }

    // update last login
    await student.updateLastLogin()

    res.json({
      message    : 'Login successful',
      token      : generateToken(student._id),
      student_id : student.student_id,
      name       : student.name,
      branch     : student.branch,
      cgpa       : student.cgpa,
      interests  : student.interests
    })

  } catch (err) {

    console.error("LOGIN ERROR:", err)

    res.status(500).json({
      error: err.message || 'Login failed'
    })

  }
})


// ── GET /api/auth/me ──────────────────────────
router.get('/me', protect, async (req, res) => {

  try {

    const student = await Student
      .findById(req.user.id)
      .select('-password')

    if (!student) {
      return res.status(404).json({
        error: 'Student not found'
      })
    }

    res.json(student)

  } catch (err) {

    console.error("ME ERROR:", err)

    res.status(500).json({
      error: err.message || 'Failed to fetch student'
    })

  }

})


module.exports = router